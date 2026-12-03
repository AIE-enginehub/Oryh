"""Transfer requests and actual stock transfers between facilities.

Separates planned demand (`transfer_requests`) from physical dispatch and
receipt (`stock_transfers`). Live operations post inventory in two idempotent
stages (`post-outbound` and `post-inbound`) so in-transit goods are explicit;
historical imports record original dates, statuses, and shipped vs received
quantities without mutating live stock.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.common import (
    commit_or_conflict,
    envelope,
    get_active_document_or_404,
    get_scoped_or_404,
)
from app.api.deps import Actor, attributed, get_actor, require_permission
from app.db.session import get_db
from app.models import (
    Employee,
    Facility,
    InventoryItem,
    Product,
    ProductSku,
    StockTransfer,
    StockTransferItem,
    TransferRequest,
    TransferRequestItem,
)
from app.schemas import APIModel, Envelope, ListEnvelope, RequestModel
from app.api.visibility import SHARED_BY_MODEL
from app.core.permissions import permissions_cover_any_scope
from app.services.audit import record_audit
from app.services.inventory_import import find_inventory_item, post_inventory_detail

router = APIRouter()

TransferRequestStatus = Literal["draft", "submitted", "approved", "fulfilled", "rejected", "cancelled"]
StockTransferStatus = Literal["draft", "in_transit", "received", "closed", "cancelled"]


def _require_stock_read(actor: Actor) -> None:
    """Transfers are stock documents: read by whoever reads stock — the
    inventory read grant or a stock desk that implies it (`member` holds it
    by default). Without it, 403 rather than an empty list."""
    if actor.bypasses_permissions:
        return
    family = SHARED_BY_MODEL[InventoryItem]
    if not any(permissions_cover_any_scope(actor.permissions, verb)
               for verb in (family.capability, *family.implied_by)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="reading transfers needs inventory.read")


def _changes(updates: dict) -> dict:
    return {key: value if isinstance(value, (str, int, float, bool, dict, list, type(None))) else str(value)
            for key, value in updates.items()}


# --- Schemas -----------------------------------------------------------------


class TransferRequestItemInput(RequestModel):
    line_no: int | None = Field(default=None, ge=1)
    product_id: str
    sku_id: str | None = None
    requested_quantity: float = Field(gt=0, le=99_999_999.9999)
    fulfilled_quantity: float = Field(default=0.0, ge=0, le=99_999_999.9999)
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateTransferRequest(RequestModel):
    request_no: str | None = Field(default=None, max_length=64)
    from_facility: str | None = Field(default=None, max_length=100)
    from_facility_id: str | None = None
    to_facility: str | None = Field(default=None, max_length=100)
    to_facility_id: str | None = None
    employee_id: str | None = None
    title: str | None = Field(default=None, max_length=200)
    request_date: date | None = None
    expected_date: date | None = None
    status: TransferRequestStatus = "draft"
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    items: list[TransferRequestItemInput] = Field(default_factory=list, max_length=200)


class UpdateTransferRequest(RequestModel):
    title: str | None = Field(default=None, max_length=200)
    request_date: date | None = None
    expected_date: date | None = None
    status: TransferRequestStatus | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] | None = None


class TransferRequestItemRead(APIModel):
    id: str
    request_id: str
    line_no: int | None = None
    product_id: str
    sku_id: str | None = None
    requested_quantity: float
    fulfilled_quantity: float
    notes: str | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime | None = None


class TransferRequestRead(APIModel):
    id: str
    request_no: str
    from_facility: str
    from_facility_id: str | None = None
    to_facility: str
    to_facility_id: str | None = None
    employee_id: str | None = None
    title: str | None = None
    request_date: date | None = None
    expected_date: date | None = None
    status: str
    remarks: str | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    items: list[TransferRequestItemRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime | None = None


class StockTransferItemInput(RequestModel):
    line_no: int | None = Field(default=None, ge=1)
    product_id: str
    sku_id: str | None = None
    lot_id: str = Field(default="", max_length=64)
    transfer_request_item_id: str | None = None
    quantity: float = Field(gt=0, le=99_999_999.9999)
    received_quantity: float | None = Field(default=None, ge=0, le=99_999_999.9999)
    unit_cost: float | None = Field(default=None, ge=0, le=9_999_999.99)
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateStockTransferRequest(RequestModel):
    transfer_no: str | None = Field(default=None, max_length=64)
    transfer_request_id: str | None = None
    from_facility: str | None = Field(default=None, max_length=100)
    from_facility_id: str | None = None
    to_facility: str | None = Field(default=None, max_length=100)
    to_facility_id: str | None = None
    employee_id: str | None = None
    title: str | None = Field(default=None, max_length=200)
    transfer_date: date | None = None
    shipped_at: datetime | None = None
    received_at: datetime | None = None
    carrier: str | None = Field(default=None, max_length=100)
    tracking_no: str | None = Field(default=None, max_length=100)
    status: StockTransferStatus = "draft"
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    items: list[StockTransferItemInput] = Field(default_factory=list, max_length=200)


class UpdateStockTransferRequest(RequestModel):
    title: str | None = Field(default=None, max_length=200)
    transfer_date: date | None = None
    shipped_at: datetime | None = None
    received_at: datetime | None = None
    carrier: str | None = Field(default=None, max_length=100)
    tracking_no: str | None = Field(default=None, max_length=100)
    status: StockTransferStatus | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] | None = None


class PostInboundTransferLineInput(RequestModel):
    transfer_item_id: str
    received_quantity: float = Field(ge=0, le=99_999_999.9999)


class PostInboundTransferRequest(RequestModel):
    lines: list[PostInboundTransferLineInput] = Field(default_factory=list, max_length=200)


class StockTransferItemRead(APIModel):
    id: str
    transfer_id: str
    line_no: int | None = None
    product_id: str
    sku_id: str | None = None
    lot_id: str
    transfer_request_item_id: str | None = None
    quantity: float
    received_quantity: float | None = None
    unit_cost: float | None = None
    notes: str | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime | None = None


class StockTransferRead(APIModel):
    id: str
    transfer_no: str
    transfer_request_id: str | None = None
    from_facility: str
    from_facility_id: str | None = None
    to_facility: str
    to_facility_id: str | None = None
    employee_id: str | None = None
    title: str | None = None
    transfer_date: date | None = None
    shipped_at: datetime | None = None
    received_at: datetime | None = None
    carrier: str | None = None
    tracking_no: str | None = None
    status: str
    outbound_posted_at: datetime | None = None
    inbound_posted_at: datetime | None = None
    remarks: str | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    items: list[StockTransferItemRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime | None = None


TransferRequestEnvelope = Envelope[TransferRequestRead]
TransferRequestListEnvelope = ListEnvelope[TransferRequestRead]
StockTransferEnvelope = Envelope[StockTransferRead]
StockTransferListEnvelope = ListEnvelope[StockTransferRead]


# --- Helpers -----------------------------------------------------------------


def _next_transfer_no(db: Session, model, column: str, prefix: str, tenant_id: str) -> str:
    count = db.scalar(select(func.count(model.id)).where(model.tenant_id == tenant_id)) or 0
    seq = int(count) + 1
    while True:
        candidate = f"{prefix}{seq:06d}"
        exists = db.scalar(
            select(model.id).where(model.tenant_id == tenant_id, getattr(model, column) == candidate)
        )
        if exists is None:
            return candidate
        seq += 1


def _resolve_facility_pair(
    db: Session,
    tenant_id: str,
    from_name: str | None,
    from_id: str | None,
    to_name: str | None,
    to_id: str | None,
) -> tuple[str, str | None, str, str | None]:
    if from_id:
        fac = get_scoped_or_404(db, Facility, tenant_id, from_id)
        from_name = from_name or fac.name
    if to_id:
        fac = get_scoped_or_404(db, Facility, tenant_id, to_id)
        to_name = to_name or fac.name
    if not from_name or not to_name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="both from_facility and to_facility (or their facility_ids) are required",
        )
    if from_name.strip() == to_name.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="from_facility and to_facility must be different",
        )
    return from_name.strip(), from_id, to_name.strip(), to_id


def _validate_product_sku(db: Session, tenant_id: str, product_id: str, sku_id: str | None) -> None:
    get_scoped_or_404(db, Product, tenant_id, product_id)
    if sku_id is not None:
        sku = get_scoped_or_404(db, ProductSku, tenant_id, sku_id)
        if sku.product_id != product_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="sku_id does not belong to product_id",
            )


def _render_request(db: Session, tenant_id: str, req: TransferRequest) -> dict:
    items = db.scalars(
        select(TransferRequestItem)
        .where(
            TransferRequestItem.tenant_id == tenant_id,
            TransferRequestItem.request_id == req.id,
            TransferRequestItem.deleted_at.is_(None),
        )
        .order_by(TransferRequestItem.line_no.asc().nulls_last(), TransferRequestItem.created_at.asc())
    ).all()
    data = TransferRequestRead(
        id=req.id,
        request_no=req.request_no,
        from_facility=req.from_facility,
        from_facility_id=req.from_facility_id,
        to_facility=req.to_facility,
        to_facility_id=req.to_facility_id,
        employee_id=req.employee_id,
        title=req.title,
        request_date=req.request_date,
        expected_date=req.expected_date,
        status=req.status,
        remarks=req.remarks,
        custom_fields=req.custom_fields_jsonb or {},
        items=[
            TransferRequestItemRead(
                id=i.id,
                request_id=i.request_id,
                line_no=i.line_no,
                product_id=i.product_id,
                sku_id=i.sku_id,
                requested_quantity=float(i.requested_quantity),
                fulfilled_quantity=float(i.fulfilled_quantity),
                notes=i.notes,
                custom_fields=i.custom_fields_jsonb or {},
                created_at=i.created_at,
                updated_at=i.updated_at,
            )
            for i in items
        ],
        created_at=req.created_at,
        updated_at=req.updated_at,
    )
    return data.model_dump(by_alias=True)


def _render_transfer(db: Session, tenant_id: str, transfer: StockTransfer) -> dict:
    items = db.scalars(
        select(StockTransferItem)
        .where(
            StockTransferItem.tenant_id == tenant_id,
            StockTransferItem.transfer_id == transfer.id,
            StockTransferItem.deleted_at.is_(None),
        )
        .order_by(StockTransferItem.line_no.asc().nulls_last(), StockTransferItem.created_at.asc())
    ).all()
    data = StockTransferRead(
        id=transfer.id,
        transfer_no=transfer.transfer_no,
        transfer_request_id=transfer.transfer_request_id,
        from_facility=transfer.from_facility,
        from_facility_id=transfer.from_facility_id,
        to_facility=transfer.to_facility,
        to_facility_id=transfer.to_facility_id,
        employee_id=transfer.employee_id,
        title=transfer.title,
        transfer_date=transfer.transfer_date,
        shipped_at=transfer.shipped_at,
        received_at=transfer.received_at,
        carrier=transfer.carrier,
        tracking_no=transfer.tracking_no,
        status=transfer.status,
        outbound_posted_at=transfer.outbound_posted_at,
        inbound_posted_at=transfer.inbound_posted_at,
        remarks=transfer.remarks,
        custom_fields=transfer.custom_fields_jsonb or {},
        items=[
            StockTransferItemRead(
                id=i.id,
                transfer_id=i.transfer_id,
                line_no=i.line_no,
                product_id=i.product_id,
                sku_id=i.sku_id,
                lot_id=i.lot_id,
                transfer_request_item_id=i.transfer_request_item_id,
                quantity=float(i.quantity),
                received_quantity=float(i.received_quantity) if i.received_quantity is not None else None,
                unit_cost=float(i.unit_cost) if i.unit_cost is not None else None,
                notes=i.notes,
                custom_fields=i.custom_fields_jsonb or {},
                created_at=i.created_at,
                updated_at=i.updated_at,
            )
            for i in items
        ],
        created_at=transfer.created_at,
        updated_at=transfer.updated_at,
    )
    return data.model_dump(by_alias=True)


# --- Transfer Request endpoints ----------------------------------------------


@router.get(
    "/transfer-requests",
    response_model=TransferRequestListEnvelope,
    response_model_exclude_unset=True,
)
def list_transfer_requests(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    from_facility: str | None = None,
    to_facility: str | None = None,
    employee_id: str | None = None,
    request_no: str | None = None,
    request_date_from: date | None = None,
    request_date_thru: date | None = None,
):
    _require_stock_read(actor)
    tenant_id = actor.tenant_id
    stmt = select(TransferRequest).where(
        TransferRequest.tenant_id == tenant_id,
        TransferRequest.deleted_at.is_(None),
    )
    if status_filter is not None:
        stmt = stmt.where(TransferRequest.status == status_filter)
    if from_facility is not None:
        stmt = stmt.where(TransferRequest.from_facility == from_facility)
    if to_facility is not None:
        stmt = stmt.where(TransferRequest.to_facility == to_facility)
    if employee_id is not None:
        stmt = stmt.where(TransferRequest.employee_id == employee_id)
    if request_no is not None:
        stmt = stmt.where(TransferRequest.request_no == request_no)
    if request_date_from is not None:
        stmt = stmt.where(TransferRequest.request_date >= request_date_from)
    if request_date_thru is not None:
        stmt = stmt.where(TransferRequest.request_date <= request_date_thru)
    rows = db.scalars(stmt.order_by(TransferRequest.created_at.desc(), TransferRequest.id.desc())).all()
    data = [_render_request(db, tenant_id, row) for row in rows]
    return envelope(data, total=len(data))


@router.post(
    "/transfer-requests",
    status_code=status.HTTP_201_CREATED,
    response_model=TransferRequestEnvelope,
    response_model_exclude_unset=True,
)
def create_transfer_request(
    payload: CreateTransferRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    if payload.employee_id is not None:
        get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    from_fac, from_id, to_fac, to_id = _resolve_facility_pair(
        db, tenant_id,
        payload.from_facility, payload.from_facility_id,
        payload.to_facility, payload.to_facility_id,
    )
    for row in payload.items:
        _validate_product_sku(db, tenant_id, row.product_id, row.sku_id)

    request_no = payload.request_no or _next_transfer_no(db, TransferRequest, "request_no", "TR-", tenant_id)
    req = TransferRequest(
        tenant_id=tenant_id,
        request_no=request_no,
        from_facility=from_fac,
        from_facility_id=from_id,
        to_facility=to_fac,
        to_facility_id=to_id,
        employee_id=payload.employee_id,
        title=payload.title,
        request_date=payload.request_date,
        expected_date=payload.expected_date,
        status=payload.status,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(req)
    db.flush()
    for idx, row in enumerate(payload.items, start=1):
        db.add(
            TransferRequestItem(
                tenant_id=tenant_id,
                request_id=req.id,
                line_no=row.line_no if row.line_no is not None else idx,
                product_id=row.product_id,
                sku_id=row.sku_id,
                requested_quantity=row.requested_quantity,
                fulfilled_quantity=row.fulfilled_quantity,
                notes=row.notes,
                custom_fields_jsonb=row.custom_fields,
            )
        )
    record_audit(db, tenant_id=tenant_id, action="transfer_request.created", entity_type="transfer_request",
                 entity_id=req.id, actor=actor.label,
                 detail={"request_no": request_no, "status": req.status, "lines": len(payload.items)})
    commit_or_conflict(db, f"request_no {request_no!r} already exists in this workspace")
    db.refresh(req)
    return envelope(_render_request(db, tenant_id, req))


@router.get(
    "/transfer-requests/{request_id}",
    response_model=TransferRequestEnvelope,
    response_model_exclude_unset=True,
)
def get_transfer_request(
    request_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    _require_stock_read(actor)
    tenant_id = actor.tenant_id
    req = get_active_document_or_404(db, TransferRequest, tenant_id, request_id)
    return envelope(_render_request(db, tenant_id, req))


@router.patch(
    "/transfer-requests/{request_id}",
    response_model=TransferRequestEnvelope,
    response_model_exclude_unset=True,
)
def update_transfer_request(
    request_id: str,
    payload: UpdateTransferRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    req = get_active_document_or_404(db, TransferRequest, tenant_id, request_id)
    updates = payload.model_dump(exclude_unset=True)
    if "custom_fields" in updates:
        req.custom_fields_jsonb = updates.pop("custom_fields")
    changed = {field: {"from": getattr(req, field), "to": value} for field, value in updates.items()
               if getattr(req, field) != value}
    for field, value in updates.items():
        setattr(req, field, value)
    record_audit(db, tenant_id=tenant_id, action="transfer_request.updated", entity_type="transfer_request",
                 entity_id=req.id, actor=actor.label,
                 detail={k: _changes(v) for k, v in changed.items()})
    db.commit()
    db.refresh(req)
    return envelope(_render_request(db, tenant_id, req))


# --- Actual Stock Transfer endpoints -----------------------------------------


@router.get(
    "/stock-transfers",
    response_model=StockTransferListEnvelope,
    response_model_exclude_unset=True,
)
def list_stock_transfers(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    transfer_request_id: str | None = None,
    from_facility: str | None = None,
    to_facility: str | None = None,
    employee_id: str | None = None,
    transfer_no: str | None = None,
    in_transit_only: bool = False,
    transfer_date_from: date | None = None,
    transfer_date_thru: date | None = None,
):
    _require_stock_read(actor)
    tenant_id = actor.tenant_id
    stmt = select(StockTransfer).where(
        StockTransfer.tenant_id == tenant_id,
        StockTransfer.deleted_at.is_(None),
    )
    if status_filter is not None:
        stmt = stmt.where(StockTransfer.status == status_filter)
    if transfer_request_id is not None:
        stmt = stmt.where(StockTransfer.transfer_request_id == transfer_request_id)
    if from_facility is not None:
        stmt = stmt.where(StockTransfer.from_facility == from_facility)
    if to_facility is not None:
        stmt = stmt.where(StockTransfer.to_facility == to_facility)
    if employee_id is not None:
        stmt = stmt.where(StockTransfer.employee_id == employee_id)
    if transfer_no is not None:
        stmt = stmt.where(StockTransfer.transfer_no == transfer_no)
    if in_transit_only:
        stmt = stmt.where(
            StockTransfer.outbound_posted_at.is_not(None),
            StockTransfer.inbound_posted_at.is_(None),
        )
    if transfer_date_from is not None:
        stmt = stmt.where(StockTransfer.transfer_date >= transfer_date_from)
    if transfer_date_thru is not None:
        stmt = stmt.where(StockTransfer.transfer_date <= transfer_date_thru)
    rows = db.scalars(stmt.order_by(StockTransfer.created_at.desc(), StockTransfer.id.desc())).all()
    data = [_render_transfer(db, tenant_id, row) for row in rows]
    return envelope(data, total=len(data))


@router.post(
    "/stock-transfers",
    status_code=status.HTTP_201_CREATED,
    response_model=StockTransferEnvelope,
    response_model_exclude_unset=True,
)
def create_stock_transfer(
    payload: CreateStockTransferRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    if payload.employee_id is not None:
        get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    source_request = None
    if payload.transfer_request_id is not None:
        source_request = get_active_document_or_404(db, TransferRequest, tenant_id, payload.transfer_request_id)

    from_fac, from_id, to_fac, to_id = _resolve_facility_pair(
        db,
        tenant_id,
        payload.from_facility or (source_request.from_facility if source_request else None),
        payload.from_facility_id or (source_request.from_facility_id if source_request else None),
        payload.to_facility or (source_request.to_facility if source_request else None),
        payload.to_facility_id or (source_request.to_facility_id if source_request else None),
    )

    linked_request_items: dict[str, TransferRequestItem] = {}
    for row in payload.items:
        _validate_product_sku(db, tenant_id, row.product_id, row.sku_id)
        if row.transfer_request_item_id is not None:
            req_item = get_scoped_or_404(db, TransferRequestItem, tenant_id, row.transfer_request_item_id)
            if req_item.deleted_at is not None:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="transfer_request_item not found")
            if source_request is not None and req_item.request_id != source_request.id:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail="transfer_request_item_id belongs to a different transfer_request",
                )
            linked_request_items[row.transfer_request_item_id] = req_item

    transfer_no = payload.transfer_no or _next_transfer_no(db, StockTransfer, "transfer_no", "ST-", tenant_id)
    transfer = StockTransfer(
        tenant_id=tenant_id,
        transfer_no=transfer_no,
        transfer_request_id=payload.transfer_request_id,
        from_facility=from_fac,
        from_facility_id=from_id,
        to_facility=to_fac,
        to_facility_id=to_id,
        employee_id=payload.employee_id,
        title=payload.title,
        transfer_date=payload.transfer_date,
        shipped_at=payload.shipped_at,
        received_at=payload.received_at,
        carrier=payload.carrier,
        tracking_no=payload.tracking_no,
        status=payload.status,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(transfer)
    db.flush()
    for idx, row in enumerate(payload.items, start=1):
        db.add(
            StockTransferItem(
                tenant_id=tenant_id,
                transfer_id=transfer.id,
                line_no=row.line_no if row.line_no is not None else idx,
                product_id=row.product_id,
                sku_id=row.sku_id,
                lot_id=row.lot_id,
                transfer_request_item_id=row.transfer_request_item_id,
                quantity=row.quantity,
                received_quantity=row.received_quantity,
                unit_cost=row.unit_cost,
                notes=row.notes,
                custom_fields_jsonb=row.custom_fields,
            )
        )
        if row.transfer_request_item_id is not None:
            req_item = linked_request_items[row.transfer_request_item_id]
            req_item.fulfilled_quantity = round(float(req_item.fulfilled_quantity or 0) + float(row.quantity), 4)
    record_audit(db, tenant_id=tenant_id, action="stock_transfer.created", entity_type="stock_transfer",
                 entity_id=transfer.id, actor=actor.label,
                 detail={"transfer_no": transfer_no, "status": transfer.status, "lines": len(payload.items),
                         "transfer_request_id": payload.transfer_request_id})
    commit_or_conflict(db, f"transfer_no {transfer_no!r} already exists in this workspace")
    db.refresh(transfer)
    return envelope(_render_transfer(db, tenant_id, transfer))


@router.get(
    "/stock-transfers/{transfer_id}",
    response_model=StockTransferEnvelope,
    response_model_exclude_unset=True,
)
def get_stock_transfer(
    transfer_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    _require_stock_read(actor)
    tenant_id = actor.tenant_id
    transfer = get_active_document_or_404(db, StockTransfer, tenant_id, transfer_id)
    return envelope(_render_transfer(db, tenant_id, transfer))


@router.patch(
    "/stock-transfers/{transfer_id}",
    response_model=StockTransferEnvelope,
    response_model_exclude_unset=True,
)
def update_stock_transfer(
    transfer_id: str,
    payload: UpdateStockTransferRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    transfer = get_active_document_or_404(db, StockTransfer, tenant_id, transfer_id)
    updates = payload.model_dump(exclude_unset=True)
    if "custom_fields" in updates:
        transfer.custom_fields_jsonb = updates.pop("custom_fields")
    changed = {field: {"from": getattr(transfer, field), "to": value} for field, value in updates.items()
               if getattr(transfer, field) != value}
    for field, value in updates.items():
        setattr(transfer, field, value)
    record_audit(db, tenant_id=tenant_id, action="stock_transfer.updated", entity_type="stock_transfer",
                 entity_id=transfer.id, actor=actor.label,
                 detail={k: _changes(v) for k, v in changed.items()})
    db.commit()
    db.refresh(transfer)
    return envelope(_render_transfer(db, tenant_id, transfer))


@router.post(
    "/stock-transfers/{transfer_id}/post-outbound",
    response_model=StockTransferEnvelope,
    response_model_exclude_unset=True,
)
def post_stock_transfer_outbound(
    transfer_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Deduct transferred quantities from `from_facility` in the inventory
    ledger. Idempotent: refuses to post twice."""
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    transfer = get_active_document_or_404(db, StockTransfer, tenant_id, transfer_id)
    if transfer.outbound_posted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"transfer {transfer.transfer_no} outbound stock was already posted",
        )
    items = db.scalars(
        select(StockTransferItem).where(
            StockTransferItem.tenant_id == tenant_id,
            StockTransferItem.transfer_id == transfer.id,
            StockTransferItem.deleted_at.is_(None),
        )
    ).all()
    if not items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="cannot post stock on a transfer with no items",
        )
    now = datetime.now(timezone.utc)
    who = attributed(actor, None)
    for line in items:
        pos = find_inventory_item(
            db, tenant_id, line.product_id, line.sku_id, transfer.from_facility, line.lot_id or ""
        )
        if pos is None:
            pos = InventoryItem(
                tenant_id=tenant_id,
                product_id=line.product_id,
                sku_id=line.sku_id,
                facility=transfer.from_facility,
                facility_id=transfer.from_facility_id,
                lot_id=line.lot_id or "",
                unit_cost=line.unit_cost,
            )
            db.add(pos)
            db.flush()
        post_inventory_detail(
            db,
            item=pos,
            quantity_on_hand_diff=-float(line.quantity),
            reason="transfer",
            description=f"transfer {transfer.transfer_no} outbound to {transfer.to_facility}",
            entity_type="stock_transfer_item",
            entity_id=line.id,
            created_by=who,
        )
    transfer.outbound_posted_at = now
    if transfer.shipped_at is None:
        transfer.shipped_at = now
    if transfer.status == "draft":
        transfer.status = "in_transit"
    record_audit(db, tenant_id=tenant_id, action="stock_transfer.outbound_posted", entity_type="stock_transfer",
                 entity_id=transfer.id, actor=actor.label,
                 detail={"from_facility": transfer.from_facility, "lines": len(items), "status": transfer.status})
    db.commit()
    db.refresh(transfer)
    return envelope(_render_transfer(db, tenant_id, transfer))


