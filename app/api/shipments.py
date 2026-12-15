"""Freight legs: shipments and their lines, OFBiz Shipment/ShipmentItem
reduced to the agent-native shape.

One leg, one direction. `outbound` goods leave us — shipping a sales order,
sending a purchase return back to its vendor; `inbound` goods arrive —
receiving a purchase order, a customer return's parcel. The linked order row
(returns included, since returns live in the order tables) must AGREE with
the direction, and the matrix rides the refusal so the agent learns it.

The shipment is the freight document, never the stock truth. Stock moves
only through the inventory ledger, and `/shipments/{id}/post-stock` is the
one bridge: for every line that names a stock position (`inventory_item_id`
— the ShipmentItem↔InventoryItem association, OFBiz's ItemIssuance /
ShipmentReceipt collapsed to its useful core), it posts one movement with
the shipment line as provenance and the header's order FK carried through,
then stamps `stock_posted_at` so it can never run twice. Lines without a
position are drop-ship legs and are reported as skipped, not failed.

Freight is warehouse work: `inventory.manage` files, edits and advances
(the purchase-order pattern — one functional grant, no owner). Reads are
member-visible like every business document.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.common import (
    ListFilters,
    list_filters,
    dry_run_readback,
    ORDER_BY_DOC,
    PAGE_SIZE_DOC,
    allocate_number,
    apply_status_change,
    commit_or_conflict,
    ensure_document_editable,
    ensure_document_not_deleted,
    envelope,
    get_active_document_or_404,
    get_scoped_or_404,
    get_tenant_id,
    list_rows,
    requested_pagination,
    require_active_row,
    require_machine_state,
    rows_revision,
    save_rows,
    soft_remove,
)
from app.api.family_routes import Verb, register_document_verbs
from app.api.deps import Actor, attributed, get_actor, require_permission
from app.db.session import get_db
from app.models import (
    Facility,
    InventoryItem,
    InventoryItemDetail,
    Product,
    ProductSku,
    Picklist,
    PicklistItem,
    PurchaseOrder,
    SalesOrder,
    Shipment,
    ShipmentItem,
)
from app.schemas import (
    APIModel,
    Envelope,
    ListEnvelope,
    partial_model,
    PicklistBase,
    PicklistItemBase,
    PicklistRead,
    RequestModel,
    SavedLinesEnvelope,
    SavePicklistItemRow,
    SaveShipmentItemRow,
    ShipmentBase,
    ShipmentDirection,
    ShipmentItemBase,
    ShipmentRead,
)
from pydantic import BaseModel, Field
from typing import Literal
from app.services.inventory_import import post_inventory_detail
from app.services.state_machines import validate_status_filter


# Request and response models of this router (docs/development/router-local-models.md).
class CreatePicklistRequest(PicklistBase):
    picklist_no: str | None = Field(default=None, max_length=64)
    items: list[PicklistItemBase] = Field(default_factory=list, max_length=200)


UpdatePicklistRequest = partial_model("UpdatePicklistRequest", PicklistBase)


class CreatePicklistItemRequest(PicklistItemBase):
    picklist_id: str


class SavePicklistLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SavePicklistItemRow] = Field(max_length=200)


UpdatePicklistItemRequest = partial_model("UpdatePicklistItemRequest", PicklistItemBase, exclude=("product_id",))


class PicklistItemRead(APIModel):
    id: str
    picklist_id: str
    line_no: int | None = None
    product_id: str
    sku_id: str | None = None
    inventory_item_id: str
    quantity: float
    picked_quantity: float | None = None
    description: str | None = None
    created_at: datetime
    updated_at: datetime


PicklistItemListEnvelope = ListEnvelope[PicklistItemRead]


PicklistItemEnvelope = Envelope[PicklistItemRead]


PicklistListEnvelope = ListEnvelope[PicklistRead]


PicklistEnvelope = Envelope[PicklistRead]


class CreateShipmentRequest(ShipmentBase):
    direction: ShipmentDirection
    # the picking run this leg fulfils; with no items given, the lines are
    # COPIED from it (picked quantities winning over asked ones)
    picklist_id: str | None = None
    items: list[ShipmentItemBase] = Field(default_factory=list, max_length=200)


class UpdateShipmentRequest(partial_model("UpdateShipmentRequestFields", ShipmentBase, exclude=("shipment_no",))):
    # direction is identity; the order links move only while the leg is
    # editable, like every line write
    pass


class CreateShipmentItemRequest(ShipmentItemBase):
    shipment_id: str


class SaveShipmentLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveShipmentItemRow] = Field(max_length=200)


UpdateShipmentItemRequest = partial_model("UpdateShipmentItemRequest", ShipmentItemBase, exclude=("product_id",))


class ShipmentItemRead(APIModel):
    id: str
    shipment_id: str
    line_no: int | None = None
    product_id: str
    sku_id: str | None = None
    quantity: float
    inventory_item_id: str | None = None
    description: str | None = None
    created_at: datetime
    updated_at: datetime


ShipmentListEnvelope = ListEnvelope[ShipmentRead]


ShipmentEnvelope = Envelope[ShipmentRead]


ShipmentItemListEnvelope = ListEnvelope[ShipmentItemRead]


ShipmentItemEnvelope = Envelope[ShipmentItemRead]


class PostedStockLineRead(BaseModel):
    shipment_item_id: str
    inventory_item_id: str | None = None
    quantity_on_hand_diff: float | None = None
    # how much of this line's quantity was covered by a standing reservation
    # for the same (position, order) — released in the same posting, so ATP
    # is not deducted twice for goods already held
    reservation_released: float | None = None
    outcome: Literal["posted", "skipped_no_position"]


class PostShipmentStockRead(APIModel):
    shipment_id: str
    stock_posted_at: datetime
    lines: list[PostedStockLineRead]


PostShipmentStockEnvelope = Envelope[PostShipmentStockRead]


router = APIRouter()


# (order table, order_kind) -> the direction the goods actually move. Stated
# once, enforced with the whole matrix in the refusal so the agent reads the
# rule instead of guessing at it.
DIRECTION_BY_ORDER = {
    ("sales_order", "order"): "outbound",
    ("sales_order", "return"): "inbound",
    ("purchase_order", "order"): "inbound",
    ("purchase_order", "return"): "outbound",
}


def _require_order_coherence(
    db: Session, tenant_id: str, direction: str,
    sales_order_id: str | None, purchase_order_id: str | None,
) -> None:
    if sales_order_id and purchase_order_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="a shipment serves one order side — sales_order_id or purchase_order_id, not both",
        )
    if sales_order_id:
        row = get_scoped_or_404(db, SalesOrder, tenant_id, sales_order_id)
        side = "sales_order"
    elif purchase_order_id:
        row = get_scoped_or_404(db, PurchaseOrder, tenant_id, purchase_order_id)
        side = "purchase_order"
    else:
        return
    wanted = DIRECTION_BY_ORDER[(side, row.order_kind)]
    if direction != wanted:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"a {side} with order_kind={row.order_kind!r} moves goods {wanted} — "
                "the matrix: sales order → outbound, sales return → inbound, "
                "purchase order → inbound, purchase return → outbound"
            ),
        )


def _require_line_position(
    db: Session, tenant_id: str,
    product_id: str, sku_id: str | None, inventory_item_id: str | None,
) -> None:
    get_scoped_or_404(db, Product, tenant_id, product_id)
    if sku_id is not None:
        sku = get_scoped_or_404(db, ProductSku, tenant_id, sku_id)
        if sku.product_id != product_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"sku {sku_id} belongs to product {sku.product_id}, not {product_id}",
            )
    if inventory_item_id is None:
        return
    position = get_scoped_or_404(db, InventoryItem, tenant_id, inventory_item_id)
    if position.product_id != product_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"inventory item {inventory_item_id} holds product "
                f"{position.product_id}, not this line's {product_id}"
            ),
        )
    if position.sku_id is not None and sku_id is not None and position.sku_id != sku_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"inventory item {inventory_item_id} is the {position.sku_id} position, not {sku_id}",
        )


# --- picklists: which product, from which position, how many ----------------


def _require_picklist_context(
    db: Session, tenant_id: str, picklist_id: str | None, sales_order_id: str | None
) -> Picklist | None:
    """A shipment naming a picking run must agree with it about the order:
    two documents both claiming to fulfil something, pointing at different
    orders, is a wrong answer somebody will repeat."""
    if picklist_id is None:
        return None
    picklist = get_active_document_or_404(db, Picklist, tenant_id, picklist_id)
    if (
        picklist.sales_order_id is not None
        and sales_order_id is not None
        and picklist.sales_order_id != sales_order_id
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"picklist {picklist_id} picks for order {picklist.sales_order_id}, "
                f"not this shipment's {sales_order_id}"
            ),
        )
    return picklist


@router.get("/picklists", response_model=PicklistListEnvelope, response_model_exclude_unset=True)
def list_picklists(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    sales_order_id: str | None = None,
    facility_id: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    include_deleted: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(Picklist, ranges=('created_at',), equals=()))] = None,
):
    validate_status_filter(db, tenant_id, "picklist", status_filter)
    stmt = select(Picklist).where(Picklist.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(Picklist.deleted_at.is_(None))
    return list_rows(
        db, stmt,
        filters={
            Picklist.sales_order_id: sales_order_id,
            Picklist.facility_id: facility_id,
            Picklist.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(cast(Picklist.id, String), Picklist.picklist_no, Picklist.remarks),
        order_by=(Picklist.created_at.desc(), Picklist.id.desc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=PicklistRead,
        extra=extra,
    )


def build_picklist_line(db: Session, tenant_id: str, picklist: Picklist, line, *, index: int | None = None) -> PicklistItem:
    """One validated pick line, inline with the run's create or standalone
    — one constructor, so the two paths cannot drift (gap 4)."""
    _require_line_position(db, tenant_id, line.product_id, line.sku_id, line.inventory_item_id)
    item = PicklistItem(
        tenant_id=tenant_id,
        picklist_id=picklist.id,
        line_no=line.line_no if line.line_no is not None else index,
        product_id=line.product_id,
        sku_id=line.sku_id,
        inventory_item_id=line.inventory_item_id,
        quantity=line.quantity,
        picked_quantity=line.picked_quantity,
        description=line.description,
    )
    db.add(item)
    return item


def build_shipment_line(db: Session, tenant_id: str, shipment: Shipment, line, *, index: int | None = None) -> ShipmentItem:
    """One validated freight line, inline or standalone — the same rules."""
    _require_line_position(db, tenant_id, line.product_id, line.sku_id, line.inventory_item_id)
    item = ShipmentItem(
        tenant_id=tenant_id,
        shipment_id=shipment.id,
        line_no=line.line_no if line.line_no is not None else index,
        product_id=line.product_id,
        sku_id=line.sku_id,
        quantity=line.quantity,
        inventory_item_id=line.inventory_item_id,
        description=line.description,
    )
    db.add(item)
    return item


@router.post("/picklists", status_code=status.HTTP_201_CREATED)
def create_picklist(
    payload: CreatePicklistRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    if payload.sales_order_id:
        get_scoped_or_404(db, SalesOrder, tenant_id, payload.sales_order_id)
    if payload.facility_id:
        get_scoped_or_404(db, Facility, tenant_id, payload.facility_id)
    initial_status = require_machine_state(db, actor, Picklist, payload.status)
    picklist_no = payload.picklist_no or allocate_number(db, Picklist, tenant_id)
    picklist = Picklist(
        tenant_id=tenant_id,
        picklist_no=picklist_no,
        sales_order_id=payload.sales_order_id,
        facility_id=payload.facility_id,
        status=initial_status,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(picklist)
    try:
        db.flush()
        items = [
            build_picklist_line(db, tenant_id, picklist, line, index=index)
            for index, line in enumerate(payload.items, start=1)
        ]
        if validate_only:
            return dry_run_readback(db, picklist, PicklistRead, items, PicklistItemRead, "items")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"picklist_no {picklist_no!r} already exists",
        )
    db.refresh(picklist)
    data = PicklistRead.model_validate(picklist).model_dump(by_alias=True)
    if items:
        data["items"] = [
            PicklistItemRead.model_validate(item).model_dump(by_alias=True) for item in items
        ]
    return envelope(data)


def _live_lines(db: Session, document, item_model, parent_column) -> list:
    return db.scalars(
        select(item_model)
        .where(
            item_model.tenant_id == document.tenant_id,
            parent_column == document.id,
            item_model.deleted_at.is_(None),
        )
        .order_by(item_model.line_no.asc(), item_model.created_at.asc())
    ).all()


def _with_items(db: Session, document, read_model, item_model, parent_column, item_read_model) -> dict:
    """A header with its live lines — the GET shape for both warehouse documents."""
    data = read_model.model_validate(document).model_dump(by_alias=True)
    data["items"] = [
        item_read_model.model_validate(item).model_dump(by_alias=True)
        for item in _live_lines(db, document, item_model, parent_column)
    ]
    # what `POST …/save` takes as expected_revision
    data["revision"] = rows_revision(db, document, read_model, {"items": (item_model, parent_column.key, item_read_model)})
    return data


def _save_warehouse_lines(db, actor, *, document, parent_model, header_read, spec, payload, build, validate_only):
    tenant_id = actor.tenant_id

    def update(item, changed: dict) -> None:
        _require_line_position(
            db, tenant_id, item.product_id,
            changed.get("sku_id", item.sku_id), changed.get("inventory_item_id", item.inventory_item_id),
        )
        for field_name, value in changed.items():
            setattr(item, field_name, value)

    return save_rows(
        db, actor, document=document, parent_model=parent_model, header_read=header_read, spec=spec[:3], payload=payload,
        build=build, update=update, remove=soft_remove, new_model=spec[4], update_model=spec[3], validate_only=validate_only,
    )


@router.post("/picklists/{picklist_id}/save", response_model=SavedLinesEnvelope, response_model_exclude_unset=True)
def save_picklist_lines(
    picklist_id: str,
    payload: SavePicklistLinesRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    """A picking run's lines restated in one act — while the run is still
    editable, under its `revision`."""
    require_permission(actor, "inventory.manage")
    picklist = get_active_document_or_404(db, Picklist, actor.tenant_id, picklist_id)
    ensure_document_editable(db, picklist)
    return _save_warehouse_lines(
        db, actor, document=picklist, parent_model=Picklist, header_read=PicklistRead,
        spec=(PicklistItem, "picklist_id", PicklistItemRead, UpdatePicklistItemRequest, PicklistItemBase), payload=payload,
        build=lambda row: build_picklist_line(db, actor.tenant_id, picklist, row), validate_only=validate_only)


@router.post("/shipments/{shipment_id}/save", response_model=SavedLinesEnvelope, response_model_exclude_unset=True)
def save_shipment_lines(
    shipment_id: str,
    payload: SaveShipmentLinesRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    """A freight leg's lines restated in one act — before it is posted to
    stock (a posted shipment is not editable), under its `revision`."""
    require_permission(actor, "shipment.manage")
    shipment = get_active_document_or_404(db, Shipment, actor.tenant_id, shipment_id)
    ensure_document_editable(db, shipment)
    return _save_warehouse_lines(
        db, actor, document=shipment, parent_model=Shipment, header_read=ShipmentRead,
        spec=(ShipmentItem, "shipment_id", ShipmentItemRead, UpdateShipmentItemRequest, ShipmentItemBase), payload=payload,
        build=lambda row: build_shipment_line(db, actor.tenant_id, shipment, row), validate_only=validate_only)


@router.get("/picklists/{picklist_id}")
def get_picklist(
    picklist_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    picklist = get_active_document_or_404(db, Picklist, tenant_id, picklist_id)
    return envelope(_with_items(db, picklist, PicklistRead, PicklistItem, PicklistItem.picklist_id, PicklistItemRead))


@router.patch("/picklists/{picklist_id}", response_model=PicklistEnvelope,
              response_model_exclude_unset=True)
def update_picklist(
    picklist_id: str,
    payload: UpdatePicklistRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    picklist = get_active_document_or_404(db, Picklist, tenant_id, picklist_id)
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("sales_order_id"):
        get_scoped_or_404(db, SalesOrder, tenant_id, updates["sales_order_id"])
    if updates.get("facility_id"):
        get_scoped_or_404(db, Facility, tenant_id, updates["facility_id"])
    new_status = updates.pop("status", None)
    if new_status is not None and new_status != picklist.status:
        apply_status_change(db, actor, picklist, new_status)
        picklist.status = new_status
    if "custom_fields" in updates:
        picklist.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(picklist, field, value)
    db.commit()
    db.refresh(picklist)
    return envelope(PicklistRead.model_validate(picklist).model_dump(by_alias=True))


register_document_verbs(router, Picklist, path="/picklists", id_param="picklist_id", delete=Verb(), restore=Verb())


@router.get("/picklist-items", response_model=PicklistItemListEnvelope,
            response_model_exclude_unset=True)
def list_picklist_items(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    picklist_id: str | None = None,
    inventory_item_id: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(PicklistItem, ranges=('created_at',), equals=('product_id', 'sku_id')))] = None,
):
    return list_rows(
        db,
        select(PicklistItem).where(
            PicklistItem.tenant_id == tenant_id, PicklistItem.deleted_at.is_(None)
        ),
        filters={
            PicklistItem.picklist_id: picklist_id,
            PicklistItem.inventory_item_id: inventory_item_id,
        },
        order_by=(PicklistItem.line_no.asc(), PicklistItem.created_at.asc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=PicklistItemRead,
        extra=extra,
    )


@router.post("/picklist-items", status_code=status.HTTP_201_CREATED,
             response_model=PicklistItemEnvelope)
def create_picklist_item(
    payload: CreatePicklistItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    picklist = get_active_document_or_404(db, Picklist, tenant_id, payload.picklist_id)
    ensure_document_editable(db, picklist)
    item = build_picklist_line(db, tenant_id, picklist, payload)
    db.commit()
    db.refresh(item)
    return envelope(PicklistItemRead.model_validate(item).model_dump(by_alias=True))


@router.patch("/picklist-items/{item_id}", response_model=PicklistItemEnvelope)
def update_picklist_item(
    item_id: str,
    payload: UpdatePicklistItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    item = get_active_document_or_404(db, PicklistItem, tenant_id, item_id)
    picklist = get_active_document_or_404(db, Picklist, tenant_id, item.picklist_id)
    ensure_document_editable(db, picklist)
    updates = payload.model_dump(exclude_unset=True)
    if "inventory_item_id" in updates or "sku_id" in updates:
        _require_line_position(
            db, tenant_id, item.product_id,
            updates.get("sku_id", item.sku_id),
            updates.get("inventory_item_id", item.inventory_item_id),
        )
    for field, value in updates.items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return envelope(PicklistItemRead.model_validate(item).model_dump(by_alias=True))


@router.delete("/picklist-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_picklist_item(
    item_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    item = get_active_document_or_404(db, PicklistItem, tenant_id, item_id)
    picklist = get_active_document_or_404(db, Picklist, tenant_id, item.picklist_id)
    ensure_document_editable(db, picklist)
    item.deleted_at = datetime.now(timezone.utc)
    db.commit()
    return None


@router.get("/shipments", response_model=ShipmentListEnvelope, response_model_exclude_unset=True)
def list_shipments(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    direction: str | None = None,
    sales_order_id: str | None = None,
    purchase_order_id: str | None = None,
    shipment_no: str | None = None,
    tracking_no: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    include_deleted: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(Shipment, ranges=('created_at', 'expected_date', 'received_at', 'shipped_at', 'stock_posted_at'), equals=('picklist_id',)))] = None,
):
    validate_status_filter(db, tenant_id, "shipment", status_filter)
    stmt = select(Shipment).where(Shipment.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(Shipment.deleted_at.is_(None))
    return list_rows(
        db, stmt,
        filters={
            Shipment.direction: direction,
            Shipment.sales_order_id: sales_order_id,
            Shipment.purchase_order_id: purchase_order_id,
            Shipment.shipment_no: shipment_no,
            Shipment.tracking_no: tracking_no,
            Shipment.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(
            cast(Shipment.id, String),
            Shipment.shipment_no,
            Shipment.title,
            Shipment.carrier,
            Shipment.tracking_no,
            Shipment.facility,
            Shipment.address,
            Shipment.status,
            Shipment.remarks,
        ),
        order_by=(Shipment.created_at.desc(), Shipment.id.desc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=ShipmentRead,
        extra=extra,
    )


@router.post("/shipments", status_code=status.HTTP_201_CREATED)
def create_shipment(
    payload: CreateShipmentRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    tenant_id = actor.tenant_id
    require_permission(actor, "shipment.manage")
    _require_order_coherence(
        db, tenant_id, payload.direction, payload.sales_order_id, payload.purchase_order_id
    )
    picklist = _require_picklist_context(
        db, tenant_id, payload.picklist_id, payload.sales_order_id
    )
    initial_status = require_machine_state(db, actor, Shipment, payload.status)
    lines = list(payload.items)
    if picklist is not None and not lines:
        # the handoff: pack what was picked. Picked quantities win over asked
        # ones, and a zero pick ships nothing from that line
        picked_rows = db.scalars(
            select(PicklistItem)
            .where(
                PicklistItem.tenant_id == tenant_id,
                PicklistItem.picklist_id == picklist.id,
                PicklistItem.deleted_at.is_(None),
            )
            .order_by(PicklistItem.line_no.asc(), PicklistItem.created_at.asc())
        ).all()
        lines = [
            ShipmentItemBase(
                line_no=row.line_no,
                product_id=row.product_id,
                sku_id=row.sku_id,
                quantity=float(row.picked_quantity if row.picked_quantity is not None
                               else row.quantity),
                inventory_item_id=row.inventory_item_id,
                description=row.description,
            )
            for row in picked_rows
            if (row.picked_quantity if row.picked_quantity is not None else row.quantity) > 0
        ]
        if not lines:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    f"picklist {picklist.id} has no pickable lines to copy — "
                    "record picks (or pass items explicitly)"
                ),
            )
    shipment_no = payload.shipment_no or allocate_number(db, Shipment, tenant_id)
    shipment = Shipment(
        tenant_id=tenant_id,
        shipment_no=shipment_no,
        direction=payload.direction,
        title=payload.title,
        sales_order_id=payload.sales_order_id,
        purchase_order_id=payload.purchase_order_id,
        picklist_id=payload.picklist_id,
        facility=payload.facility,
        address=payload.address,
        carrier=payload.carrier,
        tracking_no=payload.tracking_no,
        expected_date=payload.expected_date,
        status=initial_status,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(shipment)
    try:
        db.flush()
        items = [
            build_shipment_line(db, tenant_id, shipment, line, index=index)
            for index, line in enumerate(lines, start=1)
        ]
        if validate_only:
            return dry_run_readback(db, shipment, ShipmentRead, items, ShipmentItemRead, "items")
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"shipment_no {shipment_no!r} already exists",
        )
    db.refresh(shipment)
    data = ShipmentRead.model_validate(shipment).model_dump(by_alias=True)
    if items:
        data["items"] = [
            ShipmentItemRead.model_validate(item).model_dump(by_alias=True) for item in items
        ]
    return envelope(data)


@router.get("/shipments/{shipment_id}")
def get_shipment(
    shipment_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    shipment = get_active_document_or_404(db, Shipment, tenant_id, shipment_id)
    return envelope(_with_items(db, shipment, ShipmentRead, ShipmentItem, ShipmentItem.shipment_id, ShipmentItemRead))


@router.patch("/shipments/{shipment_id}", response_model=ShipmentEnvelope, response_model_exclude_unset=True)
def update_shipment(
    shipment_id: str,
    payload: UpdateShipmentRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "shipment.manage")
    shipment = get_active_document_or_404(db, Shipment, tenant_id, shipment_id)
    updates = payload.model_dump(exclude_unset=True)
    _require_not_posted(shipment, updates)
    if "sales_order_id" in updates or "purchase_order_id" in updates:
        _require_order_coherence(
            db, tenant_id, shipment.direction,
            updates.get("sales_order_id", shipment.sales_order_id),
            updates.get("purchase_order_id", shipment.purchase_order_id),
        )
    new_status = updates.pop("status", None)
    if new_status is not None and new_status != shipment.status:
        apply_status_change(db, actor, shipment, new_status)
        shipment.status = new_status
        # lifecycle timestamps are facts of the transition; literal names
        # only, the sales-order convention — renamed states move without
        # stamping and the fact is PATCHed by whoever knows it
        if new_status == "shipped" and shipment.shipped_at is None:
            shipment.shipped_at = datetime.now(timezone.utc)
        if new_status in ("received", "delivered") and shipment.received_at is None:
            shipment.received_at = datetime.now(timezone.utc)
    if "custom_fields" in updates:
        shipment.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(shipment, field, value)
    db.commit()
    db.refresh(shipment)
    return envelope(ShipmentRead.model_validate(shipment).model_dump(by_alias=True))


register_document_verbs(router, Shipment, path="/shipments", id_param="shipment_id", delete=Verb(), restore=Verb())


POSTED_FROZEN_FIELDS = ("direction", "sales_order_id", "purchase_order_id", "facility", "picklist_id")


def _require_not_posted(shipment: Shipment, updates: dict | None = None) -> None:
    """Once a shipment has posted stock, the ledger rows cite it as their
    source: its lines, its direction, its facility and the orders it serves
    cannot change (deep-test F3, 2026-09-24 — a posted 3-unit leg was
    rewritten to 8 units against another order while the ledger still said
    3 against the first). Lines are frozen outright; on the header only the
    ledger-bearing fields are refused, so tracking numbers, dates, remarks
    and status still move. A wrong posting is corrected by a return or an
    adjustment shipment, never by editing what was posted."""
    if shipment.stock_posted_at is None:
        return
    if updates is None:
        changing = ["its lines"]
    else:
        changing = [f for f in POSTED_FROZEN_FIELDS if f in updates and updates[f] != getattr(shipment, f)]
    if not changing:
        return
    raise HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail=(
            f"shipment {shipment.shipment_no} posted stock at {shipment.stock_posted_at.isoformat()} — "
            f"{', '.join(changing)} are what the ledger cites and cannot change; "
            "correct it with a return or an adjustment shipment"
        ),
    )


def _outstanding_holds(db: Session, shipment: Shipment) -> dict[str, float]:
    """What the `reserved`/`reservation_released` pair still holds for this
    shipment's order, per position — one grouped sum, read before the lines."""
    rows = db.execute(
        select(
            InventoryItemDetail.inventory_item_id,
            func.coalesce(func.sum(InventoryItemDetail.available_to_promise_diff), 0),
        )
        .where(
            InventoryItemDetail.tenant_id == shipment.tenant_id,
            InventoryItemDetail.sales_order_id == shipment.sales_order_id,
            InventoryItemDetail.reason.in_(("reserved", "reservation_released")),
        )
        .group_by(InventoryItemDetail.inventory_item_id)
    )
    return {position_id: -float(total) for position_id, total in rows}


