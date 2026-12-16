from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.common.documents import hide_payroll_payments, visible_payroll_filter
from app.api.deps import Actor
from app.api.visibility import scoped
from app.models import (
    AuditLog, BillingAccount, BusinessObject, ExpenseClaim, Invoice, Payment,
    PurchaseRequest, ResourceBooking, SalesOrder, SalesQuotation, TenantSkill,
    TimesheetHeader, Todo, User,
)

# Mirror the console's object browser. Orders and returns share a table.
CONSOLE_RECORDS = (
    TimesheetHeader, ExpenseClaim, PurchaseRequest, SalesQuotation, SalesOrder,
    Invoice, Payment, BillingAccount, ResourceBooking, BusinessObject,
)


def visible_record_count(db: Session, actor: Actor) -> int:
    """One query, applying the same row visibility and payroll gates as the lists."""
    parts = []
    for model in CONSOLE_RECORDS:
        stmt = select(func.count()).select_from(model).where(model.tenant_id == actor.tenant_id)
        if hasattr(model, "deleted_at"):
            stmt = stmt.where(model.deleted_at.is_(None))
        if model is Invoice:
            gate = visible_payroll_filter(actor)
            if gate is not None:
                stmt = stmt.where(gate)
        if model is Payment:
            stmt = hide_payroll_payments(stmt, actor)
        parts.append(scoped(db, stmt, model).scalar_subquery())
    return db.scalar(select(sum(parts))) or 0


def sample_loaded(db: Session, actor: Actor) -> bool:
    """The routing trial is independent of changes to the sample invoice."""
    return db.scalar(select(AuditLog.id).where(
        AuditLog.tenant_id == actor.tenant_id, AuditLog.action == "sample.northwind_loaded",
        AuditLog.actor == "seed_sample",
    ).limit(1)) is not None


def sample_invoice_id(db: Session, actor: Actor) -> str | None:
    return db.scalar(scoped(db, select(Invoice.id).where(
        Invoice.tenant_id == actor.tenant_id, Invoice.deleted_at.is_(None),
        Invoice.direction == "sales", Invoice.title == "Cascade Q4 Calibration Supply",
        Invoice.counterparty_name_snapshot == "Cascade Marine Lab",
    ).order_by(Invoice.created_at).limit(1)))


def uses_initial_password(db: Session, user: User) -> bool:
    if user.email_verified_at is not None:
        return False
    latest = db.scalar(
        select(AuditLog.action).where(
            AuditLog.tenant_id == user.tenant_id, AuditLog.entity_type == "user",
            AuditLog.entity_id == user.id,
            AuditLog.action.in_(("user.initial_password_generated", "user.password_changed")),
        ).order_by(AuditLog.id.desc()).limit(1)
    )
    return latest == "user.initial_password_generated"


def dashboard_counts(
    db: Session,
    actor: Actor,
    *,
    now: datetime | None = None,
) -> dict[str, int]:
    """Build the shared tenant-console summary projection.

    Both the legacy Jinja dashboard and the React console API use this service
    while routes are migrated, so the two surfaces cannot silently drift.
    """

    tenant_id = actor.tenant_id

    def count(model, *conditions) -> int:
        return db.scalar(
            select(func.count()).select_from(model).where(
                model.tenant_id == tenant_id,
                *conditions,
            )
        ) or 0

    current_time = now or datetime.now(timezone.utc)
    return {
        "users": count(User, User.status == "active"),
        "todos_open": count(Todo, Todo.status == "open"),
        "todos_overdue": count(
            Todo,
            Todo.status == "open",
            Todo.due_at.is_not(None),
            Todo.due_at < current_time,
        ),
        "objects": visible_record_count(db, actor),
        "skills": count(TenantSkill, TenantSkill.status == "active"),
    }