@router.post(
    "/stock-transfers/{transfer_id}/post-inbound",
    response_model=StockTransferEnvelope,
    response_model_exclude_unset=True,
)
def post_stock_transfer_inbound(
    transfer_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    payload: PostInboundTransferRequest | None = None,
):
    """Receive transferred quantities into `to_facility` in the inventory
    ledger. Optional `lines` record actual `received_quantity` per line so
    shortages or overages are preserved rather than flattened."""
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    transfer = get_active_document_or_404(db, StockTransfer, tenant_id, transfer_id)
    if transfer.inbound_posted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"transfer {transfer.transfer_no} inbound stock was already posted",
        )
    items = db.scalars(
        select(StockTransferItem).where(
            StockTransferItem.tenant_id == tenant_id,
            StockTransferItem.transfer_id == transfer.id,
            StockTransferItem.deleted_at.is_(None),
        )
    ).all()
    if not items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="cannot post stock on a transfer with no items",
        )
    by_id = {line.id: line for line in items}
    stated_received: dict[str, float] = {}
    if payload and payload.lines:
        for entry in payload.lines:
            if entry.transfer_item_id not in by_id:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"transfer_item_id {entry.transfer_item_id} not found on this transfer",
                )
            stated_received[entry.transfer_item_id] = float(entry.received_quantity)

    now = datetime.now(timezone.utc)
    who = attributed(actor, None)
    for line in items:
        if line.id in stated_received:
            recv_qty = stated_received[line.id]
            line.received_quantity = recv_qty
        elif line.received_quantity is not None:
            recv_qty = float(line.received_quantity)
        else:
            recv_qty = float(line.quantity)
            line.received_quantity = recv_qty
        if recv_qty <= 0:
            continue
        pos = find_inventory_item(
            db, tenant_id, line.product_id, line.sku_id, transfer.to_facility, line.lot_id or ""
        )
        if pos is None:
            pos = InventoryItem(
                tenant_id=tenant_id,
                product_id=line.product_id,
                sku_id=line.sku_id,
                facility=transfer.to_facility,
                facility_id=transfer.to_facility_id,
                lot_id=line.lot_id or "",
                unit_cost=line.unit_cost,
            )
            db.add(pos)
            db.flush()
        post_inventory_detail(
            db,
            item=pos,
            quantity_on_hand_diff=recv_qty,
            reason="transfer",
            description=f"transfer {transfer.transfer_no} inbound from {transfer.from_facility}",
            entity_type="stock_transfer_item",
            entity_id=line.id,
            created_by=who,
        )
    transfer.inbound_posted_at = now
    if transfer.received_at is None:
        transfer.received_at = now
    if transfer.status in ("draft", "in_transit"):
        transfer.status = "received"
    record_audit(db, tenant_id=tenant_id, action="stock_transfer.inbound_posted", entity_type="stock_transfer",
                 entity_id=transfer.id, actor=actor.label,
                 detail={"to_facility": transfer.to_facility,
                         "received": {line.id: float(line.received_quantity or 0) for line in items}})
    db.commit()
    db.refresh(transfer)
    return envelope(_render_transfer(db, tenant_id, transfer))
