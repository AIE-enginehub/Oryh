"""Customer statements — plan docs/plans/statements-and-aging-2026-11-30.md, phase 2.

Generate (frozen from the book's facts), send (recorded, never sent by the
server), answer (the customer's words), supersede (a regenerated statement
keeps the old one and its answer), delete a draft. Writes need the
receivables desk, `invoice.manage:sales`; reads `invoice.read:sales` and
`payment.read`, since a statement carries both.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.aging import _invoice_scopes, _reads_payments, reads_all_orders
from app.api.common import envelope, get_scoped_or_404
from app.api.common.numbering import allocate_document_number
from app.api.deps import Actor, get_actor, require_permission
from app.db.session import get_db
from app.models import Attachment, Customer, CustomerStatement, CustomerStatementItem
from app.schemas import APIModel, Envelope, ListEnvelope, RequestModel
from app.services import customer_statements as statements
from app.services.audit import record_audit

router = APIRouter()

StatementStatus = Literal["draft", "sent", "confirmed", "disputed", "superseded"]


class CustomerStatementItemRead(APIModel):
    line_no: int
    occurred_on: date
    entity_type: str
    entity_id: str
    reference: str | None = None
    description: str | None = None
    due_date: date | None = None
    charge: float
    credit: float
    balance_after: float


class CustomerStatementRead(APIModel):
    id: str
    statement_no: str
    customer_id: str
    customer_name: str | None = None
    currency: str
    period_start: date
    period_end: date
    includes_orders: bool = False
    opening_balance: float
    charged_total: float
    credited_total: float
    closing_balance: float
    status: StatementStatus
    generated_at: datetime | None = None
    generated_by: str | None = None
    sent_at: datetime | None = None
    sent_by: str | None = None
    sent_via: str | None = None
    answered_at: datetime | None = None
    answered_by: str | None = None
    answer: str | None = None
    evidence_attachment_id: str | None = None
    supersedes_id: str | None = None
    superseded_by_id: str | None = None
    has_drift: bool | None = None
    items: list[CustomerStatementItemRead] | None = None
    basis: str | None = None


class GenerateStatementRequest(RequestModel):
    customer_id: str
    currency: str = Field(min_length=3, max_length=3)
    period_start: date
    period_end: date
    include_orders: bool = Field(default=False, description=(
        "also state sales orders and returns settled directly, without an invoice, as charges and credits "
        "(aging's orders=true) — whether they are claims on the customer is the workspace's call"))


class SendStatementRequest(RequestModel):
    sent_via: str = Field(min_length=1, max_length=500,
                          description='how it went, as you sent it: "email to ap@pacific.example"')
    sent_at: datetime | None = Field(default=None, description="default: now")


class AnswerStatementRequest(RequestModel):
    outcome: Literal["confirmed", "disputed"]
    answered_by: str = Field(min_length=1, max_length=200, description="the customer's person who answered")
    answer: str | None = Field(default=None, max_length=20000, description="their words; required for a dispute")
    answered_at: datetime | None = Field(default=None, description="default: now")
    evidence_attachment_id: str | None = None


class SupersedeStatementRequest(RequestModel):
    period_start: date | None = None
    period_end: date | None = None


def _require_read(actor: Actor) -> None:
    scopes = _invoice_scopes(actor)
    if scopes is not None and "sales" not in scopes:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="customer statements need invoice.read:sales and payment.read")
    if not _reads_payments(actor):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="customer statements need invoice.read:sales and payment.read")


def _require_write(actor: Actor) -> None:
    require_permission(actor, "invoice.manage", "sales")


def _require_orders(actor: Actor, includes_orders: bool) -> None:
    """A statement that counts orders reads every order of the customer."""
    if includes_orders and not reads_all_orders(actor):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="a statement that includes orders needs order.read_all")


def _get(db: Session, tenant_id: str, statement_id: str) -> CustomerStatement:
    return get_scoped_or_404(db, CustomerStatement, tenant_id, statement_id)


def _read(db: Session, statement: CustomerStatement, *, items: bool) -> dict:
    data = CustomerStatementRead.model_validate(statement).model_dump(exclude={"items", "basis", "has_drift"})
    customer = db.get(Customer, statement.customer_id)
    data["customer_name"] = customer.name if customer else None
    data["superseded_by_id"] = db.scalar(select(CustomerStatement.id).where(
        CustomerStatement.tenant_id == statement.tenant_id, CustomerStatement.supersedes_id == statement.id))
    if items:
        data["items"] = [CustomerStatementItemRead.model_validate(item).model_dump() for item in db.scalars(
            select(CustomerStatementItem).where(CustomerStatementItem.statement_id == statement.id)
            .order_by(CustomerStatementItem.line_no)).all()]
        data["basis"] = statements.BASIS
    return data


def _number(db: Session, tenant_id: str) -> str:
    return allocate_document_number(db, tenant_id, model=CustomerStatement,
                                    number_column=CustomerStatement.statement_no, prefix="CS-",
                                    lock_scope="customer_statement", field="statement_no")


@router.get("/customer-statements", response_model=ListEnvelope[CustomerStatementRead],
            response_model_exclude_unset=True)
def list_customer_statements(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    customer_id: str | None = None,
    status_filter: Annotated[StatementStatus | None, Query(alias="status")] = None,
    currency: Annotated[str | None, Query(min_length=3, max_length=3)] = None,
    with_drift: Annotated[bool, Query(description="add has_drift to each: has the book changed since it was frozen")] = False,
):
    """Statements, newest period first, without their lines. `with_drift`
    reads each against the book now and adds `has_drift` — a fact; what to
    do about it is the reader's."""
    _require_read(actor)
    stmt = select(CustomerStatement).where(CustomerStatement.tenant_id == actor.tenant_id)
    if customer_id:
        stmt = stmt.where(CustomerStatement.customer_id == customer_id)
    if status_filter:
        stmt = stmt.where(CustomerStatement.status == status_filter)
    if currency:
        stmt = stmt.where(CustomerStatement.currency == currency.upper())
    rows = db.scalars(stmt.order_by(CustomerStatement.period_end.desc(), CustomerStatement.statement_no.desc())).all()
    data = []
    for row in rows:
        read = _read(db, row, items=False)
        if with_drift:
            # unknown (null) where reading it would need orders this reader cannot see
            read["has_drift"] = (statements.drift(db, row)["has_drift"]
                                 if not row.includes_orders or reads_all_orders(actor) else None)
        data.append(read)
    return envelope(data, total=len(data))


