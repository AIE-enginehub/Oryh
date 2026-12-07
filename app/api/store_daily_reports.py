"""Store daily operating reports: business date vs collection date, foot
traffic, weather, daily/monthly targets, reported sales, and customer profiles."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import envelope, get_scoped_or_404
from app.api.deps import Actor, get_actor, require_permission
from app.api.visibility import FAMILY_BY_MODEL, can_read_all
from app.db.session import get_db
from app.models import Employee, SalesOrder, Store, StoreDailyReport, new_id
from app.schemas import APIModel, Envelope, ListEnvelope, RequestModel
from app.services.audit import record_audit

router = APIRouter()


def _require_store_report_read(actor: Actor) -> None:
    if not can_read_all(actor, FAMILY_BY_MODEL[SalesOrder]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="requires capability order.read_all")


class StoreDailyReportInput(RequestModel):
    store_id: str | None = None
    store_code: str | None = Field(default=None, max_length=64)
    store_name_snapshot: str | None = Field(default=None, max_length=200)
    business_date: date
    create_revision: bool = False
    source_ref: str | None = Field(default=None, max_length=200)
    collected_date: date | None = None
    collected_at: datetime | None = None
    employee_id: str | None = None
    employee_code: str | None = Field(default=None, max_length=64)
    foot_traffic: int | None = Field(default=None, ge=0)
    entering_traffic: int | None = Field(default=None, ge=0)
    transaction_count: int | None = Field(default=None, ge=0)
    weather_condition: str | None = Field(default=None, max_length=50)
    temp_min_c: float | None = Field(default=None, ge=-80, le=80)
    temp_max_c: float | None = Field(default=None, ge=-80, le=80)
    weather_notes: str | None = Field(default=None, max_length=200)
    daily_target_amount: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    monthly_target_amount: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    mtd_target_amount: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    reported_sales_amount: float | None = Field(default=None, ge=-999_999_999_999.99, le=999_999_999_999.99)
    reported_units_sold: float | None = Field(default=None, ge=-99_999_999.9999, le=99_999_999.9999)
    reported_return_amount: float | None = Field(default=None, ge=-999_999_999_999.99, le=999_999_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    customer_profile: dict[str, Any] = Field(default_factory=dict)
    source: str | None = Field(default=None, max_length=50)
    remarks: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _temp_order(self) -> "StoreDailyReportInput":
        if self.temp_min_c is not None and self.temp_max_c is not None and self.temp_max_c < self.temp_min_c:
            raise ValueError("temp_max_c must be greater than or equal to temp_min_c")
        return self


class BulkStoreDailyReportImportRequest(RequestModel):
    dry_run: bool = False
    rows: list[StoreDailyReportInput] = Field(min_length=1, max_length=1000)


class StoreDailyReportRead(APIModel):
    id: str
    store_id: str | None = None
    store_name: str | None = None
    store_name_snapshot: str | None = None
    business_date: date
    revision_no: int = 1
    is_latest: bool = True
    source_ref: str | None = None
    collected_date: date | None = None
    collected_at: datetime | None = None
    employee_id: str | None = None
    foot_traffic: int | None = None
    entering_traffic: int | None = None
    transaction_count: int | None = None
    conversion_rate: float | None = None
    weather_condition: str | None = None
    temp_min_c: float | None = None
    temp_max_c: float | None = None
    weather_notes: str | None = None
    daily_target_amount: float | None = None
    monthly_target_amount: float | None = None
    mtd_target_amount: float | None = None
    reported_sales_amount: float | None = None
    reported_units_sold: float | None = None
    reported_return_amount: float | None = None
    daily_target_achievement: float | None = None
    currency: str
    customer_profile: dict[str, Any] = Field(default_factory=dict)
    source: str | None = None
    remarks: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime | None = None


class StoreDailyReportImportResult(BaseModel):
    dry_run: bool
    applied: bool
    created: int
    updated: int
    total: int


class StoreDailyReportSummaryRead(BaseModel):
    report_count: int
    total_foot_traffic: int
    total_transaction_count: int
    overall_conversion_rate: float | None = None
    total_daily_target_amount: float
    total_reported_sales_amount: float
    overall_target_achievement: float | None = None
    weather_days: dict[str, int]


StoreDailyReportEnvelope = Envelope[StoreDailyReportRead]
StoreDailyReportListEnvelope = ListEnvelope[StoreDailyReportRead]
StoreDailyReportImportEnvelope = Envelope[StoreDailyReportImportResult]
StoreDailyReportSummaryEnvelope = Envelope[StoreDailyReportSummaryRead]


def _render_report(row: StoreDailyReport, store_names: dict[str, str] | None = None) -> dict:
    conv = None
    if row.foot_traffic and row.foot_traffic > 0 and row.transaction_count is not None:
        conv = round(row.transaction_count / row.foot_traffic, 4)
    ach = None
    if row.daily_target_amount and float(row.daily_target_amount) > 0 and row.reported_sales_amount is not None:
        ach = round(float(row.reported_sales_amount) / float(row.daily_target_amount), 4)
    return StoreDailyReportRead(
        id=row.id,
        store_id=row.store_id,
        store_name=(store_names or {}).get(row.store_id) if row.store_id else row.store_name_snapshot,
        store_name_snapshot=row.store_name_snapshot,
        business_date=row.business_date,
        revision_no=row.revision_no,
        is_latest=row.is_latest,
        source_ref=row.source_ref,
        collected_date=row.collected_date,
        collected_at=row.collected_at,
        employee_id=row.employee_id,
        foot_traffic=row.foot_traffic,
        entering_traffic=row.entering_traffic,
        transaction_count=row.transaction_count,
        conversion_rate=conv,
        weather_condition=row.weather_condition,
        temp_min_c=float(row.temp_min_c) if row.temp_min_c is not None else None,
        temp_max_c=float(row.temp_max_c) if row.temp_max_c is not None else None,
        weather_notes=row.weather_notes,
        daily_target_amount=float(row.daily_target_amount) if row.daily_target_amount is not None else None,
        monthly_target_amount=float(row.monthly_target_amount) if row.monthly_target_amount is not None else None,
        mtd_target_amount=float(row.mtd_target_amount) if row.mtd_target_amount is not None else None,
        reported_sales_amount=float(row.reported_sales_amount) if row.reported_sales_amount is not None else None,
        reported_units_sold=float(row.reported_units_sold) if row.reported_units_sold is not None else None,
        reported_return_amount=float(row.reported_return_amount) if row.reported_return_amount is not None else None,
        daily_target_achievement=ach,
        currency=row.currency,
        customer_profile=row.customer_profile_jsonb or {},
        source=row.source,
        remarks=row.remarks,
        metadata=row.metadata_jsonb or {},
        created_at=row.created_at,
        updated_at=row.updated_at,
    ).model_dump(by_alias=True)


def _resolve_report(db: Session, tenant_id: str, payload: StoreDailyReportInput) -> tuple[Store | None, dict, bool]:
    store: Store | None = None
    if payload.store_id is not None:
        store = get_scoped_or_404(db, Store, tenant_id, payload.store_id)
    elif payload.store_code:
        store = db.scalar(
            select(Store).where(Store.tenant_id == tenant_id, Store.store_code == payload.store_code.strip())
        )
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"store_code {payload.store_code!r} not found")
    elif not (payload.store_name_snapshot and payload.store_name_snapshot.strip()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="store_id, store_code, or store_name_snapshot is required",
        )

    employee_id = payload.employee_id
    if employee_id is not None:
        get_scoped_or_404(db, Employee, tenant_id, employee_id)
    elif payload.employee_code:
        emp = db.scalar(
            select(Employee).where(Employee.tenant_id == tenant_id, Employee.employee_code == payload.employee_code.strip())
        )
        if emp is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"employee_code {payload.employee_code!r} not found")
        employee_id = emp.id

    snapshot = payload.store_name_snapshot.strip() if payload.store_name_snapshot else (store.name if store else None)
    return store, {
        "store_id": store.id if store is not None else None,
        "store_name_snapshot": snapshot,
        "business_date": payload.business_date,
        "source_ref": payload.source_ref,
        "collected_date": payload.collected_date,
        "collected_at": payload.collected_at,
        "employee_id": employee_id,
        "foot_traffic": payload.foot_traffic,
        "entering_traffic": payload.entering_traffic,
        "transaction_count": payload.transaction_count,
        "weather_condition": payload.weather_condition,
        "temp_min_c": payload.temp_min_c,
        "temp_max_c": payload.temp_max_c,
        "weather_notes": payload.weather_notes,
        "daily_target_amount": payload.daily_target_amount,
        "monthly_target_amount": payload.monthly_target_amount,
        "mtd_target_amount": payload.mtd_target_amount,
        "reported_sales_amount": payload.reported_sales_amount,
        "reported_units_sold": payload.reported_units_sold,
        "reported_return_amount": payload.reported_return_amount,
        "currency": payload.currency,
        "customer_profile_jsonb": payload.customer_profile,
        "source": payload.source,
        "remarks": payload.remarks,
        "metadata_jsonb": payload.metadata,
    }, payload.create_revision


def _upsert_report(
    db: Session, tenant_id: str, values: dict, *, create_revision: bool = False
) -> tuple[StoreDailyReport, bool]:
    existing: StoreDailyReport | None = None
    if values["store_id"] is not None:
        existing = db.scalar(
            select(StoreDailyReport).where(
                StoreDailyReport.tenant_id == tenant_id,
                StoreDailyReport.store_id == values["store_id"],
                StoreDailyReport.business_date == values["business_date"],
                StoreDailyReport.is_latest.is_(True),
            )
        )
    if existing is not None:
        if create_revision:
            existing.is_latest = False
            db.flush()
            row = StoreDailyReport(
                id=new_id(),
                tenant_id=tenant_id,
                revision_no=existing.revision_no + 1,
                is_latest=True,
                **values,
            )
            db.add(row)
            return row, True
        for key, val in values.items():
            setattr(existing, key, val)
        return existing, False
    row = StoreDailyReport(id=new_id(), tenant_id=tenant_id, revision_no=1, is_latest=True, **values)
    db.add(row)
    return row, True


@router.post(
    "/store-daily-reports",
    status_code=status.HTTP_201_CREATED,
    response_model=StoreDailyReportEnvelope,
    response_model_exclude_unset=True,
)
def upsert_store_daily_report(
    payload: StoreDailyReportInput,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "order.submit_own")
    store, values, create_revision = _resolve_report(db, tenant_id, payload)
    row, is_new = _upsert_report(db, tenant_id, values, create_revision=create_revision)
    record_audit(db, tenant_id=actor.tenant_id, action=f"store_daily_report.{'created' if is_new else 'updated'}",
                 entity_type="store_daily_report", entity_id=row.id, actor=actor.label)
    db.commit()
    db.refresh(row)
    names = {store.id: store.name} if store is not None else {}
    return envelope(_render_report(row, names))


@router.post(
    "/store-daily-reports/import",
    response_model=StoreDailyReportImportEnvelope,
    response_model_exclude_unset=True,
)
def import_store_daily_reports(
    payload: BulkStoreDailyReportImportRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "order.submit_own")
    created = 0
    updated = 0
    for item in payload.rows:
        _store, values, create_revision = _resolve_report(db, tenant_id, item)
        row, is_new = _upsert_report(db, tenant_id, values, create_revision=create_revision)
        record_audit(db, tenant_id=actor.tenant_id, action=f"store_daily_report.{'created' if is_new else 'updated'}",
                     entity_type="store_daily_report", entity_id=row.id, actor=actor.label)
        if is_new:
            created += 1
        else:
            updated += 1
    if payload.dry_run:
        db.rollback()
    else:
        db.commit()
    return envelope(
        StoreDailyReportImportResult(
            dry_run=payload.dry_run,
            applied=not payload.dry_run,
            created=created,
            updated=updated,
            total=len(payload.rows),
        ).model_dump()
    )


@router.get(
    "/store-daily-reports",
    response_model=StoreDailyReportListEnvelope,
    response_model_exclude_unset=True,
)
def list_store_daily_reports(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    store_id: str | None = None,
    business_date: date | None = None,
    date_from: date | None = None,
    date_thru: date | None = None,
    collected_date: date | None = None,
    weather_condition: str | None = None,
    source: str | None = None,
    latest_only: bool = True,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
):
    _require_store_report_read(actor)
    stmt = select(StoreDailyReport).where(StoreDailyReport.tenant_id == actor.tenant_id)
    if latest_only:
        stmt = stmt.where(StoreDailyReport.is_latest.is_(True))
    if store_id is not None:
        stmt = stmt.where(StoreDailyReport.store_id == store_id)
    if business_date is not None:
        stmt = stmt.where(StoreDailyReport.business_date == business_date)
    if date_from is not None:
        stmt = stmt.where(StoreDailyReport.business_date >= date_from)
    if date_thru is not None:
        stmt = stmt.where(StoreDailyReport.business_date <= date_thru)
    if collected_date is not None:
        stmt = stmt.where(StoreDailyReport.collected_date == collected_date)
    if weather_condition is not None:
        stmt = stmt.where(StoreDailyReport.weather_condition == weather_condition)
    if source is not None:
        stmt = stmt.where(StoreDailyReport.source == source)
    rows = db.scalars(
        stmt.order_by(StoreDailyReport.business_date.desc(), StoreDailyReport.revision_no.desc(), StoreDailyReport.id.asc()).limit(limit)
    ).all()
    store_ids = {r.store_id for r in rows if r.store_id is not None}
    names = (
        dict(db.execute(select(Store.id, Store.name).where(Store.id.in_(store_ids))).all())
        if store_ids
        else {}
    )
    data = [_render_report(r, names) for r in rows]
    return envelope(data, total=len(data))


@router.get(
    "/store-daily-reports/summary",
    response_model=StoreDailyReportSummaryEnvelope,
    response_model_exclude_unset=True,
)
def get_store_daily_reports_summary(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    store_id: str | None = None,
    date_from: date | None = None,
    date_thru: date | None = None,
    latest_only: bool = True,
):
    _require_store_report_read(actor)
    stmt = select(StoreDailyReport).where(StoreDailyReport.tenant_id == actor.tenant_id)
    if latest_only:
        stmt = stmt.where(StoreDailyReport.is_latest.is_(True))
    if store_id is not None:
        stmt = stmt.where(StoreDailyReport.store_id == store_id)
    if date_from is not None:
        stmt = stmt.where(StoreDailyReport.business_date >= date_from)
    if date_thru is not None:
        stmt = stmt.where(StoreDailyReport.business_date <= date_thru)
    rows = db.scalars(stmt).all()

    total_traffic = sum(r.foot_traffic or 0 for r in rows)
    total_tx = sum(r.transaction_count or 0 for r in rows)
    total_target = sum(float(r.daily_target_amount or 0) for r in rows)
    total_sales = sum(float(r.reported_sales_amount or 0) for r in rows)
    weather_days: dict[str, int] = {}
    for r in rows:
        if r.weather_condition:
            weather_days[r.weather_condition] = weather_days.get(r.weather_condition, 0) + 1

    return envelope(
        StoreDailyReportSummaryRead(
            report_count=len(rows),
            total_foot_traffic=total_traffic,
            total_transaction_count=total_tx,
            overall_conversion_rate=round(total_tx / total_traffic, 4) if total_traffic > 0 else None,
            total_daily_target_amount=round(total_target, 2),
            total_reported_sales_amount=round(total_sales, 2),
            overall_target_achievement=round(total_sales / total_target, 4) if total_target > 0 else None,
            weather_days=weather_days,
        ).model_dump()
    )
