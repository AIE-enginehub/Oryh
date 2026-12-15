"""What an employee says the company owes them: money spent, and hours worked.

Split out of `routes.py`: expense claims with their items, and timesheet
headers with their entries.

Two document families, one module, because they are the same act. An employee
submits an assertion about their own work, someone approves it, and it becomes
money owed to them — which is why both funnel through `common.py`'s
`normalize_project_context` for the cost centre, why both are gated by
`enforce_member_employee` on the way in, and why an expense claim turns into an
invoice by the same path a timesheet does.

Imports run one way: this module reads `app.api.common` and no other endpoint
module, and nothing in `app/api` reads this one. Only `app/main.py` mounts its
router.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import String, cast, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.visibility import is_visible
from app.api.common import (
    live_rows,
    rows_revision,
    ensure_uuid_or_404,
    named_read,
    reads_with_employee_names,
    with_employee_name,
    ListFilters,
    list_filters,
    dry_run_readback,
    ORDER_BY_DOC,
    PAGE_SIZE_DOC,
    apply_status_change,
    attachments_for_items,
    document_approvals,
    ensure_content_edit_allowed,
    ensure_document_editable,
    ensure_document_not_deleted,
    ensure_invoice_not_duplicated,
    ensure_nothing_applied,
    envelope,
    exclude_rows_with_open_todo,
    get_active_document_or_404,
    get_scoped_or_404,
    get_tenant_id,
    list_rows,
    normalize_vendor_context,
    record_line_audit,
    register_attachment_source,
    requested_pagination,
    require_machine_state,
    serve_document_attachment,
    finish_save,
    require_revision,
    restate_rows,
    soft_remove,
)
# billing.py reads only `common`, so claims -> billing is acyclic. These two
# are the invoice family's own arithmetic (a declared header total wins over
# the line sum); re-deriving it here would be a second answer to one question.
from app.api.billing import invoice_billed_total, live_invoice_items
from app.api.family_routes import Verb, register_document_verbs
from app.api.deps import Actor, enforce_member_employee, get_actor, require_permission
from app.db.session import get_db
from app.models import (
    Attachment,
    Employee,
    ExpenseClaim,
    ExpenseItem,
    Invoice,
    InvoiceItem,
    Project,
    TimesheetEntry,
    TimesheetHeader,
    Vendor,
)
from app.schemas import (
    APIModel,
    ApprovalRecordRead,
    AttachmentRead,
    delete_request_model,
    Envelope,
    ExpenseCategory,
    ExpenseClaimBase,
    ExpenseClaimRead,
    ExpenseItemBase,
    InvoiceType,
    ListEnvelope,
    partial_model,
    RequestModel,
    restore_request_model,
    SaveExpenseItemRow,
    SaveTimesheetDocumentEntry,
    submit_request_model,
    TimesheetHeaderBase,
    TimesheetHeaderRead,
    WorkType,
)
from pydantic import AliasChoices, BaseModel, Field
from typing import Any
from app.services.type_options import require_type_option
from app.services.state_machines import validate_status_filter


# Request and response models of this router (docs/development/router-local-models.md).
class CreateTimesheetHeaderRequest(TimesheetHeaderBase):
    employee_id: str
    period_start: date
    period_end: date
    # the whole document in one request: rows ride the same transaction, so a
    # half-filled draft can no longer be left behind by a crash mid-entries,
    # and an agent stops spending one turn (~12s) per line
    entries: list[TimesheetEntryBase] = Field(default_factory=list, max_length=100)


UpdateTimesheetHeaderRequest = partial_model("UpdateTimesheetHeaderRequest", TimesheetHeaderBase, exclude=("employee_id", "period_start", "period_end"))


DeleteTimesheetHeaderRequest = delete_request_model("DeleteTimesheetHeaderRequest")


RestoreTimesheetHeaderRequest = restore_request_model("RestoreTimesheetHeaderRequest")


SubmitTimesheetRequest = submit_request_model("SubmitTimesheetRequest")


TimesheetHeaderListEnvelope = ListEnvelope[TimesheetHeaderRead]


class TimesheetEntryBase(RequestModel):
    header_id: str | None = None
    employee_id: str | None = None
    work_date: date | None = None
    project_id: str | None = None
    project_name_snapshot: str | None = Field(default=None, max_length=200)
    client: str | None = Field(default=None, max_length=200)
    # a task of the entry's project; `task` stays the free-text name
    task_id: str | None = None
    task: str | None = Field(default=None, max_length=200)
    hours: float | None = Field(default=None, gt=0, le=24)
    work_type: WorkType = "regular"
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class SaveTimesheetDocumentRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    intent_id: str = Field(min_length=1, max_length=100)
    period_start: date
    period_end: date
    source_report_text: str = Field(default="", max_length=10000)
    entries: list[SaveTimesheetDocumentEntry] = Field(min_length=1, max_length=100)


class CreateTimesheetEntryRequest(TimesheetEntryBase):
    header_id: str
    employee_id: str
    work_date: date
    hours: float = Field(gt=0, le=24)


UpdateTimesheetEntryRequest = partial_model("UpdateTimesheetEntryRequest", TimesheetEntryBase, exclude=("header_id", "employee_id", "work_date"))


class TimesheetEntryRead(APIModel):
    id: str
    header_id: str
    employee_id: str
    work_date: date
    project_id: str | None = None
    project_name_snapshot: str | None = None
    client: str | None = None
    task_id: str | None = None
    task: str | None = None
    hours: float
    work_type: WorkType
    notes: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


class CreateExpenseClaimRequest(ExpenseClaimBase):
    employee_id: str
    items: list[ExpenseItemBase] = Field(default_factory=list, max_length=100)
    title: str = Field(max_length=200)


UpdateExpenseClaimRequest = partial_model("UpdateExpenseClaimRequest", ExpenseClaimBase, exclude=("employee_id",))


DeleteExpenseClaimRequest = delete_request_model("DeleteExpenseClaimRequest")


RestoreExpenseClaimRequest = restore_request_model("RestoreExpenseClaimRequest")


SubmitExpenseClaimRequest = submit_request_model("SubmitExpenseClaimRequest")


ExpenseClaimListEnvelope = ListEnvelope[ExpenseClaimRead]


class CreateExpenseItemRequest(ExpenseItemBase):
    claim_id: str
    employee_id: str
    expense_date: date
    amount: float = Field(gt=0, le=9_999_999.99)


class SaveExpenseClaimRequest(RequestModel):
    """`POST /expense-claims/{id}/save`: header fields stated are set, `items`
    is the claim's whole item list restated."""

    expected_revision: str = Field(min_length=64, max_length=64)
    title: str | None = Field(default=None, max_length=200)
    claim_date: date | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] | None = None
    items: list[SaveExpenseItemRow] = Field(max_length=100)


