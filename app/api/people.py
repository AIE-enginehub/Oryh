"""Who works here: the employee record, their leave, their pay terms, and the
one endpoint that turns an id into a name.

Split out of `routes.py`: employees, employee leave, pay histories, and
`/directory/display-names/resolve`.

Pay histories are the employee's TERMS — salary, the period they hold for, who
approved them — not a payslip. The payslip is an invoice with
`direction="payroll"` and lives with the other documents in `billing.py`; what
this module owns is the agreement a payslip is computed from, which is why
`ensure_pay_history_unused` refuses to edit a term a payslip already used.

The display-name resolver sits here because the identities it maps are these
records plus users and API keys — it returns maps, never rows, so that an
object page can label one page of activity without pulling a tenant-wide
directory.

Imports run one way: this module reads `app.api.common` and no other endpoint
module, and nothing in `app/api` reads this one. Only `app/main.py` mounts its
router.
"""

from __future__ import annotations

from app.locales.zh_CN import messages as zh_messages

from datetime import date, timedelta
from types import SimpleNamespace
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.orm import Session

from app.api.common import (
    commit_or_code_conflict,
    named_read,
    reads_with_employee_names,
    ListFilters,
    list_filters,
    ORDER_BY_DOC,
    PAGE_SIZE_DOC,
    apply_status_change,
    commit_or_conflict,
    ensure_content_edit_allowed,
    envelope,
    exclude_rows_with_open_todo,
    get_active_document_or_404,
    get_scoped_or_404,
    get_tenant_id,
    list_rows,
    may_read_payroll,
    own_employee_id,
    page_only_pagination,
    requested_pagination,
    require_machine_state,
)
from app.api.family_routes import Verb, register_document_verbs
from app.api.objects import TODO_KEYWORD_COLUMNS, TODO_ORDER
from app.api.registry import KEYWORD, ORDER_BY, PAGE, SIZE, Filter, GetResource, ListResource, register
from app.api.deps import Actor, attributed, enforce_member_employee, get_actor, require_permission
from app.core.permissions import (
    HOSTED_FLOW_AGENT_DISPLAY_NAME,
    PRINCIPAL_HOSTED_FLOW_AGENT,
)
from app.db.session import get_db
from app.models import (
    ApiKey,
    Employee,
    EmployeeLeave,
    InvoiceItem,
    PayHistory,
    Todo,
    User,
)
from app.schemas import (
    APIModel,
    delete_request_model,
    EmployeeBase,
    EmployeeLeaveRead,
    EmployeeStatus,
    Envelope,
    LeaveStatus,
    ListEnvelope,
    PayComponentType,
    PayPeriodType,
    PrincipalKind,
    RequestModel,
    TodoListEnvelope,
    TodoRead,
)
from datetime import datetime
from pydantic import AliasChoices, BaseModel, Field, field_validator
from typing import Any
from app.services.audit import record_audit
from app.services.type_options import require_type_option
from app.services.state_machines import validate_status_filter