@router.post("/customer-statements", status_code=status.HTTP_201_CREATED,
             response_model=Envelope[CustomerStatementRead], response_model_exclude_unset=True)
def generate_customer_statement(
    payload: GenerateStatementRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Generate a statement for one customer, currency and period, frozen as a
    draft: the balance brought forward (what aging says for the day before
    the period), every invoice, note, receipt and refund in it, and the
    balance carried forward (aging's net on the last day). Refused for a
    period that overlaps a live statement of the same customer and currency,
    and when there is nothing to state. Sends nothing."""
    _require_write(actor)
    _require_orders(actor, payload.include_orders)
    tenant_id = actor.tenant_id
    get_scoped_or_404(db, Customer, tenant_id, payload.customer_id)
    statement = statements.generate(
        db, tenant_id, payload.customer_id, payload.currency.upper(), payload.period_start, payload.period_end,
        generated_by=actor.label, statement_no=_number(db, tenant_id), include_orders=payload.include_orders)
    record_audit(db, tenant_id=tenant_id, action="customer_statement.generated", entity_type="customer_statement",
                 entity_id=statement.id, actor=actor.label,
                 detail={"statement_no": statement.statement_no, "currency": statement.currency,
                         "period_start": str(statement.period_start), "period_end": str(statement.period_end),
                         "includes_orders": statement.includes_orders,
                         "closing_balance": str(statement.closing_balance)})
    db.commit()
    db.refresh(statement)
    return envelope(_read(db, statement, items=True))


@router.get("/customer-statements/{statement_id}", response_model=Envelope[CustomerStatementRead],
            response_model_exclude_unset=True)
def get_customer_statement(
    statement_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """The statement and its frozen lines, each with the balance after it."""
    _require_read(actor)
    return envelope(_read(db, _get(db, actor.tenant_id, statement_id), items=True))


@router.get("/customer-statements/{statement_id}/drift")
def get_customer_statement_drift(
    statement_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """What the book says now for this statement's customer, currency and
    period, against what it froze: `added` (facts in the period not on it,
    with when they were recorded), `removed` (lines whose fact no longer
    counts, with the document's state now), `changed` (same fact, other
    amount or day), and the opening and closing balances then and now.
    `has_drift` is true when anything differs. Facts only — whether it
    matters, and whether to supersede, is the agent's and the person's."""
    _require_read(actor)
    statement = _get(db, actor.tenant_id, statement_id)
    _require_orders(actor, statement.includes_orders)
    return envelope(statements.drift(db, statement))


@router.post("/customer-statements/{statement_id}/send", response_model=Envelope[CustomerStatementRead],
             response_model_exclude_unset=True)
def send_customer_statement(
    statement_id: str,
    payload: SendStatementRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Record that a draft went to the customer: how (`sent_via`), when and
    by whom. The server sends nothing — deliver it first, through a channel
    the person authorised, then record it here."""
    _require_write(actor)
    statement = _get(db, actor.tenant_id, statement_id)
    if statement.status != "draft":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"{statement.statement_no} is {statement.status} — only a draft is sent")
    if not payload.sent_via.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="sent_via says how it went")
    statement.status = "sent"
    statement.sent_at = payload.sent_at or datetime.now(timezone.utc)
    statement.sent_by = actor.label
    statement.sent_via = payload.sent_via.strip()
    record_audit(db, tenant_id=actor.tenant_id, action="customer_statement.sent", entity_type="customer_statement",
                 entity_id=statement.id, actor=actor.label, detail={"sent_via": statement.sent_via})
    db.commit()
    db.refresh(statement)
    return envelope(_read(db, statement, items=False))