UpdateExpenseItemRequest = partial_model("UpdateExpenseItemRequest", ExpenseItemBase, exclude=("claim_id", "employee_id"))


class ExpenseItemRead(APIModel):
    id: str
    claim_id: str
    employee_id: str
    expense_date: date
    category: ExpenseCategory
    amount: float
    tax_amount: float | None = None
    vendor_id: str | None = None
    merchant: str | None = None
    invoice_number: str | None = None
    invoice_type: InvoiceType | None = None
    project_id: str | None = None
    project_name_snapshot: str | None = None
    client: str | None = None
    attachment_id: str | None = None
    extracted_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("extracted_fields_jsonb", "extracted_fields"),
        serialization_alias="extracted_fields",
    )
    budget_line_id: str | None = None
    notes: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


class ExpenseItemDetailRead(ExpenseItemRead):
    """Expense line enriched for review screens without changing the write model."""

    vendor_name: str | None = None


class TimesheetDetailRead(BaseModel):
    header: TimesheetHeaderRead
    entries: list[TimesheetEntryRead]
    approval_records: list[ApprovalRecordRead]


class ClaimInvoiceRead(APIModel):
    """One reimbursement invoice raised from this claim. The claim carries no
    stored list — a stored list drifts the moment an invoice is voided — so
    this is read from the invoices themselves each time."""

    id: str
    invoice_no: str
    status: str
    billed_total: float
    applied_amount: float
    outstanding_amount: float


class ExpenseClaimDetailRead(BaseModel):
    claim: ExpenseClaimRead
    items: list[ExpenseItemDetailRead]
    approval_records: list[ApprovalRecordRead]
    attachments: list[AttachmentRead]
    total_amount: float
    total_tax_amount: float
    # every reimbursement invoice raised from this claim, oldest first — a
    # claim is billed in instalments, so there may be several
    invoices: list[ClaimInvoiceRead]
    # what the invoices between them bill, and what is left. The claim's own
    # `applied_amount` stays zero forever now that money reaches it through the
    # invoices, so these are the numbers to route on — never the status.
    invoiced_amount: float
    uninvoiced_amount: float
    # what `POST …/save` takes as expected_revision
    revision: str | None = None


ExpenseClaimDetailEnvelope = Envelope[ExpenseClaimDetailRead]


router = APIRouter()


def validate_header_entry_link(header: TimesheetHeader, employee_id: str, work_date) -> None:
    if header.employee_id != employee_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="employee_id must match the header")
    if not (header.period_start <= work_date <= header.period_end):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="work_date must be inside the header period")


def normalize_project_context(
    db: Session,
    tenant_id: str,
    project_id: str | None,
    project_name_snapshot: str | None,
) -> tuple[str | None, str | None]:
    if not project_id:
        return None, project_name_snapshot
    project = get_scoped_or_404(db, Project, tenant_id, project_id)
    return project.id, project_name_snapshot or project.project_name


_dry_run_readback = dry_run_readback  # the shared helper, see app/api/common.py


# --- timesheets: hours worked, asserted by the person who worked them --------