def _release_hold(db: Session, actor: Actor, shipment: Shipment, line: ShipmentItem, position: InventoryItem, held: dict[str, float]) -> float | None:
    """Goods held for this order stop being held as they leave: releasing up
    to the line's quantity in the same posting keeps ATP from being deducted
    twice for stock already promised away. `held` is drawn down as lines
    consume it, so two parcels from one position split one hold."""
    outstanding = held.get(position.id, 0.0)
    if outstanding <= 0:
        return None
    released = min(float(line.quantity), outstanding)
    held[position.id] = outstanding - released
    post_inventory_detail(
        db,
        item=position,
        quantity_on_hand_diff=0,
        available_to_promise_diff=released,
        reason="reservation_released",
        description=f"shipment {shipment.shipment_no} consumes the hold",
        entity_type="shipment_item",
        entity_id=line.id,
        sales_order_id=shipment.sales_order_id,
        created_by=attributed(actor, None),
    )
    return released


@router.post("/shipments/{shipment_id}/post-stock", response_model=PostShipmentStockEnvelope)
def post_shipment_stock(
    shipment_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """The one bridge from freight to stock: one ledger movement per line
    that names a position, direction deciding the sign, the shipment line as
    provenance and the header's order FK carried through. Idempotent by
    refusal — the ledger is append-only, so running twice would double the
    goods, and the stamp is what makes the second call a loud 409 instead."""
    tenant_id = actor.tenant_id
    require_permission(actor, "shipment.manage")
    # the source row is LOCKED before the posted stamp is read: two postings
    # of one shipment that both read "not yet posted" is how stock left the
    # ledger twice (review R02). The second waits, then sees the stamp.
    shipment = db.scalar(
        select(Shipment)
        .where(Shipment.tenant_id == tenant_id, Shipment.id == shipment_id)
        .with_for_update()
    )
    if shipment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shipment not found")
    ensure_document_not_deleted(shipment)
    if shipment.stock_posted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"this shipment's stock effect was posted at "
                f"{shipment.stock_posted_at.isoformat()} — the ledger is "
                "append-only; corrections are counter-entries, not re-posts"
            ),
        )
    lines = _live_lines(db, shipment, ShipmentItem, ShipmentItem.shipment_id)
    sign = 1 if shipment.direction == "inbound" else -1
    # the reason is the ledger's own vocabulary, and a customer return coming
    # back is `returned`, not `received` — otherwise the same semantic event
    # gets two words depending on which door it entered (the direct movement
    # path already says `returned`), and "how much came back from customers"
    # splits across both
    reason = "issued"
    if shipment.direction == "inbound":
        linked = None
        if shipment.sales_order_id:
            linked = db.get(SalesOrder, shipment.sales_order_id)
        elif shipment.purchase_order_id:
            linked = db.get(PurchaseOrder, shipment.purchase_order_id)
        reason = "returned" if linked is not None and linked.order_kind == "return" else "received"
    # the positions this leg moves are locked, in id order, before the hold
    # is summed: two legs of one order releasing the same hold at once each
    # saw the whole of it (review N02)
    for position_id in sorted({line.inventory_item_id for line in lines if line.inventory_item_id}):
        db.scalar(
            select(InventoryItem)
            .where(InventoryItem.tenant_id == tenant_id, InventoryItem.id == position_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    held = _outstanding_holds(db, shipment) if sign < 0 and shipment.sales_order_id else {}
    report: list[PostedStockLineRead] = []
    for line in lines:
        if line.inventory_item_id is None:
            report.append(PostedStockLineRead(
                shipment_item_id=line.id, outcome="skipped_no_position",
            ))
            continue
        position = require_active_row(
            db, InventoryItem, tenant_id, line.inventory_item_id, "inventory item",
            detail=(
                f"inventory item {line.inventory_item_id} is archived — set it active "
                "before posting this shipment's stock"
            ),
        )
        diff = sign * float(line.quantity)
        released = _release_hold(db, actor, shipment, line, position, held)
        post_inventory_detail(
            db,
            item=position,
            quantity_on_hand_diff=diff,
            reason=reason,
            description=f"shipment {shipment.shipment_no} line {line.line_no or ''}".strip(),
            entity_type="shipment_item",
            entity_id=line.id,
            sales_order_id=shipment.sales_order_id,
            purchase_order_id=shipment.purchase_order_id,
            created_by=attributed(actor, None),
        )
        report.append(PostedStockLineRead(
            shipment_item_id=line.id,
            inventory_item_id=position.id,
            quantity_on_hand_diff=diff,
            reservation_released=released,
            outcome="posted",
        ))
    shipment.stock_posted_at = datetime.now(timezone.utc)
    commit_or_conflict(db, (
        "this shipment's stock effect is already on the ledger (a concurrent posting "
        "won) — the ledger is append-only; corrections are counter-entries, not re-posts"
    ))
    db.refresh(shipment)
    return envelope(PostShipmentStockRead(
        shipment_id=shipment.id,
        stock_posted_at=shipment.stock_posted_at,
        lines=report,
    ).model_dump(by_alias=True))


# --- lines ------------------------------------------------------------------


@router.get("/shipment-items", response_model=ShipmentItemListEnvelope, response_model_exclude_unset=True)
def list_shipment_items(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    shipment_id: str | None = None,
    product_id: str | None = None,
    inventory_item_id: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(ShipmentItem, ranges=('created_at',), equals=('sku_id',)))] = None,
):
    return list_rows(
        db,
        select(ShipmentItem).where(
            ShipmentItem.tenant_id == tenant_id, ShipmentItem.deleted_at.is_(None)
        ),
        filters={
            ShipmentItem.shipment_id: shipment_id,
            ShipmentItem.product_id: product_id,
            ShipmentItem.inventory_item_id: inventory_item_id,
        },
        order_by=(ShipmentItem.created_at.asc(), ShipmentItem.id.asc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=ShipmentItemRead,
        extra=extra,
    )


@router.post("/shipment-items", status_code=status.HTTP_201_CREATED, response_model=ShipmentItemEnvelope)
def create_shipment_item(
    payload: CreateShipmentItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "shipment.manage")
    shipment = get_active_document_or_404(db, Shipment, tenant_id, payload.shipment_id)
    ensure_document_editable(db, shipment)
    _require_not_posted(shipment)
    item = build_shipment_line(db, tenant_id, shipment, payload)
    db.commit()
    db.refresh(item)
    return envelope(ShipmentItemRead.model_validate(item).model_dump(by_alias=True))


@router.patch("/shipment-items/{item_id}", response_model=ShipmentItemEnvelope)
def update_shipment_item(
    item_id: str,
    payload: UpdateShipmentItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "shipment.manage")
    item = get_active_document_or_404(db, ShipmentItem, tenant_id, item_id)
    shipment = get_active_document_or_404(db, Shipment, tenant_id, item.shipment_id)
    ensure_document_editable(db, shipment)
    _require_not_posted(shipment)
    updates = payload.model_dump(exclude_unset=True)
    _require_line_position(
        db, tenant_id, item.product_id,
        updates.get("sku_id", item.sku_id),
        updates.get("inventory_item_id", item.inventory_item_id),
    )
    for field, value in updates.items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return envelope(ShipmentItemRead.model_validate(item).model_dump(by_alias=True))


@router.delete("/shipment-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shipment_item(
    item_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "shipment.manage")
    item = get_active_document_or_404(db, ShipmentItem, tenant_id, item_id)
    shipment = get_active_document_or_404(db, Shipment, tenant_id, item.shipment_id)
    ensure_document_editable(db, shipment)
    _require_not_posted(shipment)
    item.deleted_at = datetime.now(timezone.utc)
    db.commit()