@router.post("/customer-statements/{statement_id}/answer", response_model=Envelope[CustomerStatementRead],
             response_model_exclude_unset=True)
def answer_customer_statement(
    statement_id: str,
    payload: AnswerStatementRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Record the customer's answer to a sent statement: confirmed or
    disputed, who said so, and their words (a dispute needs them).
    Confirmation is the customer's act — never record it from silence."""
    _require_write(actor)
    tenant_id = actor.tenant_id
    statement = _get(db, tenant_id, statement_id)
    if statement.status != "sent":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"{statement.statement_no} is {statement.status} — only a sent statement is "
                                   "answered")
    words = (payload.answer or "").strip() or None
    if payload.outcome == "disputed" and words is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="a dispute needs the customer's words in answer: what they say is wrong")
    if not payload.answered_by.strip():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="answered_by names the customer's person who answered")
    if payload.evidence_attachment_id:
        get_scoped_or_404(db, Attachment, tenant_id, payload.evidence_attachment_id)
    statement.status = payload.outcome
    statement.answered_at = payload.answered_at or datetime.now(timezone.utc)
    statement.answered_by = payload.answered_by.strip()
    statement.answer = words
    statement.evidence_attachment_id = payload.evidence_attachment_id
    record_audit(db, tenant_id=tenant_id, action=f"customer_statement.{payload.outcome}",
                 entity_type="customer_statement", entity_id=statement.id, actor=actor.label,
                 detail={"answered_by": statement.answered_by, "answer": words})
    db.commit()
    db.refresh(statement)
    return envelope(_read(db, statement, items=False))


@router.post("/customer-statements/{statement_id}/supersede", status_code=status.HTTP_201_CREATED,
             response_model=Envelope[CustomerStatementRead], response_model_exclude_unset=True)
def supersede_customer_statement(
    statement_id: str,
    payload: SupersedeStatementRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Regenerate from today's facts — after a credit note settles a dispute,
    or a missed invoice is issued — as a new draft naming this one, which is
    kept, marked superseded, with its answer. The period defaults to this
    one's."""
    _require_write(actor)
    tenant_id = actor.tenant_id
    old = _get(db, tenant_id, statement_id)
    _require_orders(actor, old.includes_orders)
    if old.status == "superseded":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"{old.statement_no} is already superseded — supersede its replacement")
    new = statements.generate(
        db, tenant_id, old.customer_id, old.currency, payload.period_start or old.period_start,
        payload.period_end or old.period_end, generated_by=actor.label, statement_no=_number(db, tenant_id),
        supersedes=old, include_orders=old.includes_orders)
    old.status = "superseded"
    record_audit(db, tenant_id=tenant_id, action="customer_statement.superseded", entity_type="customer_statement",
                 entity_id=old.id, actor=actor.label,
                 detail={"by": new.statement_no, "closing_was": str(old.closing_balance),
                         "closing_now": str(new.closing_balance)})
    db.commit()
    db.refresh(new)
    return envelope(_read(db, new, items=True))


@router.delete("/customer-statements/{statement_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_customer_statement(
    statement_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Delete a draft and its lines. A sent statement is a record: supersede
    it instead."""
    _require_write(actor)
    statement = _get(db, actor.tenant_id, statement_id)
    if statement.status != "draft":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"{statement.statement_no} is {statement.status} — only a draft is deleted; "
                                   "supersede it instead")
    record_audit(db, tenant_id=actor.tenant_id, action="customer_statement.deleted", entity_type="customer_statement",
                 entity_id=statement.id, actor=actor.label, detail={"statement_no": statement.statement_no})
    db.delete(statement)
    db.commit()
