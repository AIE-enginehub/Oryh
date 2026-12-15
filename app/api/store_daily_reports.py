"""Store daily operating reports: business date vs collection date, foot
traffic, weather, daily/monthly targets, reported sales, and customer profiles.

The server records what a store reported, and nothing it did not say
(review docs/project-review-2026-12-09.md, findings 6 and 7):

- Writing needs `store_report.record`. A report's daily target is the figure a
  salesperson's results are read against, so `order.submit_own` no longer
  reaches it.
- A report names its store by id (or by store code). A name alone is not a
  key: two spellings of one shop would be two shops.
- A second report for the same store and day is a new revision. The earlier
  one stays, with `is_latest` false; restating the same figures changes
  nothing. The audit row carries every field that changed, from and to.
- The summary never adds amounts in different currencies. It gives sums per
  currency, and the counts an agent needs to compute a ratio itself.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.common import envelope, get_scoped_or_404
from app.api.deps import Actor, get_actor, has_permission, require_permission
from app.api.visibility import FAMILY_BY_MODEL, can_read_all
from app.core.money import ZERO, as_number, money, ratio
from app.db.session import get_db
from app.models import Employee, SalesOrder, Store, StoreDailyReport, new_id
from app.schemas import APIModel, Envelope, ListEnvelope, RequestModel
from app.services.audit import record_audit

router = APIRouter()


WRITE_PERMISSION = "store_report.record"


def _require_store_report_read(actor: Actor) -> None:
    """Whoever records the reports reads them; so does whoever reads every
    order, as before."""
    if has_permission(actor, WRITE_PERMISSION):
        return
    if not can_read_all(actor, FAMILY_BY_MODEL[SalesOrder]):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"requires capability order.read_all or {WRITE_PERMISSION}",
        )


class StoreDailyReportInput(RequestModel):
    """One store's figures for one business day, as the source stated them.
    A report for a store and day that already has one is a new revision and
    replaces it whole: a field left out is recorded as not stated (null), and
    the earlier revision keeps what it said."""

    store_id: str | None = Field(default=None, description="The store's id; this or store_code is required.")
    store_code: str | None = Field(default=None, max_length=64, description="The store's code; this or store_id is required.")
    store_name_snapshot: str | None = Field(
        default=None, max_length=200,
        description="The store name as the source wrote it. Kept for the record; never used to find the store.",
    )
    business_date: date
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
    store_id: str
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
    created: int = Field(description="Reports for a store and day that had none.")
    revised: int = Field(description="New revisions: the figures differ from the latest report, which is kept.")
    unchanged: int = Field(description="Rows restating the latest report exactly; nothing was written.")
    total: int


class StoreDailyReportCurrencyTotals(BaseModel):
    """Sums over the latest reports in ONE currency. Amounts in different
    currencies are never added together."""

    currency: str
    report_count: int
    reports_with_sales: int = Field(description="Reports that state reported_sales_amount.")
    total_reported_sales_amount: float
    reports_with_daily_target: int = Field(description="Reports that state a daily_target_amount.")
    total_daily_target_amount: float
    comparable_report_count: int = Field(
        description="Reports that state both a daily target above zero and sales: the days a target achievement can be read over.",
    )
    comparable_sales_amount: float
    comparable_target_amount: float


class StoreDailyReportSummaryRead(BaseModel):
    report_count: int
    total_foot_traffic: int
    total_transaction_count: int
    overall_conversion_rate: float | None = None
    by_currency: list[StoreDailyReportCurrencyTotals] = Field(
        description="One entry per currency, sorted by currency code. Compute an achievement ratio from the comparable_* figures.",
    )
    weather_days: dict[str, int]


StoreDailyReportEnvelope = Envelope[StoreDailyReportRead]
StoreDailyReportListEnvelope = ListEnvelope[StoreDailyReportRead]
StoreDailyReportImportEnvelope = Envelope[StoreDailyReportImportResult]
StoreDailyReportSummaryEnvelope = Envelope[StoreDailyReportSummaryRead]


def _render_report(row: StoreDailyReport, store_names: dict[str, str] | None = None) -> dict:
    conv = ratio(row.transaction_count, row.foot_traffic) if row.transaction_count is not None else None
    ach = ratio(row.reported_sales_amount, row.daily_target_amount) if row.reported_sales_amount is not None else None
    return StoreDailyReportRead(
        id=row.id,
        store_id=row.store_id,
        store_name=(store_names or {}).get(row.store_id),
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
        conversion_rate=as_number(conv),
        weather_condition=row.weather_condition,
        temp_min_c=as_number(row.temp_min_c),
        temp_max_c=as_number(row.temp_max_c),
        weather_notes=row.weather_notes,
        daily_target_amount=as_number(row.daily_target_amount),
        monthly_target_amount=as_number(row.monthly_target_amount),
        mtd_target_amount=as_number(row.mtd_target_amount),
        reported_sales_amount=as_number(row.reported_sales_amount),
        reported_units_sold=as_number(row.reported_units_sold),
        reported_return_amount=as_number(row.reported_return_amount),
        daily_target_achievement=as_number(ach),
        currency=row.currency,
        customer_profile=row.customer_profile_jsonb or {},
        source=row.source,
        remarks=row.remarks,
        metadata=row.metadata_jsonb or {},
        created_at=row.created_at,
        updated_at=row.updated_at,
    ).model_dump(by_alias=True)


def _resolve_report(db: Session, tenant_id: str, payload: StoreDailyReportInput) -> tuple[Store, dict]:
    if payload.store_id is not None:
        store = get_scoped_or_404(db, Store, tenant_id, payload.store_id)
    elif payload.store_code:
        store = db.scalar(
            select(Store).where(Store.tenant_id == tenant_id, Store.store_code == payload.store_code.strip())
        )
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"store_code {payload.store_code!r} not found")
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "store_id or store_code is required: a report is kept per store, and a name is not a key. "
                "Find the store with GET /stores, or create it first; store_name_snapshot keeps the name as written."
            ),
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

    snapshot = payload.store_name_snapshot.strip() if payload.store_name_snapshot else store.name
    return store, {
        "store_id": store.id,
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
        "currency": payload.currency.upper(),
        "customer_profile_jsonb": payload.customer_profile,
        "source": payload.source,
        "remarks": payload.remarks,
        "metadata_jsonb": payload.metadata,
    }


# the API's names for the columns the audit detail reports
_FIELD_NAMES = {"customer_profile_jsonb": "customer_profile", "metadata_jsonb": "metadata"}
_KEY_FIELDS = ("store_id", "business_date")


def _plain(value: Any) -> Any:
    """A value as JSON would carry it, so a stored figure and a stated one
    compare equal when they say the same thing."""
    if isinstance(value, Decimal):
        return as_number(value)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def _changes(existing: StoreDailyReport, values: dict) -> dict[str, dict[str, Any]]:
    changed: dict[str, dict[str, Any]] = {}
    for key, new in values.items():
        if key in _KEY_FIELDS:
            continue
        old = _plain(getattr(existing, key))
        new = _plain(new)
        if key in ("customer_profile_jsonb", "metadata_jsonb"):
            old = old or {}
            new = new or {}
        if old != new:
            changed[_FIELD_NAMES.get(key, key)] = {"from": old, "to": new}
    return changed


def _record_report(
    db: Session, tenant_id: str, values: dict
) -> tuple[StoreDailyReport, str, dict[str, Any]]:
    """Write one report. Returns the latest row, what happened (`created`,
    `revised` or `unchanged`) and the audit detail. The latest row is locked
    so two corrections of one day cannot both build on the same revision."""
    existing = db.scalar(
        select(StoreDailyReport)
        .where(
            StoreDailyReport.tenant_id == tenant_id,
            StoreDailyReport.store_id == values["store_id"],
            StoreDailyReport.business_date == values["business_date"],
            StoreDailyReport.is_latest.is_(True),
        )
        .with_for_update()
    )
    key = {"store_id": values["store_id"], "business_date": values["business_date"].isoformat()}
    if existing is None:
        row = StoreDailyReport(id=new_id(), tenant_id=tenant_id, revision_no=1, is_latest=True, **values)
        db.add(row)
        stated = sorted(
            _FIELD_NAMES.get(k, k) for k, v in values.items()
            if k not in _KEY_FIELDS and v not in (None, {}, "")
        )
        return row, "created", {**key, "revision_no": 1, "stated": stated}
    changed = _changes(existing, values)
    if not changed:
        return existing, "unchanged", {}
    existing.is_latest = False
    db.flush()
    row = StoreDailyReport(
        id=new_id(), tenant_id=tenant_id, revision_no=existing.revision_no + 1, is_latest=True, **values
    )
    db.add(row)
    return row, "revised", {
        **key,
        "revision_no": row.revision_no,
        "previous_report_id": existing.id,
        "previous_revision_no": existing.revision_no,
        "changed": changed,
    }


def _flush_or_conflict(db: Session, store_id: str, business_date: date) -> None:
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"another report for store {store_id} on {business_date.isoformat()} was written at the same time; "
                "read the latest revision and post again"
            ),
        )


def _audit(db: Session, actor: Actor, row: StoreDailyReport, outcome: str, detail: dict) -> None:
    record_audit(
        db, tenant_id=actor.tenant_id, action=f"store_daily_report.{outcome}",
        entity_type="store_daily_report", entity_id=row.id, actor=actor.label, detail=detail,
    )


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
    """Record a store's report for a day. A day that already has one gets a
    new revision when any figure differs, and is left alone when none does;
    either way the earlier report stays readable with `latest_only=false`."""
    tenant_id = actor.tenant_id
    require_permission(actor, WRITE_PERMISSION)
    store, values = _resolve_report(db, tenant_id, payload)
    row, outcome, detail = _record_report(db, tenant_id, values)
    if outcome != "unchanged":
        _flush_or_conflict(db, store.id, payload.business_date)
        _audit(db, actor, row, outcome, detail)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="the report changed while it was written; read it and post again")
        db.refresh(row)
    return envelope(_render_report(row, {store.id: store.name}))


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
    """Record many reports in one transaction, each as `POST
    /store-daily-reports` would: all of them or none."""
    tenant_id = actor.tenant_id
    require_permission(actor, WRITE_PERMISSION)
    counts = {"created": 0, "revised": 0, "unchanged": 0}
    for item in payload.rows:
        store, values = _resolve_report(db, tenant_id, item)
        row, outcome, detail = _record_report(db, tenant_id, values)
        counts[outcome] += 1
        if outcome != "unchanged":
            _flush_or_conflict(db, store.id, item.business_date)
            _audit(db, actor, row, outcome, detail)
    if payload.dry_run:
        db.rollback()
    else:
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="a report changed while the import was written; nothing was recorded, import again")
    return envelope(
        StoreDailyReportImportResult(
            dry_run=payload.dry_run,
            applied=not payload.dry_run,
            total=len(payload.rows),
            **counts,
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
):
    """Totals over the latest report of each store and day. Amounts are
    summed per currency, never across; there is no overall achievement
    ratio, because which days count towards one is the reader's call."""
    _require_store_report_read(actor)
    stmt = select(StoreDailyReport).where(
        StoreDailyReport.tenant_id == actor.tenant_id, StoreDailyReport.is_latest.is_(True)
    )
    if store_id is not None:
        stmt = stmt.where(StoreDailyReport.store_id == store_id)
    if date_from is not None:
        stmt = stmt.where(StoreDailyReport.business_date >= date_from)
    if date_thru is not None:
        stmt = stmt.where(StoreDailyReport.business_date <= date_thru)
    rows = db.scalars(stmt).all()

    total_traffic = sum(r.foot_traffic or 0 for r in rows)
    total_tx = sum(r.transaction_count or 0 for r in rows)
    weather_days: dict[str, int] = {}
    per_currency: dict[str, dict[str, Any]] = {}
    for r in rows:
        if r.weather_condition:
            weather_days[r.weather_condition] = weather_days.get(r.weather_condition, 0) + 1
        t = per_currency.setdefault(r.currency, {
            "currency": r.currency, "report_count": 0,
            "reports_with_sales": 0, "total_reported_sales_amount": ZERO,
            "reports_with_daily_target": 0, "total_daily_target_amount": ZERO,
            "comparable_report_count": 0, "comparable_sales_amount": ZERO, "comparable_target_amount": ZERO,
        })
        t["report_count"] += 1
        sales = money(r.reported_sales_amount) if r.reported_sales_amount is not None else None
        target = money(r.daily_target_amount) if r.daily_target_amount is not None else None
        if sales is not None:
            t["reports_with_sales"] += 1
            t["total_reported_sales_amount"] += sales
        if target is not None:
            t["reports_with_daily_target"] += 1
            t["total_daily_target_amount"] += target
        if sales is not None and target is not None and target > 0:
            t["comparable_report_count"] += 1
            t["comparable_sales_amount"] += sales
            t["comparable_target_amount"] += target
    by_currency = [
        StoreDailyReportCurrencyTotals(**{
            k: (as_number(v) if isinstance(v, Decimal) else v) for k, v in per_currency[c].items()
        })
        for c in sorted(per_currency)
    ]

    return envelope(
        StoreDailyReportSummaryRead(
            report_count=len(rows),
            total_foot_traffic=total_traffic,
            total_transaction_count=total_tx,
            overall_conversion_rate=as_number(ratio(total_tx, total_traffic)),
            by_currency=by_currency,
            weather_days=weather_days,
        ).model_dump()
    )