# Request and response models of this router (docs/development/router-local-models.md).
class DisplayNameResolveRequest(RequestModel):
    employee_ids: list[str] = Field(default_factory=list)
    actor_labels: list[str] = Field(default_factory=list)

    @field_validator("employee_ids", "actor_labels", mode="before")
    @classmethod
    def deduplicate_bounded_values(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            return value
        # Reject an oversized raw collection before doing any de-duplication.
        # Besides making the API contract unambiguous, this keeps validation
        # linear even for an adversarial request full of unique values.
        if len(value) > 200:
            raise ValueError("at most 200 values are allowed")
        unique = []
        seen: set[str] = set()
        for item in value:
            # Let Pydantic produce the normal item-level validation error for
            # non-string JSON values instead of trying to hash them here.
            if not isinstance(item, str):
                return value
            if item not in seen:
                seen.add(item)
                unique.append(item)
        return unique


class DisplayNameResolutionRead(BaseModel):
    employees: dict[str, str]
    actors: dict[str, str]
    # Structural identity beside the display string, keyed by the same actor
    # label. Only principals that are more than a tenant-issued key appear here,
    # so a console can badge ORYH's hosted agent from the kind rather than from
    # text a tenant could have typed into a key label.
    actor_kinds: dict[str, PrincipalKind] = Field(default_factory=dict)


DisplayNameResolutionEnvelope = Envelope[DisplayNameResolutionRead]


class CreateEmployeeRequest(EmployeeBase):
    name: str = Field(max_length=200)


class UpdateEmployeeRequest(EmployeeBase):
    pass


class EmployeeRead(APIModel):
    id: str
    employee_code: str | None = None
    name: str
    email: str | None = None
    timezone: str | None = None
    hire_date: date | None = None
    status: EmployeeStatus
    cost_center_id: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None


EmployeeListEnvelope = ListEnvelope[EmployeeRead]


EmployeeEnvelope = Envelope[EmployeeRead]


class CreateEmployeeLeaveRequest(RequestModel):
    """One absence. Note what is NOT here: any statement about entitlement.

    The server is not told, and does not ask, how many days this person has —
    that follows from the tenant's leave policy applied to their length of service and their
    other leave, and it is recomputed every time somebody wants to know. A
    request that exceeds the allowance is still a legal record of a request;
    whether it is granted is the approver's call, informed by the same
    computation.
    """

    employee_id: str
    # a `leave_type` type-option value, validated against the tenant's list
    leave_type: str = Field(max_length=50)
    from_date: date
    thru_date: date
    # Days, halves allowed. The agent computes it from the tenant's rules about
    # weekends and holidays BEFORE filing; the server records the figure that
    # was agreed rather than subtracting two dates itself.
    duration_days: float = Field(gt=0)
    reason: str | None = Field(default=None, max_length=2000)
    status: LeaveStatus | None = None
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class UpdateEmployeeLeaveRequest(RequestModel):
    leave_type: str | None = Field(default=None, max_length=50)
    from_date: date | None = None
    thru_date: date | None = None
    duration_days: float | None = Field(default=None, gt=0)
    reason: str | None = Field(default=None, max_length=2000)
    status: LeaveStatus | None = None
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] | None = None


DeleteEmployeeLeaveRequest = delete_request_model("DeleteEmployeeLeaveRequest")


EmployeeLeaveListEnvelope = ListEnvelope[EmployeeLeaveRead]


EmployeeLeaveEnvelope = Envelope[EmployeeLeaveRead]


class CreatePayHistoryRequest(RequestModel):
    """Setting or changing one term of someone's pay.

    There is no "change the amount" call. Posting a new record from a date
    closes whatever was in force for that COMPONENT the day before and opens
    this one, in a single transaction — as two calls they would eventually
    drift, and a compensation history with a hole in it cannot explain a
    payslip.

    State the term in whichever shape fits: an `amount` (12000 a month), a
    `rate` with the `basis` it applies to (3% of collections), or a `formula` in
    words. At least one is required, and a rate without a basis is refused —
    a proportion with nothing to apply it to is not a rule."""

    employee_id: str
    effective_from: date
    component: PayComponentType = "base_salary"
    amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    rate: float | None = Field(default=None, ge=0, le=1000)
    basis: str | None = Field(default=None, max_length=200)
    formula: str | None = Field(default=None, max_length=4000)
    period_type: PayPeriodType = "month"
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    # only for closing a record with no successor (someone leaving)
    effective_thru: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    # the person's own facts that are not the term itself — social-insurance contribution base lives
    # here, where it inherits this table's effective dating for free
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class UpdatePayHistoryRequest(RequestModel):
    """Correcting a mistake, not recording a change — a change is a new record.
    Refused once a payslip has cited this one."""

    amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    rate: float | None = Field(default=None, ge=0, le=1000)
    basis: str | None = Field(default=None, max_length=200)
    formula: str | None = Field(default=None, max_length=4000)
    period_type: PayPeriodType | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    effective_from: date | None = None
    effective_thru: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] | None = None


class PayHistoryRead(APIModel):
    id: str
    employee_id: str
    component: str
    effective_from: date
    effective_thru: date | None = None
    amount: float | None = None
    rate: float | None = None
    basis: str | None = None
    formula: str | None = None
    period_type: str
    currency: str
    notes: str | None = None
    created_by: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


PayHistoryListEnvelope = ListEnvelope[PayHistoryRead]


PayHistoryEnvelope = Envelope[PayHistoryRead]


class PayHistoryChangeRead(BaseModel):
    """What a raise actually did: the record it opened, and the one it closed."""

    current: PayHistoryRead
    superseded: PayHistoryRead | None = None


PayHistoryChangeEnvelope = Envelope[PayHistoryChangeRead]


router = APIRouter()


