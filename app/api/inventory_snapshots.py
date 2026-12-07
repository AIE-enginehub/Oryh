"""Historical inventory snapshots (daily & month-end, product & SKU granularity).

Preserves point-in-time ERP inventory facts alongside `expected_in` and
`expected_out` without mutating the live `inventory_items` ledger, and keeps a
strict three-way distinction between real zero (`0`), negative stock (`< 0`),
and missing observations (`observation_status='missing'`, `quantity_on_hand=None`).
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import envelope, get_scoped_or_404
from app.api.deps import Actor, get_actor, require_permission
from app.api.visibility import require_stock_read
from app.db.session import get_db
from app.models import Facility, InventorySnapshot, Product, ProductSku, new_id
from app.schemas import APIModel, Envelope, ListEnvelope, RequestModel
from app.services.audit import record_audit

router = APIRouter()

SnapshotType = Literal["daily", "month_end"]
ObservationStatus = Literal["observed", "missing"]
SnapshotGranularity = Literal["product", "sku"]
StockStateFilter = Literal["positive", "zero", "negative", "missing"]


# --- Schemas -----------------------------------------------------------------


class InventorySnapshotRowInput(RequestModel):
    snapshot_type: SnapshotType
    snapshot_date: date
    period_key: str | None = Field(default=None, max_length=16)
    product_id: str | None = None
    product_code: str | None = Field(default=None, max_length=64)
    sku_id: str | None = None
    sku_code: str | None = Field(default=None, max_length=64)
    facility: str = Field(default="", max_length=100)
    facility_id: str | None = None
    lot_id: str = Field(default="", max_length=64)
    observation_status: ObservationStatus | None = None
    quantity_on_hand: float | None = Field(default=None, ge=-99_999_999.9999, le=99_999_999.9999)
    available_to_promise: float | None = Field(default=None, ge=-99_999_999.9999, le=99_999_999.9999)
    expected_in: float | None = Field(default=None, ge=0, le=99_999_999.9999)
    expected_out: float | None = Field(default=None, ge=0, le=99_999_999.9999)
    unit_cost: float | None = Field(default=None, ge=0, le=9_999_999.99)
    stock_value: float | None = Field(default=None, ge=-999_999_999_999.99, le=999_999_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    source: str | None = Field(default=None, max_length=50)
    collected_at: datetime | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BulkInventorySnapshotImportRequest(RequestModel):
    dry_run: bool = False
    rows: list[InventorySnapshotRowInput] = Field(min_length=1, max_length=1000)


class InventorySnapshotRead(APIModel):
    id: str
    snapshot_type: SnapshotType
    snapshot_date: date
    period_key: str | None = None
    product_id: str
    sku_id: str | None = None
    granularity: SnapshotGranularity
    facility: str
    facility_id: str | None = None
    lot_id: str
    observation_status: ObservationStatus
    stock_state: StockStateFilter
    quantity_on_hand: float | None = None
    available_to_promise: float | None = None
    expected_in: float | None = None
    expected_out: float | None = None
    unit_cost: float | None = None
    stock_value: float | None = None
    currency: str
    source: str | None = None
    collected_at: datetime | None = None
    remarks: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime | None = None


class InventorySnapshotImportResult(BaseModel):
    dry_run: bool
    applied: bool
    created: int
    updated: int
    total: int


class InventorySnapshotCoverageRead(BaseModel):
    snapshot_type: SnapshotType
    date_from: date | None = None
    date_thru: date | None = None
    total_rows: int
    observed_positive: int
    observed_zero: int
    observed_negative: int
    explicit_missing: int
    total_quantity_on_hand: float
    total_expected_in: float
    total_expected_out: float


InventorySnapshotEnvelope = Envelope[InventorySnapshotRead]
InventorySnapshotListEnvelope = ListEnvelope[InventorySnapshotRead]
InventorySnapshotImportEnvelope = Envelope[InventorySnapshotImportResult]
InventorySnapshotCoverageEnvelope = Envelope[InventorySnapshotCoverageRead]


# --- Helpers -----------------------------------------------------------------


def _stock_state(row: InventorySnapshot) -> StockStateFilter:
    if row.observation_status == "missing" or row.quantity_on_hand is None:
        return "missing"
    qty = float(row.quantity_on_hand)
    if qty == 0:
        return "zero"
    return "negative" if qty < 0 else "positive"


def _render_snapshot(row: InventorySnapshot) -> dict:
    return InventorySnapshotRead(
        id=row.id,
        snapshot_type=row.snapshot_type,
        snapshot_date=row.snapshot_date,
        period_key=row.period_key,
        product_id=row.product_id,
        sku_id=row.sku_id,
        granularity="sku" if row.sku_id is not None else "product",
        facility=row.facility,
        facility_id=row.facility_id,
        lot_id=row.lot_id,
        observation_status=row.observation_status,
        stock_state=_stock_state(row),
        quantity_on_hand=float(row.quantity_on_hand) if row.quantity_on_hand is not None else None,
        available_to_promise=float(row.available_to_promise) if row.available_to_promise is not None else None,
        expected_in=float(row.expected_in) if row.expected_in is not None else None,
        expected_out=float(row.expected_out) if row.expected_out is not None else None,
        unit_cost=float(row.unit_cost) if row.unit_cost is not None else None,
        stock_value=float(row.stock_value) if row.stock_value is not None else None,
        currency=row.currency,
        source=row.source,
        collected_at=row.collected_at,
        remarks=row.remarks,
        metadata=row.metadata_jsonb or {},
        created_at=row.created_at,
        updated_at=row.updated_at,
    ).model_dump(by_alias=True)


def _resolve_snapshot_row(db: Session, tenant_id: str, payload: InventorySnapshotRowInput) -> dict:
    obs_status = payload.observation_status or ("missing" if payload.quantity_on_hand is None else "observed")
    if obs_status == "observed" and payload.quantity_on_hand is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="observed snapshot requires quantity_on_hand (use 0 for real zero, or observation_status='missing')",
        )
    if obs_status == "missing" and payload.quantity_on_hand is not None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="missing snapshot must leave quantity_on_hand null",
        )

    sku: ProductSku | None = None
    if payload.sku_id is not None:
        sku = get_scoped_or_404(db, ProductSku, tenant_id, payload.sku_id)
    elif payload.sku_code:
        sku = db.scalar(
            select(ProductSku).where(
                ProductSku.tenant_id == tenant_id,
                ProductSku.sku_code == payload.sku_code.strip(),
            )
        )
        if sku is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"sku_code {payload.sku_code!r} not found",
            )

    product_id = payload.product_id
    if product_id is not None:
        get_scoped_or_404(db, Product, tenant_id, product_id)
    elif payload.product_code:
        prod = db.scalar(
            select(Product).where(
                Product.tenant_id == tenant_id,
                Product.product_code == payload.product_code.strip(),
            )
        )
        if prod is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"product_code {payload.product_code!r} not found",
            )
        product_id = prod.id
    elif sku is not None:
        product_id = sku.product_id
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="product_id, product_code, sku_id, or sku_code is required",
        )

    if sku is not None and sku.product_id != product_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="sku does not belong to the specified product",
        )

    facility_name = payload.facility.strip()
    facility_id = payload.facility_id
    if facility_id is not None:
        fac = get_scoped_or_404(db, Facility, tenant_id, facility_id)
        if not facility_name:
            facility_name = fac.name

    period_key = payload.period_key
    if period_key is None and payload.snapshot_type == "month_end":
        period_key = payload.snapshot_date.strftime("%Y-%m")

    return {
        "snapshot_type": payload.snapshot_type,
        "snapshot_date": payload.snapshot_date,
        "period_key": period_key,
        "product_id": product_id,
        "sku_id": sku.id if sku is not None else None,
        "facility": facility_name,
        "facility_id": facility_id,
        "lot_id": payload.lot_id.strip(),
        "observation_status": obs_status,
        "quantity_on_hand": payload.quantity_on_hand,
        "available_to_promise": payload.available_to_promise,
        "expected_in": payload.expected_in,
        "expected_out": payload.expected_out,
        "unit_cost": payload.unit_cost,
        "stock_value": payload.stock_value,
        "currency": payload.currency,
        "source": payload.source,
        "collected_at": payload.collected_at,
        "remarks": payload.remarks,
        "metadata_jsonb": payload.metadata,
    }


def _upsert_snapshot(db: Session, tenant_id: str, values: dict) -> tuple[InventorySnapshot, bool]:
    stmt = select(InventorySnapshot).where(
        InventorySnapshot.tenant_id == tenant_id,
        InventorySnapshot.snapshot_type == values["snapshot_type"],
        InventorySnapshot.snapshot_date == values["snapshot_date"],
        InventorySnapshot.facility == values["facility"],
        InventorySnapshot.lot_id == values["lot_id"],
    )
    if values["source"] is None:
        stmt = stmt.where(InventorySnapshot.source.is_(None))
    else:
        stmt = stmt.where(InventorySnapshot.source == values["source"])
    if values["sku_id"] is None:
        stmt = stmt.where(
            InventorySnapshot.sku_id.is_(None),
            InventorySnapshot.product_id == values["product_id"],
        )
    else:
        stmt = stmt.where(InventorySnapshot.sku_id == values["sku_id"])
    existing = db.scalar(stmt)
    if existing is not None:
        for key, val in values.items():
            setattr(existing, key, val)
        return existing, False
    row = InventorySnapshot(id=new_id(), tenant_id=tenant_id, **values)
    db.add(row)
    return row, True


# --- Endpoints ---------------------------------------------------------------


@router.post(
    "/inventory-snapshots",
    status_code=status.HTTP_201_CREATED,
    response_model=InventorySnapshotEnvelope,
    response_model_exclude_unset=True,
)
def upsert_inventory_snapshot(
    payload: InventorySnapshotRowInput,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    values = _resolve_snapshot_row(db, tenant_id, payload)
    row, is_new = _upsert_snapshot(db, tenant_id, values)
    record_audit(db, tenant_id=actor.tenant_id, action=f"inventory_snapshot.{'created' if is_new else 'updated'}",
                 entity_type="inventory_snapshot", entity_id=row.id, actor=actor.label)
    db.commit()
    db.refresh(row)
    return envelope(_render_snapshot(row))


@router.post(
    "/inventory-snapshots/import",
    response_model=InventorySnapshotImportEnvelope,
    response_model_exclude_unset=True,
)
def import_inventory_snapshots(
    payload: BulkInventorySnapshotImportRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "inventory.manage")
    created = 0
    updated = 0
    for item in payload.rows:
        values = _resolve_snapshot_row(db, tenant_id, item)
        row, is_new = _upsert_snapshot(db, tenant_id, values)
        record_audit(db, tenant_id=actor.tenant_id, action=f"inventory_snapshot.{'created' if is_new else 'updated'}",
                     entity_type="inventory_snapshot", entity_id=row.id, actor=actor.label)
        if is_new:
            created += 1
        else:
            updated += 1
    if payload.dry_run:
        db.rollback()
    else:
        db.commit()
    return envelope(
        InventorySnapshotImportResult(
            dry_run=payload.dry_run,
            applied=not payload.dry_run,
            created=created,
            updated=updated,
            total=len(payload.rows),
        ).model_dump()
    )


@router.get(
    "/inventory-snapshots",
    response_model=InventorySnapshotListEnvelope,
    response_model_exclude_unset=True,
)
def list_inventory_snapshots(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    snapshot_type: SnapshotType | None = None,
    snapshot_date: date | None = None,
    date_from: date | None = None,
    date_thru: date | None = None,
    period_key: str | None = None,
    facility: str | None = None,
    facility_id: str | None = None,
    product_id: str | None = None,
    sku_id: str | None = None,
    granularity: SnapshotGranularity | None = None,
    observation_status: ObservationStatus | None = None,
    stock_state: StockStateFilter | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
):
    require_stock_read(actor)
    stmt = select(InventorySnapshot).where(InventorySnapshot.tenant_id == actor.tenant_id)
    if snapshot_type is not None:
        stmt = stmt.where(InventorySnapshot.snapshot_type == snapshot_type)
    if snapshot_date is not None:
        stmt = stmt.where(InventorySnapshot.snapshot_date == snapshot_date)
    if date_from is not None:
        stmt = stmt.where(InventorySnapshot.snapshot_date >= date_from)
    if date_thru is not None:
        stmt = stmt.where(InventorySnapshot.snapshot_date <= date_thru)
    if period_key is not None:
        stmt = stmt.where(InventorySnapshot.period_key == period_key)
    if facility is not None:
        stmt = stmt.where(InventorySnapshot.facility == facility)
    if facility_id is not None:
        stmt = stmt.where(InventorySnapshot.facility_id == facility_id)
    if product_id is not None:
        stmt = stmt.where(InventorySnapshot.product_id == product_id)
    if sku_id is not None:
        stmt = stmt.where(InventorySnapshot.sku_id == sku_id)
    if granularity == "product":
        stmt = stmt.where(InventorySnapshot.sku_id.is_(None))
    elif granularity == "sku":
        stmt = stmt.where(InventorySnapshot.sku_id.is_not(None))
    if observation_status is not None:
        stmt = stmt.where(InventorySnapshot.observation_status == observation_status)
    if stock_state == "missing":
        stmt = stmt.where(InventorySnapshot.observation_status == "missing")
    elif stock_state == "zero":
        stmt = stmt.where(
            InventorySnapshot.observation_status == "observed",
            InventorySnapshot.quantity_on_hand == 0,
        )
    elif stock_state == "negative":
        stmt = stmt.where(
            InventorySnapshot.observation_status == "observed",
            InventorySnapshot.quantity_on_hand < 0,
        )
    elif stock_state == "positive":
        stmt = stmt.where(
            InventorySnapshot.observation_status == "observed",
            InventorySnapshot.quantity_on_hand > 0,
        )
    rows = db.scalars(
        stmt.order_by(InventorySnapshot.snapshot_date.desc(), InventorySnapshot.id.asc()).limit(limit)
    ).all()
    data = [_render_snapshot(row) for row in rows]
    return envelope(data, total=len(data))


@router.get(
    "/inventory-snapshots/coverage",
    response_model=InventorySnapshotCoverageEnvelope,
    response_model_exclude_unset=True,
)
def get_inventory_snapshot_coverage(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    snapshot_type: SnapshotType = "daily",
    date_from: date | None = None,
    date_thru: date | None = None,
    facility: str | None = None,
    product_id: str | None = None,
    granularity: SnapshotGranularity | None = None,
):
    """Aggregate snapshot counts separating positive, real zero, negative, and
    explicit missing observations alongside total expected_in and expected_out."""
    require_stock_read(actor)
    stmt = select(InventorySnapshot).where(
        InventorySnapshot.tenant_id == actor.tenant_id,
        InventorySnapshot.snapshot_type == snapshot_type,
    )
    if date_from is not None:
        stmt = stmt.where(InventorySnapshot.snapshot_date >= date_from)
    if date_thru is not None:
        stmt = stmt.where(InventorySnapshot.snapshot_date <= date_thru)
    if facility is not None:
        stmt = stmt.where(InventorySnapshot.facility == facility)
    if product_id is not None:
        stmt = stmt.where(InventorySnapshot.product_id == product_id)
    if granularity == "product":
        stmt = stmt.where(InventorySnapshot.sku_id.is_(None))
    elif granularity == "sku":
        stmt = stmt.where(InventorySnapshot.sku_id.is_not(None))
    rows = db.scalars(stmt).all()

    pos = zero = neg = missing = 0
    total_qoh = total_in = total_out = 0.0
    for row in rows:
        state = _stock_state(row)
        if state == "positive":
            pos += 1
            total_qoh += float(row.quantity_on_hand or 0)
        elif state == "zero":
            zero += 1
        elif state == "negative":
            neg += 1
            total_qoh += float(row.quantity_on_hand or 0)
        else:
            missing += 1
        if row.expected_in is not None:
            total_in += float(row.expected_in)
        if row.expected_out is not None:
            total_out += float(row.expected_out)

    return envelope(
        InventorySnapshotCoverageRead(
            snapshot_type=snapshot_type,
            date_from=date_from,
            date_thru=date_thru,
            total_rows=len(rows),
            observed_positive=pos,
            observed_zero=zero,
            observed_negative=neg,
            explicit_missing=missing,
            total_quantity_on_hand=round(total_qoh, 4),
            total_expected_in=round(total_in, 4),
            total_expected_out=round(total_out, 4),
        ).model_dump()
    )