@router.get(
    "/timesheet-headers",
    response_model=TimesheetHeaderListEnvelope,
    response_model_exclude_unset=True,
)
def list_timesheet_headers(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    employee_id: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    include_deleted: bool = False,
    without_open_todo: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(TimesheetHeader, ranges=('created_at', 'period_end', 'period_start', 'submitted_at'), equals=()))] = None,
):
    validate_status_filter(db, tenant_id, "timesheet_header", status_filter)
    stmt = select(TimesheetHeader).where(TimesheetHeader.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(TimesheetHeader.deleted_at.is_(None))
    if without_open_todo:
        stmt = exclude_rows_with_open_todo(stmt, TimesheetHeader, tenant_id, "timesheet_header")
    return list_rows(
        db, stmt,
        filters={
            TimesheetHeader.employee_id: employee_id,
            TimesheetHeader.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(
            cast(TimesheetHeader.id, String),
            cast(TimesheetHeader.employee_id, String),
            cast(TimesheetHeader.period_start, String),
            cast(TimesheetHeader.period_end, String),
            TimesheetHeader.status,
            TimesheetHeader.source_report_text,
        ),
        order_by=(
            TimesheetHeader.period_start.desc(),
            TimesheetHeader.created_at.desc(),
            TimesheetHeader.id.desc(),
        ),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=TimesheetHeaderRead,
        render=lambda rows: reads_with_employee_names(db, tenant_id, TimesheetHeaderRead, rows),
        extra=extra,
    )


@router.post("/timesheet-headers", status_code=status.HTTP_201_CREATED)
def create_timesheet_header(
    payload: CreateTimesheetHeaderRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    """`validate_only=true` runs every check the real write runs — the
    employee, the period, each entry's date and hours and project — and then
    rolls back instead of committing. The agent's alternative was write, fail,
    fix, write again, with the person waiting through each round; one dry run
    answers "would this land as sent" in a single call and leaves nothing
    behind. The response is what would have been created."""
    tenant_id = actor.tenant_id
    require_permission(actor, "timesheet.submit_own")
    get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    enforce_member_employee(actor, payload.employee_id)
    initial_status = require_machine_state(db, actor, TimesheetHeader, payload.status)
    header = TimesheetHeader(
        tenant_id=tenant_id,
        employee_id=payload.employee_id,
        period_start=payload.period_start,
        period_end=payload.period_end,
        status=initial_status,
        source_report_text=payload.source_report_text,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(header)
    try:
        db.flush()
        # inline rows ride the same transaction: one bad row rolls back the
        # whole document, so a crash or a validation error can no longer
        # leave a half-filled draft behind
        entries = [
            build_timesheet_entry(db, actor, row, header=header) for row in payload.entries
        ]
        if validate_only:
            return _dry_run_readback(db, header, TimesheetHeaderRead, entries, TimesheetEntryRead, "entries")
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(TimesheetHeader).where(
                TimesheetHeader.tenant_id == tenant_id,
                TimesheetHeader.employee_id == payload.employee_id,
                TimesheetHeader.period_start == payload.period_start,
                TimesheetHeader.period_end == payload.period_end,
            )
        )
        if existing is None:
            raise
        period = f"{existing.period_start.isoformat()}..{existing.period_end.isoformat()}"
        if existing.deleted_at is not None:
            # the unique index intentionally covers soft-deleted rows: a deleted
            # header keeps its period slot so /restore can never collide
            detail = (
                f"deleted timesheet header {existing.id} still holds period {period} "
                f"for employee {payload.employee_id}; restore it instead of recreating"
            )
        else:
            detail = (
                f"timesheet header {existing.id} already covers period {period} "
                f"for employee {payload.employee_id}"
            )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)
    db.refresh(header)
    data = named_read(db, header.tenant_id, TimesheetHeaderRead, header)
    if entries:
        # the response IS the read-back: what landed, row by row
        data["entries"] = [
            TimesheetEntryRead.model_validate(entry).model_dump(by_alias=True)
            for entry in entries
        ]
    return envelope(data)


@router.get("/timesheet-headers/{header_id}")
def get_timesheet_header(
    header_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    include_deleted: bool = False,
):
    header = get_scoped_or_404(db, TimesheetHeader, tenant_id, header_id)
    if not include_deleted:
        ensure_document_not_deleted(header)
    return envelope(named_read(db, header.tenant_id, TimesheetHeaderRead, header))


@router.patch("/timesheet-headers/{header_id}")
def update_timesheet_header(
    header_id: str,
    payload: UpdateTimesheetHeaderRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    header = _locked_timesheet(db, tenant_id, header_id)
    # members only touch their own headers; approvers never patch status —
    # flow advancement is the workflow admin's write (service/admin credential)
    enforce_member_employee(actor, header.employee_id)
    updates = payload.model_dump(exclude_unset=True)
    ensure_content_edit_allowed(actor, "timesheet", updates)
    if "status" in updates and updates["status"] != header.status:
        # flow advancement is the workflow admin's write: members submit via
        # POST .../submit — never a raw status patch (no self-approval)
        apply_status_change(db, actor, header, updates["status"])
    if "custom_fields" in updates:
        header.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(header, field, value)
    db.commit()
    db.refresh(header)
    return envelope(named_read(db, header.tenant_id, TimesheetHeaderRead, header))


register_document_verbs(
    router, TimesheetHeader, path="/timesheet-headers", id_param="header_id",
    # the lock serializes the verb against a whole-document save in flight
    delete=Verb(body=DeleteTimesheetHeaderRequest,
                before=lambda db, actor, header_id: _locked_timesheet(db, actor.tenant_id, header_id, allow_deleted=True)),
    restore=Verb(body=RestoreTimesheetHeaderRequest),
    submit=Verb(body=SubmitTimesheetRequest,
                before=lambda db, actor, header_id: _locked_timesheet(db, actor.tenant_id, header_id)),
)


@router.get("/timesheet-headers/{header_id}/detail")
def get_timesheet_detail(
    header_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    include_deleted: bool = False,
):
    header = get_scoped_or_404(db, TimesheetHeader, tenant_id, header_id)
    if not include_deleted:
        ensure_document_not_deleted(header)
    entries = db.scalars(
        select(TimesheetEntry)
        .where(
            TimesheetEntry.tenant_id == tenant_id,
            TimesheetEntry.header_id == header_id,
            TimesheetEntry.deleted_at.is_(None),
        )
        .order_by(TimesheetEntry.work_date.asc(), TimesheetEntry.created_at.asc())
    ).all()
    approvals = document_approvals(db, tenant_id, "timesheet_header", header_id)
    detail = TimesheetDetailRead(
        header=TimesheetHeaderRead.model_validate(header),
        entries=[TimesheetEntryRead.model_validate(entry) for entry in entries],
        approval_records=[ApprovalRecordRead.model_validate(record) for record in approvals],
    )
    data = detail.model_dump(by_alias=True)
    with_employee_name(db, tenant_id, data["header"])
    data["revision"] = timesheet_document_revision(header, entries)
    return envelope(data)


@router.get("/timesheet-entries")
def list_timesheet_entries(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    header_id: str | None = None,
    employee_id: str | None = None,
    project_id: str | None = None,
    work_date_from: date | None = None,
    work_date_to: date | None = None,
):
    stmt = (
        select(TimesheetEntry)
        .join(TimesheetHeader, TimesheetEntry.header_id == TimesheetHeader.id)
        .where(
            TimesheetEntry.tenant_id == tenant_id,
            TimesheetEntry.deleted_at.is_(None),
            TimesheetHeader.deleted_at.is_(None),
        )
    )
    if work_date_from:
        stmt = stmt.where(TimesheetEntry.work_date >= work_date_from)
    if work_date_to:
        stmt = stmt.where(TimesheetEntry.work_date <= work_date_to)
    return list_rows(
        db, stmt,
        filters={
            TimesheetEntry.header_id: header_id,
            TimesheetEntry.employee_id: employee_id,
            TimesheetEntry.project_id: project_id,
        },
        order_by=(TimesheetEntry.work_date.desc(),),
        pagination=None,
        read_model=TimesheetEntryRead,
    )


def build_timesheet_entry(
    db: Session, actor: Actor, payload, *, header: TimesheetHeader | None = None
) -> TimesheetEntry:
    """One validated entry, standalone or inline. The single set of rules for
    both paths — the inline path exists to save turns, not to skip checks.

    `header` passed = the row rides the header's own create: parent identity
    comes from the header, and the editable-state gate does not apply — the
    person is stating the document as a whole, including record-won documents
    created directly in a later state."""
    tenant_id = actor.tenant_id
    require_type_option(db, tenant_id, "work_type", payload.work_type)
    if header is None:
        if not payload.header_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="header_id is required")
        header = _locked_timesheet(db, tenant_id, payload.header_id)
        ensure_document_editable(db, header)
    elif payload.header_id and payload.header_id != header.id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="inline entries belong to the header being created; do not name another header_id",
        )
    enforce_member_employee(actor, header.employee_id)
    employee_id = payload.employee_id or header.employee_id
    get_scoped_or_404(db, Employee, tenant_id, employee_id)
    if payload.work_date is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="work_date is required")
    validate_header_entry_link(header, employee_id, payload.work_date)
    project_id, project_name_snapshot = normalize_project_context(
        db,
        tenant_id,
        payload.project_id,
        payload.project_name_snapshot,
    )
    entry = TimesheetEntry(
        tenant_id=tenant_id,
        header_id=header.id,
        employee_id=employee_id,
        work_date=payload.work_date,
        project_id=project_id,
        project_name_snapshot=project_name_snapshot,
        client=payload.client,
        task_id=payload.task_id,
        task=payload.task,
        hours=payload.hours,
        work_type=payload.work_type,
        notes=payload.notes,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(entry)
    return entry


def _locked_timesheet(db, tenant_id, header_id, *, allow_deleted=False):
    """Serialize aggregate saves against the legacy header/row write endpoints."""
    ensure_uuid_or_404(TimesheetHeader, header_id)
    header = db.scalar(select(TimesheetHeader).where(
        TimesheetHeader.id == header_id, TimesheetHeader.tenant_id == tenant_id,
    ).with_for_update().execution_options(populate_existing=True))
    if header is None:
        raise HTTPException(404, "TimesheetHeader not found")
    if not allow_deleted:
        ensure_document_not_deleted(header)
    return header


def timesheet_document_revision(header, entries):
    """Covers the complete aggregate, including changes through legacy row APIs."""
    snapshot = {
        "header": TimesheetHeaderRead.model_validate(header).model_dump(mode="json"),
        "entries": [TimesheetEntryRead.model_validate(row).model_dump(mode="json")
                    for row in sorted(entries, key=lambda row: row.id)],
    }
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()


@router.post("/timesheet-headers/{header_id}/save")
def save_timesheet_document(
    header_id: str,
    payload: SaveTimesheetDocumentRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    """Save header and all live rows in one transaction; omitted row ids are deleted.

    Existing row identities and unedited metadata survive. A stale aggregate is rejected,
    and dry runs execute the same validation then roll back every change and audit row.
    """
    require_permission(actor, "timesheet.submit_own")
    header = _locked_timesheet(db, actor.tenant_id, header_id)
    enforce_member_employee(actor, header.employee_id)
    ensure_document_editable(db, header)
    entries = list(db.scalars(select(TimesheetEntry).where(
        TimesheetEntry.tenant_id == actor.tenant_id, TimesheetEntry.header_id == header_id,
        TimesheetEntry.deleted_at.is_(None),
    )))
    if timesheet_document_revision(header, entries) != payload.expected_revision:
        raise HTTPException(409, "Timesheet changed; reload before saving")
    if payload.period_end < payload.period_start:
        raise HTTPException(422, "Invalid timesheet period")
    by_id = {row.id: row for row in entries}
    supplied = [row.id for row in payload.entries if row.id]
    if len(supplied) != len(set(supplied)) or any(id not in by_id for id in supplied):
        raise HTTPException(422, "Entry ids must be unique live rows of this timesheet")
    totals = {}
    for row in payload.entries:
        totals[row.work_date] = totals.get(row.work_date, 0) + row.hours
    if any(hours > 24 + 1e-9 for hours in totals.values()):
        raise HTTPException(422, "Daily hours cannot exceed 24")
    try:
        header.period_start, header.period_end = payload.period_start, payload.period_end
        header.source_report_text = payload.source_report_text
        for row in payload.entries:
            # Reuse all reference, ownership and period checks from single-row writes.
            candidate = build_timesheet_entry(
                db, actor, TimesheetEntryBase(**row.model_dump(exclude={"id"})), header=header,
            )
            if row.id:
                existing = by_id[row.id]
                db.expunge(candidate)
                edited_fields = ("work_date", "hours", "work_type", "project_id", "task_id", "task", "notes")
                changed_fields = [field for field in edited_fields
                                  if getattr(existing, field) != getattr(candidate, field)]
                if "project_id" in changed_fields:
                    existing.project_name_snapshot = candidate.project_name_snapshot
                for field in changed_fields:
                    setattr(existing, field, getattr(candidate, field))
                if changed_fields:
                    values = row.model_dump(mode="json")
                    record_line_audit(db, actor, TimesheetHeader, header_id, existing.id, "line_changed",
                                      changed={field: values[field] for field in changed_fields})
            else:
                db.flush()
                record_line_audit(db, actor, TimesheetHeader, header_id, candidate.id, "line_added")
        for id, row in by_id.items():
            if id not in supplied:
                row.deleted_at = datetime.now(timezone.utc)
                record_line_audit(db, actor, TimesheetHeader, header_id, id, "line_removed")
        header.custom_fields_jsonb = {**(header.custom_fields_jsonb or {}), "oryh_client_save_intent_id": payload.intent_id}
        db.flush()
        if validate_only:
            db.rollback()
            return {"data": {"id": header_id}, "meta": {"validate_only": True, "written": False}}
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "A timesheet already exists for this period")
    except Exception:
        db.rollback()
        raise
    return envelope({"id": header_id})


@router.post("/timesheet-entries", status_code=status.HTTP_201_CREATED)
def create_timesheet_entry(
    payload: CreateTimesheetEntryRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_permission(actor, "timesheet.submit_own")
    entry = build_timesheet_entry(db, actor, payload)
    record_line_audit(
        db, actor, TimesheetHeader, entry.header_id, entry.id, "line_added",
    )
    db.commit()
    db.refresh(entry)
    return envelope(TimesheetEntryRead.model_validate(entry).model_dump(by_alias=True))


@router.get("/timesheet-entries/{entry_id}")
def get_timesheet_entry(
    entry_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    entry = get_scoped_or_404(db, TimesheetEntry, tenant_id, entry_id)
    if entry.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="TimesheetEntry not found")
    ensure_document_not_deleted(get_scoped_or_404(db, TimesheetHeader, tenant_id, entry.header_id))
    return envelope(TimesheetEntryRead.model_validate(entry).model_dump(by_alias=True))


@router.patch("/timesheet-entries/{entry_id}")
def update_timesheet_entry(
    entry_id: str,
    payload: UpdateTimesheetEntryRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "timesheet.submit_own")
    entry = get_scoped_or_404(db, TimesheetEntry, tenant_id, entry_id)
    if entry.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="TimesheetEntry not found")
    header = _locked_timesheet(db, tenant_id, entry.header_id)
    ensure_document_editable(db, header)
    enforce_member_employee(actor, header.employee_id)
    updates = payload.model_dump(exclude_unset=True)
    if "work_type" in updates:
        require_type_option(db, tenant_id, "work_type", updates["work_type"])
    if "project_id" in updates or "project_name_snapshot" in updates:
        project_id, project_name_snapshot = normalize_project_context(
            db,
            tenant_id,
            updates.get("project_id", entry.project_id),
            updates.get("project_name_snapshot", entry.project_name_snapshot),
        )
        entry.project_id = project_id
        entry.project_name_snapshot = project_name_snapshot
        updates.pop("project_id", None)
        updates.pop("project_name_snapshot", None)
    if "hours" in updates:
        entry.hours = updates.pop("hours")
    if "custom_fields" in updates:
        entry.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(entry, field, value)
    record_line_audit(
        db, actor, TimesheetHeader, entry.header_id, entry.id, "line_changed",
        changed=payload.model_dump(exclude_unset=True),
    )
    db.commit()
    db.refresh(entry)
    return envelope(TimesheetEntryRead.model_validate(entry).model_dump(by_alias=True))


@router.delete("/timesheet-entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_timesheet_entry(
    entry_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "timesheet.submit_own")
    entry = get_scoped_or_404(db, TimesheetEntry, tenant_id, entry_id)
    if entry.deleted_at is not None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    header = _locked_timesheet(db, tenant_id, entry.header_id)
    ensure_document_editable(db, header)
    enforce_member_employee(actor, header.employee_id)
    entry.deleted_at = datetime.now(timezone.utc)
    record_line_audit(
        db, actor, TimesheetHeader, entry.header_id, entry.id, "line_removed",
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- expense claims: money spent, asserted by the person who spent it --------


@router.get(
    "/expense-claims",
    response_model=ExpenseClaimListEnvelope,
    response_model_exclude_unset=True,
)
def list_expense_claims(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    employee_id: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    include_deleted: bool = False,
    without_open_todo: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(ExpenseClaim, ranges=('claim_date', 'created_at', 'submitted_at'), equals=('currency',)))] = None,
):
    validate_status_filter(db, tenant_id, "expense_claim", status_filter)
    stmt = select(ExpenseClaim).where(ExpenseClaim.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(ExpenseClaim.deleted_at.is_(None))
    if without_open_todo:
        stmt = exclude_rows_with_open_todo(stmt, ExpenseClaim, tenant_id, "expense_claim")
    return list_rows(
        db, stmt,
        filters={
            ExpenseClaim.employee_id: employee_id,
            ExpenseClaim.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(
            cast(ExpenseClaim.id, String),
            cast(ExpenseClaim.employee_id, String),
            ExpenseClaim.title,
            cast(ExpenseClaim.claim_date, String),
            ExpenseClaim.currency,
            ExpenseClaim.status,
            ExpenseClaim.source_report_text,
        ),
        order_by=(ExpenseClaim.created_at.desc(), ExpenseClaim.id.desc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=ExpenseClaimRead,
        render=lambda rows: reads_with_employee_names(db, tenant_id, ExpenseClaimRead, rows),
        extra=extra,
    )


@router.post("/expense-claims", status_code=status.HTTP_201_CREATED)
def create_expense_claim(
    payload: CreateExpenseClaimRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    """`validate_only=true`: every check the write runs — duplicate invoice
    numbers, categories, the project and vendor references — with nothing
    committed. See `create_timesheet_header`."""
    tenant_id = actor.tenant_id
    require_permission(actor, "expense.submit_own")
    get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    enforce_member_employee(actor, payload.employee_id)
    initial_status = require_machine_state(db, actor, ExpenseClaim, payload.status)
    claim = ExpenseClaim(
        tenant_id=tenant_id,
        employee_id=payload.employee_id,
        cost_center_id=payload.cost_center_id,
        title=payload.title,
        claim_date=payload.claim_date,
        currency=payload.currency,
        status=initial_status,
        source_report_text=payload.source_report_text,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(claim)
    db.flush()
    items = [build_expense_item(db, actor, row, claim=claim) for row in payload.items]
    if validate_only:
        return _dry_run_readback(db, claim, ExpenseClaimRead, items, ExpenseItemRead, "items")
    db.commit()
    db.refresh(claim)
    data = named_read(db, claim.tenant_id, ExpenseClaimRead, claim)
    if items:
        data["items"] = [
            ExpenseItemRead.model_validate(item).model_dump(by_alias=True) for item in items
        ]
    return envelope(data)


@router.get("/expense-claims/{claim_id}")
def get_expense_claim(
    claim_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    include_deleted: bool = False,
):
    claim = get_scoped_or_404(db, ExpenseClaim, tenant_id, claim_id)
    if not include_deleted:
        ensure_document_not_deleted(claim)
    return envelope(named_read(db, claim.tenant_id, ExpenseClaimRead, claim))


@router.patch("/expense-claims/{claim_id}")
def update_expense_claim(
    claim_id: str,
    payload: UpdateExpenseClaimRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    claim = get_active_document_or_404(db, ExpenseClaim, tenant_id, claim_id)
    # members only touch their own claims; approvers never patch status —
    # flow advancement is the workflow admin's write (service/admin credential)
    enforce_member_employee(actor, claim.employee_id)
    updates = payload.model_dump(exclude_unset=True)
    ensure_content_edit_allowed(actor, "expense", updates)
    if "status" in updates and updates["status"] != claim.status:
        # flow advancement is the workflow admin's write: members submit via
        # POST .../submit — never a raw status patch (no self-approval)
        apply_status_change(db, actor, claim, updates["status"])
    if "custom_fields" in updates:
        claim.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(claim, field, value)
    db.commit()
    db.refresh(claim)
    return envelope(named_read(db, claim.tenant_id, ExpenseClaimRead, claim))


def _before_delete_expense_claim(db: Session, actor: Actor, claim_id: str) -> None:
    """A claim that has been paid out cannot be hidden: the payment applied to
    it would keep pointing at a document nobody can see."""
    claim = get_scoped_or_404(db, ExpenseClaim, actor.tenant_id, claim_id)
    if claim.deleted_at is not None:
        return
    ensure_nothing_applied(db, claim, label="expense claim")
    # …and since money now reaches a claim through the reimbursement
    # invoice raised from it, the claim's OWN applied_amount stays zero
    # however much has been paid. Without this the check above became
    # decorative the moment settlement moved: a fully paid claim would
    # delete cleanly and leave a payable whose origin was gone.
    raised = db.scalar(
        select(Invoice).where(
            Invoice.tenant_id == actor.tenant_id,
            Invoice.expense_claim_id == claim_id,
            Invoice.deleted_at.is_(None),
        )
    )
    if raised is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"reimbursement invoice {raised.invoice_no} was raised from this claim — "
                "delete or void that invoice first, or the payable outlives the document "
                "it came from"
            ),
        )


register_document_verbs(
    router, ExpenseClaim, path="/expense-claims", id_param="claim_id",
    delete=Verb(body=DeleteExpenseClaimRequest, doc=_before_delete_expense_claim.__doc__, before=_before_delete_expense_claim),
    restore=Verb(body=RestoreExpenseClaimRequest),
    submit=Verb(body=SubmitExpenseClaimRequest),
)


@router.get(
    "/expense-claims/{claim_id}/detail",
    response_model=ExpenseClaimDetailEnvelope,
    response_model_exclude_unset=True,
)
def get_expense_claim_detail(
    claim_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    include_deleted: bool = False,
):
    claim = get_scoped_or_404(db, ExpenseClaim, tenant_id, claim_id)
    if not include_deleted:
        ensure_document_not_deleted(claim)
    items = db.scalars(
        select(ExpenseItem)
        .where(
            ExpenseItem.tenant_id == tenant_id,
            ExpenseItem.claim_id == claim_id,
            ExpenseItem.deleted_at.is_(None),
        )
        .order_by(ExpenseItem.expense_date.asc(), ExpenseItem.created_at.asc())
    ).all()
    approvals = document_approvals(db, tenant_id, "expense_claim", claim_id)
    attachments = attachments_for_items(db, tenant_id, items)
    vendor_ids = {item.vendor_id for item in items if item.vendor_id}
    vendors = (
        db.scalars(
            select(Vendor).where(
                Vendor.tenant_id == tenant_id,
                Vendor.id.in_(vendor_ids),
            )
        ).all()
        if vendor_ids
        else []
    )
    vendor_names = {vendor.id: vendor.name for vendor in vendors}
    detail_items = [
        ExpenseItemDetailRead(
            **ExpenseItemRead.model_validate(item).model_dump(),
            vendor_name=vendor_names.get(item.vendor_id) if item.vendor_id else None,
        )
        for item in items
    ]
    # The reimbursement invoices raised from this claim, and what they cover.
    # Read, never stored: a stored list drifts the moment an invoice is voided,
    # and a stored total drifts the moment a line is added. The claim's own
    # `applied_amount` stays zero forever — money reaches it through the
    # invoices — so these are the numbers to route on, never the status.
    raised = db.scalars(
        select(Invoice)
        .where(
            Invoice.tenant_id == tenant_id,
            Invoice.expense_claim_id == claim_id,
            Invoice.deleted_at.is_(None),
        )
        .order_by(Invoice.created_at.asc())
    ).all()
    billed_ids = set(
        db.scalars(
            select(InvoiceItem.expense_item_id).where(
                InvoiceItem.tenant_id == tenant_id,
                InvoiceItem.expense_item_id.in_([item.id for item in items] or [""]),
                InvoiceItem.deleted_at.is_(None),
            )
        ).all()
    )
    invoiced = float(sum(item.amount for item in items if item.id in billed_ids))
    claim_invoices = []
    for invoice in raised:
        lines = live_invoice_items(db, tenant_id, invoice.id)
        billed_total = invoice_billed_total(invoice, lines)
        applied = float(invoice.applied_amount or 0)
        claim_invoices.append(
            ClaimInvoiceRead(
                id=invoice.id,
                invoice_no=invoice.invoice_no,
                status=invoice.status,
                billed_total=billed_total,
                applied_amount=applied,
                outstanding_amount=round(billed_total - applied, 2),
            )
        )
    detail = ExpenseClaimDetailRead(
        claim=ExpenseClaimRead.model_validate(claim),
        items=detail_items,
        approval_records=[ApprovalRecordRead.model_validate(record) for record in approvals],
        attachments=[AttachmentRead.model_validate(attachment) for attachment in attachments],
        total_amount=float(sum(item.amount for item in items)),
        total_tax_amount=float(sum(item.tax_amount or 0 for item in items)),
        invoices=claim_invoices,
        invoiced_amount=invoiced,
        uninvoiced_amount=round(float(sum(item.amount for item in items)) - invoiced, 2),
        revision=expense_claim_revision(db, claim),
    )
    data = detail.model_dump(by_alias=True)
    with_employee_name(db, tenant_id, data["claim"])
    return envelope(data)


@router.get("/expense-items")
def list_expense_items(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    claim_id: str | None = None,
    employee_id: str | None = None,
    project_id: str | None = None,
    vendor_id: str | None = None,
    invoice_number: str | None = None,
    expense_date_from: date | None = None,
    expense_date_to: date | None = None,
):
    stmt = (
        select(ExpenseItem)
        .join(ExpenseClaim, ExpenseItem.claim_id == ExpenseClaim.id)
        .where(
            ExpenseItem.tenant_id == tenant_id,
            ExpenseItem.deleted_at.is_(None),
            ExpenseClaim.deleted_at.is_(None),
        )
    )
    if expense_date_from:
        stmt = stmt.where(ExpenseItem.expense_date >= expense_date_from)
    if expense_date_to:
        stmt = stmt.where(ExpenseItem.expense_date <= expense_date_to)
    return list_rows(
        db, stmt,
        filters={
            ExpenseItem.claim_id: claim_id,
            ExpenseItem.employee_id: employee_id,
            ExpenseItem.project_id: project_id,
            ExpenseItem.vendor_id: vendor_id,
            ExpenseItem.invoice_number: invoice_number,
        },
        order_by=(ExpenseItem.expense_date.desc(),),
        pagination=None,
        read_model=ExpenseItemRead,
    )


def build_expense_item(
    db: Session, actor: Actor, payload, *, claim: ExpenseClaim | None = None
) -> ExpenseItem:
    """One validated item, standalone or inline — see build_timesheet_entry."""
    tenant_id = actor.tenant_id
    require_type_option(db, tenant_id, "expense_category", payload.category)
    if claim is None:
        if not payload.claim_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="claim_id is required")
        claim = get_active_document_or_404(db, ExpenseClaim, tenant_id, payload.claim_id)
        ensure_document_editable(db, claim)
    elif payload.claim_id and payload.claim_id != claim.id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="inline items belong to the claim being created; do not name another claim_id",
        )
    enforce_member_employee(actor, claim.employee_id)
    employee_id = payload.employee_id or claim.employee_id
    get_scoped_or_404(db, Employee, tenant_id, employee_id)
    if claim.employee_id != employee_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="employee_id must match the claim")
    if payload.expense_date is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="expense_date is required")
    if payload.amount is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="amount is required")
    ensure_invoice_not_duplicated(db, tenant_id, payload.invoice_number)
    if payload.attachment_id:
        get_scoped_or_404(db, Attachment, tenant_id, payload.attachment_id)
    project_id, project_name_snapshot = normalize_project_context(
        db,
        tenant_id,
        payload.project_id,
        payload.project_name_snapshot,
    )
    vendor_id, merchant = normalize_vendor_context(db, tenant_id, payload.vendor_id, payload.merchant)
    item = ExpenseItem(
        tenant_id=tenant_id,
        claim_id=claim.id,
        employee_id=employee_id,
        expense_date=payload.expense_date,
        category=payload.category,
        amount=payload.amount,
        tax_amount=payload.tax_amount,
        vendor_id=vendor_id,
        merchant=merchant,
        invoice_number=payload.invoice_number,
        invoice_type=payload.invoice_type,
        project_id=project_id,
        project_name_snapshot=project_name_snapshot,
        client=payload.client,
        attachment_id=payload.attachment_id,
        extracted_fields_jsonb=payload.extracted_fields,
        budget_line_id=payload.budget_line_id,
        notes=payload.notes,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(item)
    return item


def apply_expense_item_updates(db: Session, tenant_id: str, item: ExpenseItem, updates: dict) -> None:
    """The rules a changed expense line goes through — one set for the
    single-row PATCH and the whole-claim save."""
    updates = dict(updates)
    if "category" in updates:
        require_type_option(db, tenant_id, "expense_category", updates["category"])
    if "invoice_number" in updates and updates["invoice_number"] != item.invoice_number:
        ensure_invoice_not_duplicated(db, tenant_id, updates["invoice_number"], exclude_item_id=item.id)
    if "attachment_id" in updates and updates["attachment_id"]:
        get_scoped_or_404(db, Attachment, tenant_id, updates["attachment_id"])
    if "vendor_id" in updates or "merchant" in updates:
        item.vendor_id, item.merchant = normalize_vendor_context(
            db, tenant_id, updates.get("vendor_id", item.vendor_id), updates.get("merchant", item.merchant))
        updates.pop("vendor_id", None)
        updates.pop("merchant", None)
    if "project_id" in updates or "project_name_snapshot" in updates:
        item.project_id, item.project_name_snapshot = normalize_project_context(
            db, tenant_id, updates.get("project_id", item.project_id),
            updates.get("project_name_snapshot", item.project_name_snapshot))
        updates.pop("project_id", None)
        updates.pop("project_name_snapshot", None)
    if "extracted_fields" in updates:
        item.extracted_fields_jsonb = updates.pop("extracted_fields")
    if "custom_fields" in updates:
        item.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(item, field, value)


EXPENSE_ROWS = {"items": (ExpenseItem, "claim_id", ExpenseItemRead)}


def expense_claim_revision(db: Session, claim: ExpenseClaim) -> str:
    return rows_revision(db, claim, ExpenseClaimRead, EXPENSE_ROWS)


@router.post("/expense-claims/{claim_id}/save")
def save_expense_claim(
    claim_id: str,
    payload: SaveExpenseClaimRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    """The whole claim in one act: the header fields stated, and the items
    restated as a diff — ids kept are changed in the fields the row states,
    rows without an id are added, live items not listed are removed. Guarded
    by the detail's `revision` (409 when stale), the claim's editable states
    and the own-employee rule; `?validate_only=true` runs everything and
    writes nothing."""
    tenant_id = actor.tenant_id
    require_permission(actor, "expense.submit_own")
    ensure_uuid_or_404(ExpenseClaim, claim_id)
    claim = db.scalar(select(ExpenseClaim).where(ExpenseClaim.tenant_id == tenant_id, ExpenseClaim.id == claim_id)
                      .with_for_update().execution_options(populate_existing=True))
    if claim is None or claim.deleted_at is not None or not is_visible(db, claim):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ExpenseClaim not found")
    enforce_member_employee(actor, claim.employee_id)
    ensure_document_editable(db, claim)
    require_revision(expense_claim_revision(db, claim), payload.expected_revision)
    header = payload.model_dump(exclude_unset=True, exclude={"expected_revision", "items"})
    if "custom_fields" in header:
        claim.custom_fields_jsonb = header.pop("custom_fields")
    for field_name, value in header.items():
        setattr(claim, field_name, value)
    restate_rows(
        db, actor, ExpenseClaim, claim.id, payload.items,
        {row.id: row for row in live_rows(db, claim, ExpenseItem, "claim_id")},
        build=lambda row: build_expense_item(db, actor, row, claim=claim),
        update=lambda item, changed: apply_expense_item_updates(db, tenant_id, item, changed),
        remove=soft_remove, new_model=ExpenseItemBase, update_model=UpdateExpenseItemRequest,
    )

    def read_back() -> dict:
        db.refresh(claim)
        items = live_rows(db, claim, ExpenseItem, "claim_id")
        return {
            "claim": named_read(db, claim.tenant_id, ExpenseClaimRead, claim),
            "items": [ExpenseItemRead.model_validate(row).model_dump(by_alias=True)
                      for row in sorted(items, key=lambda r: (r.expense_date, r.created_at))],
            "total_amount": round(sum(float(row.amount or 0) for row in items), 2),
            "revision": expense_claim_revision(db, claim),
        }

    return finish_save(db, validate_only, read_back)


@router.post("/expense-items", status_code=status.HTTP_201_CREATED)
def create_expense_item(
    payload: CreateExpenseItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_permission(actor, "expense.submit_own")
    item = build_expense_item(db, actor, payload)
    record_line_audit(
        db, actor, ExpenseClaim, item.claim_id, item.id, "line_added",
    )
    db.commit()
    db.refresh(item)
    return envelope(ExpenseItemRead.model_validate(item).model_dump(by_alias=True))


@router.get("/expense-items/{item_id}")
def get_expense_item(
    item_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    item = get_scoped_or_404(db, ExpenseItem, tenant_id, item_id)
    if item.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ExpenseItem not found")
    ensure_document_not_deleted(get_scoped_or_404(db, ExpenseClaim, tenant_id, item.claim_id))
    return envelope(ExpenseItemRead.model_validate(item).model_dump(by_alias=True))


@router.patch("/expense-items/{item_id}")
def update_expense_item(
    item_id: str,
    payload: UpdateExpenseItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "expense.submit_own")
    item = get_scoped_or_404(db, ExpenseItem, tenant_id, item_id)
    if item.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="ExpenseItem not found")
    claim = get_active_document_or_404(db, ExpenseClaim, tenant_id, item.claim_id)
    ensure_document_editable(db, claim)
    enforce_member_employee(actor, claim.employee_id)
    apply_expense_item_updates(db, tenant_id, item, payload.model_dump(exclude_unset=True))
    record_line_audit(
        db, actor, ExpenseClaim, item.claim_id, item.id, "line_changed",
        changed=payload.model_dump(exclude_unset=True),
    )
    db.commit()
    db.refresh(item)
    return envelope(ExpenseItemRead.model_validate(item).model_dump(by_alias=True))


@router.delete("/expense-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense_item(
    item_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "expense.submit_own")
    item = get_scoped_or_404(db, ExpenseItem, tenant_id, item_id)
    if item.deleted_at is not None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    claim = get_active_document_or_404(db, ExpenseClaim, tenant_id, item.claim_id)
    ensure_document_editable(db, claim)
    enforce_member_employee(actor, claim.employee_id)
    item.deleted_at = datetime.now(timezone.utc)
    record_line_audit(
        db, actor, ExpenseClaim, item.claim_id, item.id, "line_removed",
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- the original document, reached through the record that carries it ------
#
# Authorisation is the DOCUMENT's, never the attachment id's. See
# `serve_document_attachment` in common.py for why the standalone
# `/attachments/{id}/content` could not answer this question safely.


register_attachment_source(ExpenseClaim, ExpenseItem, "claim_id")


@router.get("/expense-claims/{claim_id}/attachments/{attachment_id}/content")
def get_expense_claim_attachment(
    claim_id: str,
    attachment_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    """A receipt, reached through the claim that carries it."""
    document = get_scoped_or_404(db, ExpenseClaim, tenant_id, claim_id)
    return serve_document_attachment(db, tenant_id, document, attachment_id)