# --- the display-name resolver: ids in, labels out, nothing else -----------


def valid_uuid_ids(values: list[str]) -> set[str]:
    valid: set[str] = set()
    for value in values:
        try:
            valid.add(str(UUID(value)))
        except (ValueError, TypeError, AttributeError):
            continue
    return valid


@router.post(
    "/directory/display-names/resolve",
    response_model=DisplayNameResolutionEnvelope,
    response_model_exclude_unset=True,
)
def resolve_display_names(
    payload: DisplayNameResolveRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Resolve only the requested tenant-scoped display labels.

    The endpoint deliberately returns maps rather than user/key records so an
    object page can label one bounded page of activity without downloading a
    tenant-wide identity directory or exposing unrelated profile fields.
    """
    employee_ids = valid_uuid_ids(payload.employee_ids)
    requested_user_ids = valid_uuid_ids(
        [label.removeprefix("user:") for label in payload.actor_labels if label.startswith("user:")]
    )
    requested_key_ids = valid_uuid_ids(
        [label.removeprefix("key:") for label in payload.actor_labels if label.startswith("key:")]
    )

    employees = (
        db.scalars(
            select(Employee).where(
                Employee.tenant_id == actor.tenant_id,
                Employee.id.in_(employee_ids),
            )
        ).all()
        if employee_ids
        else []
    )
    users = (
        db.scalars(
            select(User).where(
                User.tenant_id == actor.tenant_id,
                User.id.in_(requested_user_ids),
            )
        ).all()
        if requested_user_ids
        else []
    )
    api_keys = (
        db.scalars(
            select(ApiKey).where(
                ApiKey.tenant_id == actor.tenant_id,
                ApiKey.id.in_(requested_key_ids),
            )
        ).all()
        if requested_key_ids
        else []
    )
    hosted = {
        api_key.id
        for api_key in api_keys
        if api_key.principal_kind == PRINCIPAL_HOSTED_FLOW_AGENT
    }
    result = DisplayNameResolutionRead(
        employees={employee.id: employee.name for employee in employees},
        actors={
            **{
                f"user:{user.id}": user.name or user.email
                for user in users
            },
            **{
                # A hosted principal reads as its canonical name, taken from the
                # constant rather than from `label` — the tenant can neither
                # rename it nor mint a key that renders the same way.
                f"key:{api_key.id}": (
                    HOSTED_FLOW_AGENT_DISPLAY_NAME
                    if api_key.id in hosted
                    else f"key:{api_key.label or api_key.id[:8]}"
                )
                for api_key in api_keys
            },
        },
        actor_kinds={f"key:{key_id}": PRINCIPAL_HOSTED_FLOW_AGENT for key_id in hosted},
    )
    return envelope(result.model_dump())


# --- employees: the record, and the todos addressed to one ------------------


@router.post(
    "/employees",
    response_model=EmployeeEnvelope,
    response_model_exclude_unset=True,
    status_code=status.HTTP_201_CREATED,
)
def create_employee(
    payload: CreateEmployeeRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_permission(actor, "employees.manage")
    employee = Employee(
        tenant_id=actor.tenant_id,
        employee_code=payload.employee_code,
        name=payload.name,
        email=payload.email,
        timezone=payload.timezone,
        hire_date=payload.hire_date,
        status=payload.status,
        cost_center_id=payload.cost_center_id,
        metadata_jsonb=payload.metadata,
    )
    db.add(employee)
    commit_or_code_conflict(db, employee)
    db.refresh(employee)
    return envelope(EmployeeRead.model_validate(employee).model_dump(by_alias=True))


@router.patch("/employees/{employee_id}", response_model=EmployeeEnvelope, response_model_exclude_unset=True)
def update_employee(
    employee_id: str,
    payload: UpdateEmployeeRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_permission(actor, "employees.manage")
    employee = get_scoped_or_404(db, Employee, actor.tenant_id, employee_id)
    updates = payload.model_dump(exclude_unset=True)
    if "metadata" in updates:
        employee.metadata_jsonb = updates.pop("metadata")
    for field, value in updates.items():
        setattr(employee, field, value)
    commit_or_code_conflict(db, employee)
    db.refresh(employee)
    return envelope(EmployeeRead.model_validate(employee).model_dump(by_alias=True))


@router.get(
    "/employees/{employee_id}/todos",
    response_model=TodoListEnvelope,
    response_model_exclude_unset=True,
)
def list_employee_todos(
    employee_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    entity_type: str | None = None,
    entity_id: str | None = None,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
):
    get_scoped_or_404(db, Employee, tenant_id, employee_id)
    stmt = select(Todo).where(
        Todo.tenant_id == tenant_id,
        Todo.employee_id == employee_id,
    )
    result = list_rows(
        db, stmt,
        filters={
            Todo.status: status_filter,
            Todo.entity_type: entity_type,
            Todo.entity_id: entity_id,
        },
        keyword=keyword,
        keyword_columns=TODO_KEYWORD_COLUMNS,
        order_by=TODO_ORDER,
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=TodoRead,
        render=lambda rows: reads_with_employee_names(db, tenant_id, TodoRead, rows),
    )
    for row in result["data"]:
        row.pop("target", None)
    return result


# --- employee leave: a document, with the submit/restore arc that implies ---


@router.get(
    "/employee-leaves",
    response_model=EmployeeLeaveListEnvelope,
    response_model_exclude_unset=True,
)
def list_employee_leaves(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    employee_id: str | None = None,
    leave_type: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    overlapping_from: date | None = None,
    overlapping_thru: date | None = None,
    include_deleted: bool = False,
    without_open_todo: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(EmployeeLeave, ranges=('created_at', 'from_date', 'submitted_at', 'thru_date'), equals=('reason',)))] = None,
):
    """The rows an agent computes a balance FROM.

    `overlapping_from`/`overlapping_thru` is the filter that makes the
    computation one call: leave that overlaps the period at all, which is what
    "how much annual leave has this person used this year" needs — a request
    straddling New Year belongs to both years in part, and the caller decides
    how to split it by the tenant's rule. Filtering on `from_date` alone would
    silently drop it from one side.
    """
    validate_status_filter(db, tenant_id, "employee_leave", status_filter)
    stmt = select(EmployeeLeave).where(EmployeeLeave.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(EmployeeLeave.deleted_at.is_(None))
    if without_open_todo:
        stmt = exclude_rows_with_open_todo(stmt, EmployeeLeave, tenant_id, "employee_leave")
    if overlapping_from is not None:
        stmt = stmt.where(EmployeeLeave.thru_date >= overlapping_from)
    if overlapping_thru is not None:
        stmt = stmt.where(EmployeeLeave.from_date <= overlapping_thru)
    return list_rows(
        db, stmt,
        filters={
            EmployeeLeave.employee_id: employee_id,
            EmployeeLeave.leave_type: leave_type,
            EmployeeLeave.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(
            cast(EmployeeLeave.id, String),
            cast(EmployeeLeave.employee_id, String),
            EmployeeLeave.leave_type,
            EmployeeLeave.reason,
            EmployeeLeave.status,
            EmployeeLeave.source_report_text,
        ),
        order_by=(
            EmployeeLeave.from_date.desc(),
            EmployeeLeave.created_at.desc(),
            EmployeeLeave.id.desc(),
        ),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=EmployeeLeaveRead,
        render=lambda rows: reads_with_employee_names(db, tenant_id, EmployeeLeaveRead, rows),
        extra=extra,
    )


@router.post("/employee-leaves", status_code=status.HTTP_201_CREATED)
def create_employee_leave(
    payload: CreateEmployeeLeaveRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """File one absence.

    Deliberately absent: any check that the person has the days. Entitlement is
    computed from the tenant's policy, not stored, so the server has nothing to
    check against and inventing one would be the server deciding a rule that
    belongs in a document somebody can revise. Over-requesting is a legal
    record; the approver — informed by the agent's computation — decides.
    """
    tenant_id = actor.tenant_id
    require_permission(actor, "leave.submit_own")
    get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    enforce_member_employee(actor, payload.employee_id)
    require_type_option(db, tenant_id, "leave_type", payload.leave_type)
    initial_status = require_machine_state(db, actor, EmployeeLeave, payload.status)
    if payload.thru_date < payload.from_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="thru_date cannot precede from_date",
        )
    leave = EmployeeLeave(
        tenant_id=tenant_id,
        employee_id=payload.employee_id,
        leave_type=payload.leave_type,
        from_date=payload.from_date,
        thru_date=payload.thru_date,
        duration_days=payload.duration_days,
        reason=payload.reason,
        status=initial_status,
        source_report_text=payload.source_report_text,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(leave)
    db.commit()
    db.refresh(leave)
    return envelope(named_read(db, leave.tenant_id, EmployeeLeaveRead, leave))


@router.get(
    "/employee-leaves/{leave_id}",
    response_model=EmployeeLeaveEnvelope,
    response_model_exclude_unset=True,
)
def get_employee_leave(
    leave_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    leave = get_scoped_or_404(db, EmployeeLeave, tenant_id, leave_id)
    return envelope(named_read(db, leave.tenant_id, EmployeeLeaveRead, leave))


@router.patch(
    "/employee-leaves/{leave_id}",
    response_model=EmployeeLeaveEnvelope,
    response_model_exclude_unset=True,
)
def update_employee_leave(
    leave_id: str,
    payload: UpdateEmployeeLeaveRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    leave = get_active_document_or_404(db, EmployeeLeave, tenant_id, leave_id)
    enforce_member_employee(actor, leave.employee_id)
    updates = payload.model_dump(exclude_unset=True)
    ensure_content_edit_allowed(actor, "leave", updates)
    if updates.get("leave_type"):
        require_type_option(db, tenant_id, "leave_type", updates["leave_type"])
    from_date = updates.get("from_date", leave.from_date)
    thru_date = updates.get("thru_date", leave.thru_date)
    if thru_date < from_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="thru_date cannot precede from_date",
        )
    if "status" in updates and updates["status"] != leave.status:
        apply_status_change(db, actor, leave, updates["status"])
    if "custom_fields" in updates:
        leave.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(leave, field, value)
    db.commit()
    db.refresh(leave)
    return envelope(named_read(db, leave.tenant_id, EmployeeLeaveRead, leave))


register_document_verbs(
    router, EmployeeLeave, path="/employee-leaves", id_param="leave_id",
    delete=Verb(body=DeleteEmployeeLeaveRequest), restore=Verb(), submit=Verb(),
)


# --- pay histories: the salary terms a payslip is computed from -------------
#
# OFBiz's `PayHistory`. The point of the entity is the history: what someone was
# paid last March has to stay answerable, because a payslip issued last March
# has to stay explainable.


def pay_history_or_404(db: Session, tenant_id: str, record_id: str) -> PayHistory:
    return get_scoped_or_404(db, PayHistory, tenant_id, record_id)


def ensure_pay_history_unused(db: Session, record: PayHistory) -> None:
    """A record a payslip has already cited is frozen. Moving it would change
    what an issued document says without touching that document."""
    cited = db.scalar(
        select(func.count())
        .select_from(InvoiceItem)
        .where(
            InvoiceItem.tenant_id == record.tenant_id,
            InvoiceItem.pay_history_id == record.id,
            InvoiceItem.deleted_at.is_(None),
        )
    )
    if cited:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{cited} payslip line(s) were computed from this salary record — "
                "record a new one from a later date instead of editing this"
            ),
        )


def ensure_no_overlapping_pay_period(
    db: Session, tenant_id: str, employee_id: str, component: str, effective_from: date,
    effective_thru: date | None, *, exclude_id: str | None = None,
) -> None:
    """Two salaries in force on the same day is not a fact about anybody — but
    a salary and a commission rate in force on the same day is the ordinary
    case, so the check is per COMPONENT.

    A unique index cannot say this — it is about ranges — so the API says it and
    the integrity audit says it again over the whole table."""
    stmt = select(PayHistory).where(
        PayHistory.tenant_id == tenant_id,
        PayHistory.employee_id == employee_id,
        PayHistory.component == component,
        PayHistory.effective_from <= (effective_thru or date(9999, 12, 31)),
        or_(
            PayHistory.effective_thru.is_(None),
            PayHistory.effective_thru >= effective_from,
        ),
    )
    if exclude_id:
        stmt = stmt.where(PayHistory.id != exclude_id)
    clash = db.scalars(stmt).first()
    if clash is not None:
        stated = (
            f"{float(clash.amount):.2f}"
            if clash.amount is not None
            else (f"{float(clash.rate)} of {clash.basis}" if clash.rate is not None else "a term")
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{clash.component} of {stated} is already in force from "
                f"{clash.effective_from} to {clash.effective_thru or '—'} for this employee"
            ),
        )


def pay_term_in_force_on(on: date):
    """A term is in force on a day if it had started and had not yet ended.
    An open `effective_thru` means "still current", not "ended at null"."""
    return and_(
        PayHistory.effective_from <= on,
        or_(PayHistory.effective_thru.is_(None), PayHistory.effective_thru >= on),
    )


def ensure_pay_term_states_something(payload) -> None:
    """A term has to say what it is. The three shapes cover a scalar (12000 a
    month), a proportion (3% of collections) and everything else in words — but
    a rate with nothing to apply it to is not a rule, it is half of one."""
    if payload.amount is None and payload.rate is None and not payload.formula:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "a pay term states an amount, a rate (with the basis it applies to), "
                "or a formula in words — this one states none of them"
            ),
        )
    if payload.rate is not None and not payload.basis:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                zh_messages.PEOPLE_ENSURE_PAY_TERM_STATES_SOMETHING_DETAIL
            ),
        )


@router.get("/pay-histories", response_model=PayHistoryListEnvelope, response_model_exclude_unset=True)
def list_pay_histories(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    employee_id: str | None = None,
    component: str | None = None,
    in_force_on: date | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(PayHistory, ranges=('created_at', 'effective_from', 'effective_thru'), equals=('currency',)))] = None,
):
    """Salaries are the one thing in this system a credential does not get to
    read merely by belonging to the workspace. Without `payroll.read` an actor
    sees its own record and nothing else."""
    tenant_id = actor.tenant_id
    stmt = select(PayHistory).where(PayHistory.tenant_id == tenant_id)
    if not may_read_payroll(actor):
        own = own_employee_id(actor)
        if own is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="requires capability payroll.read",
            )
        stmt = stmt.where(PayHistory.employee_id == own)
    if in_force_on is not None:
        stmt = stmt.where(pay_term_in_force_on(in_force_on))
    return list_rows(
        db, stmt,
        filters={PayHistory.employee_id: employee_id, PayHistory.component: component},
        order_by=(PayHistory.effective_from.desc(), PayHistory.id.desc()),
        pagination=page_only_pagination(page, size, default=50),
        sort=order_by,
        read_model=PayHistoryRead,
        extra=extra,
    )


@router.post(
    "/pay-histories",
    status_code=status.HTTP_201_CREATED,
    response_model=PayHistoryChangeEnvelope,
    response_model_exclude_unset=True,
)
def create_pay_history(
    payload: CreatePayHistoryRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Set or change a salary. A change closes the record in force the day
    before and opens this one — one call, one transaction, because as two calls
    the pair eventually drifts and leaves a hole in someone's history."""
    tenant_id = actor.tenant_id
    require_permission(actor, "payroll.manage")
    get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    require_type_option(db, tenant_id, "pay_component_type", payload.component)
    require_type_option(db, tenant_id, "pay_period_type", payload.period_type)
    ensure_pay_term_states_something(payload)
    if payload.effective_thru is not None and payload.effective_thru < payload.effective_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="effective_thru cannot precede effective_from",
        )

    superseded = db.scalars(
        select(PayHistory)
        .where(
            PayHistory.tenant_id == tenant_id,
            PayHistory.employee_id == payload.employee_id,
            # only the same component is superseded — a pay rise must not
            # silently close somebody's commission arrangement
            PayHistory.component == payload.component,
            PayHistory.effective_from < payload.effective_from,
            PayHistory.effective_thru.is_(None),
        )
        .order_by(PayHistory.effective_from.desc())
    ).first()
    if superseded is not None:
        superseded.effective_thru = payload.effective_from - timedelta(days=1)
        db.flush()

    ensure_no_overlapping_pay_period(
        db, tenant_id, payload.employee_id, payload.component,
        payload.effective_from, payload.effective_thru,
    )
    record = PayHistory(
        tenant_id=tenant_id,
        employee_id=payload.employee_id,
        component=payload.component,
        effective_from=payload.effective_from,
        effective_thru=payload.effective_thru,
        amount=payload.amount,
        rate=payload.rate,
        basis=payload.basis,
        formula=payload.formula,
        period_type=payload.period_type,
        currency=payload.currency,
        notes=payload.notes,
        created_by=attributed(actor, None),
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(record)
    commit_or_conflict(db, (
                            f"this employee already has a {payload.component} term starting "
                        f"{payload.effective_from}"
                    ))
    db.refresh(record)
    if superseded is not None:
        db.refresh(superseded)
    record_audit(
        db,
        tenant_id=tenant_id,
        action="pay_history.recorded",
        entity_type="pay_history",
        entity_id=record.id,
        actor=actor.label,
        detail={
            "employee_id": record.employee_id,
            "component": record.component,
            "effective_from": record.effective_from.isoformat(),
            "superseded_id": superseded.id if superseded else None,
        },
    )
    db.commit()
    return envelope(
        PayHistoryChangeRead(
            current=PayHistoryRead.model_validate(record),
            superseded=(
                PayHistoryRead.model_validate(superseded) if superseded is not None else None
            ),
        ).model_dump(by_alias=True)
    )


@router.get("/pay-histories/{record_id}", response_model=PayHistoryEnvelope, response_model_exclude_unset=True)
def get_pay_history(
    record_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    record = pay_history_or_404(db, actor.tenant_id, record_id)
    if not may_read_payroll(actor) and own_employee_id(actor) != record.employee_id:
        # 404, not 403: refusing by name would confirm whose record exists
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="PayHistory not found")
    return envelope(PayHistoryRead.model_validate(record).model_dump(by_alias=True))


@router.patch("/pay-histories/{record_id}", response_model=PayHistoryEnvelope, response_model_exclude_unset=True)
def update_pay_history(
    record_id: str,
    payload: UpdatePayHistoryRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Correcting a typo. A real change in pay is a new record — see POST."""
    tenant_id = actor.tenant_id
    require_permission(actor, "payroll.manage")
    record = pay_history_or_404(db, tenant_id, record_id)
    ensure_pay_history_unused(db, record)
    updates = payload.model_dump(exclude_unset=True)
    if "period_type" in updates and updates["period_type"] is not None:
        require_type_option(db, tenant_id, "pay_period_type", updates["period_type"])
    effective_from = updates.get("effective_from", record.effective_from)
    effective_thru = updates.get("effective_thru", record.effective_thru)
    if effective_thru is not None and effective_thru < effective_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="effective_thru cannot precede effective_from",
        )
    if "effective_from" in updates or "effective_thru" in updates:
        ensure_no_overlapping_pay_period(
            db, tenant_id, record.employee_id, record.component,
            effective_from, effective_thru, exclude_id=record.id,
        )
    ensure_pay_term_states_something(
        SimpleNamespace(
            amount=updates.get("amount", record.amount),
            rate=updates.get("rate", record.rate),
            basis=updates.get("basis", record.basis),
            formula=updates.get("formula", record.formula),
        )
    )
    if "custom_fields" in updates:
        record.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(record, field, value)
    db.commit()
    db.refresh(record)
    return envelope(PayHistoryRead.model_validate(record).model_dump(by_alias=True))


@router.get(
    "/employees/{employee_id}/pay-history",
    response_model=PayHistoryListEnvelope,
    response_model_exclude_unset=True,
)
def get_employee_pay_history(
    employee_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    component: str | None = None,
    in_force_on: date | None = None,
):
    """One person's whole compensation trail, newest first.

    `in_force_on` narrows it to what applied on a day, which is the question
    a payslip actually asks — every component in force that month, in one
    call."""
    tenant_id = actor.tenant_id
    if not may_read_payroll(actor) and own_employee_id(actor) != employee_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Employee not found")
    get_scoped_or_404(db, Employee, tenant_id, employee_id)
    stmt = select(PayHistory).where(
        PayHistory.tenant_id == tenant_id, PayHistory.employee_id == employee_id
    )
    if in_force_on is not None:
        stmt = stmt.where(pay_term_in_force_on(in_force_on))
    return list_rows(
        db,
        stmt,
        filters={PayHistory.component: component},
        order_by=(PayHistory.effective_from.desc(), PayHistory.id.desc()),
        pagination=None,
        read_model=PayHistoryRead,
    )


# --- reads declared as data (app/api/registry.py) ---------------------------

register(
    router,
    ListResource(
        path="/employees", name="list_employees", model=Employee, read_model=EmployeeRead, response_model=EmployeeListEnvelope,
        params=(KEYWORD, Filter("status"), PAGE, SIZE, ORDER_BY),
        order_by=(Employee.created_at.desc(), Employee.id.desc()),
        keyword_columns=(Employee.name,),
        ranges=("created_at", "hire_date"),
    ),
    GetResource(path="/employees/{employee_id}", name="get_employee", model=Employee, read_model=EmployeeRead, response_model=EmployeeEnvelope, id_param="employee_id"),
)
