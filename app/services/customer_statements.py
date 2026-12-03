"""Customer statements — plan docs/plans/statements-and-aging-2026-11-30.md, phase 2.

A statement is generated from the book's dated facts for one customer, one
currency and one period, and frozen. Its balances are aging's: the opening
balance is what aging says for the day before the period, the closing balance
what it says for the period's last day, and every line between is one fact
that moved the balance — an invoice or note, a receipt or refund, or a
settlement that carried money across currencies or out of what aging reads (a
deposit account, an order settled directly). A settlement between two
documents both on the statement moves nothing and is not a line.

Records only: the server freezes what the book says, records that a
statement was sent and how, and records the customer's answer in their
words. When to send, whether a dispute is right and what corrects it are the
agent's and the person's.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import event, inspect, or_, select
from sqlalchemy.orm import Session

from app.models import (
    BillingAccount,
    CustomerStatement,
    CustomerStatementItem,
    Invoice,
    InvoiceOffset,
    Payment,
    PaymentApplication,
    SalesOrder,
)
from app.services import aging as aging_service
from app.services.state_machines import counted_states

ZERO = Decimal("0")
CENT = Decimal("0.01")
LIVE = ("draft", "sent", "confirmed", "disputed")
# what a header may still change after generation: its recorded steps
STEP_FIELDS = frozenset({
    "status", "sent_at", "sent_by", "sent_via", "answered_at", "answered_by", "answer",
    "evidence_attachment_id", "updated_at",
})

BASIS = (
    "Generated from the book's dated facts for this customer and currency, as aging reads them: "
    "documents counted from issue on and not void or deleted, by their date; receipts and refunds by "
    "their day; a settlement on its payment's day and never before the document it settles. The "
    "opening balance is what aging says for the day before the period, the closing balance what it "
    "says for the period's last day. A settlement between two documents on this statement moves "
    "nothing and is not a line; one that carries money across currencies, into a deposit account or "
    "onto an order settled directly is. Sales orders settled directly without an invoice are not "
    "charges here, as they are not in aging. Frozen when generated."
)


def _refuse(code: int, detail: str):
    raise HTTPException(status_code=code, detail=detail)


@dataclass
class _Fact:
    day: date
    amount: Decimal          # + charge, - credit
    entity_type: str
    entity_id: str
    reference: str | None
    description: str | None
    due_date: date | None = None


def _money(value: Decimal) -> str:
    return f"{value.quantize(CENT):,.2f}"


def facts(db: Session, tenant_id: str, customer_id: str, currency: str, through: date) -> list[_Fact]:
    """Every dated change to what this customer owes in this currency, up to
    `through`, signed: + they owe more, - they owe less."""
    invoice_states = counted_states(db, tenant_id, "invoice")
    payment_states = counted_states(db, tenant_id, "payment")
    invoices = [inv for inv in db.scalars(select(Invoice).where(
        Invoice.tenant_id == tenant_id, Invoice.direction == "sales", Invoice.customer_id == customer_id,
        Invoice.currency == currency, Invoice.deleted_at.is_(None),
        Invoice.status.in_(sorted(invoice_states)))).all()
        if (aging_service.invoice_day(inv) or through) <= through]
    payments = [p for p in db.scalars(select(Payment).where(
        Payment.tenant_id == tenant_id, Payment.customer_id == customer_id, Payment.currency == currency,
        Payment.deleted_at.is_(None), Payment.status.in_(sorted(payment_states)))).all()
        if (aging_service._payment_day(p) or through) <= through]
    on_invoices = {inv.id: inv for inv in invoices}
    on_payments = {p.id: p for p in payments}
    found: list[_Fact] = []

    billed = aging_service.billed_totals(db, tenant_id, invoices)
    for inv in invoices:
        amount = billed[inv.id]
        if amount == ZERO:
            continue
        kind = (inv.invoice_kind or "invoice").replace("_", " ")
        found.append(_Fact(aging_service.invoice_day(inv), amount, "invoice", inv.id, inv.invoice_no,
                           f"{kind}: {inv.title}", inv.due_date if amount > 0 else None))
    for pay in payments:
        inbound = pay.direction == "inbound"
        words = "received" if inbound else "refunded"
        found.append(_Fact(aging_service._payment_day(pay), -_dec(pay.amount) if inbound else _dec(pay.amount),
                           "payment", pay.id, pay.payment_no,
                           " — ".join(part for part in (words, pay.reference_no) if part)))

    if on_invoices or on_payments:
        touches = []
        if on_payments:
            touches += [PaymentApplication.payment_id.in_(list(on_payments)),
                        PaymentApplication.to_payment_id.in_(list(on_payments))]
        if on_invoices:
            touches.append(PaymentApplication.invoice_id.in_(list(on_invoices)))
        rows = db.execute(
            select(PaymentApplication, Payment)
            .join(Payment, PaymentApplication.payment_id == Payment.id)
            .where(PaymentApplication.tenant_id == tenant_id, or_(*touches))
        ).all()
        days = aging_service.application_days(db, tenant_id, rows)
        for app_row, payer in rows:
            day = days[app_row.id]
            if day is None or day > through:
                continue
            applied = _dec(app_row.amount_applied)
            change = ZERO
            if app_row.payment_id in on_payments:
                change += applied if payer.direction == "inbound" else -applied
            target_payment = on_payments.get(app_row.to_payment_id) if app_row.to_payment_id else None
            if target_payment is not None:
                change += applied if target_payment.direction == "inbound" else -applied
            invoice = on_invoices.get(app_row.invoice_id) if app_row.invoice_id else None
            if invoice is not None:
                moved = _dec(app_row.target_amount if app_row.target_amount is not None else app_row.amount_applied)
                change += moved if invoice.invoice_kind == "credit_note" else -moved
            if change == ZERO:
                continue
            found.append(_Fact(day, change, "payment_application", app_row.id,
                               payer.payment_no, _settlement_words(db, app_row, payer)))

        offsets = db.scalars(select(InvoiceOffset).where(
            InvoiceOffset.tenant_id == tenant_id,
            InvoiceOffset.invoice_id.in_(list(on_invoices)) | InvoiceOffset.credit_note_id.in_(list(on_invoices))
        )).all() if on_invoices else []
        for offset in offsets:
            invoice, note = on_invoices.get(offset.invoice_id), on_invoices.get(offset.credit_note_id)
            change = (-_dec(offset.amount) if invoice else ZERO) + (_dec(offset.amount) if note else ZERO)
            if change == ZERO:
                continue
            dated = {row.id: aging_service.invoice_day(row) for row in db.scalars(select(Invoice).where(
                Invoice.tenant_id == tenant_id, Invoice.id.in_([offset.invoice_id, offset.credit_note_id]))).all()}
            day = aging_service.offset_day(offset, dated.get(offset.invoice_id), dated.get(offset.credit_note_id))
            if day is None or day > through:
                continue
            found.append(_Fact(day, change, "invoice_offset", offset.id, None, "credit note set against an invoice"))
    # a day reads documents, then the money, then what moved it on
    order = {"invoice": 0, "payment": 1, "payment_application": 2, "invoice_offset": 3}
    found.sort(key=lambda f: (f.day, order[f.entity_type], f.reference or "", f.entity_id))
    return found


def _dec(value) -> Decimal:
    return Decimal(str(value or 0))


def _settlement_words(db: Session, app_row: PaymentApplication, payer: Payment) -> str:
    applied = f"{payer.currency} {_money(_dec(app_row.amount_applied))}"
    if app_row.invoice_id:
        invoice = db.get(Invoice, app_row.invoice_id)
        target = invoice.invoice_no if invoice else app_row.invoice_id
        if app_row.target_amount is not None and invoice is not None:
            return (f"{applied} settled {target} as {invoice.currency} {_money(_dec(app_row.target_amount))} "
                    f"at {app_row.exchange_rate}")
        return f"{applied} settled {target}"
    if app_row.billing_account_id:
        account = db.get(BillingAccount, app_row.billing_account_id)
        return f"{applied} to deposit account {account.account_code if account else app_row.billing_account_id}"
    if app_row.sales_order_id:
        order = db.get(SalesOrder, app_row.sales_order_id)
        return f"{applied} settled order {order.order_no if order else app_row.sales_order_id} directly"
    if app_row.to_payment_id:
        other = db.get(Payment, app_row.to_payment_id)
        return f"{applied} netted against {other.payment_no if other else app_row.to_payment_id}"
    return applied


def aging_net(db: Session, tenant_id: str, customer_id: str, currency: str, day: date) -> Decimal:
    scope = aging_service.Scope(directions=("sales",), claims=False, credits=True, employee_payments=False)
    read = aging_service.aging(db, tenant_id, "receivable", day, aging_service.DEFAULT_EDGES, scope,
                               party_id=customer_id, currency=currency, detail=False)
    return sum((_dec(block["totals"]["net"]) for block in read["currencies"]), ZERO)


def check_overlap(db: Session, tenant_id: str, customer_id: str, currency: str, start: date, end: date,
                  replacing: str | None = None) -> None:
    clash = db.scalars(select(CustomerStatement).where(
        CustomerStatement.tenant_id == tenant_id, CustomerStatement.customer_id == customer_id,
        CustomerStatement.currency == currency, CustomerStatement.status.in_(LIVE),
        CustomerStatement.period_start <= end, CustomerStatement.period_end >= start,
        *([CustomerStatement.id != replacing] if replacing else []))).first()
    if clash is not None:
        _refuse(status.HTTP_409_CONFLICT,
                f"{clash.statement_no} already states {clash.period_start} to {clash.period_end} in {currency} "
                f"for this customer ({clash.status}) — supersede it instead of stating the same days twice")


def generate(db: Session, tenant_id: str, customer_id: str, currency: str, start: date, end: date,
             *, generated_by: str | None, statement_no: str, supersedes: CustomerStatement | None = None
             ) -> CustomerStatement:
    if end < start:
        _refuse(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_end is before period_start")
    check_overlap(db, tenant_id, customer_id, currency, start, end, supersedes.id if supersedes else None)
    every = facts(db, tenant_id, customer_id, currency, end)
    opening = sum((f.amount for f in every if f.day < start), ZERO).quantize(CENT)
    lines = [f for f in every if f.day >= start]
    if not lines and opening == ZERO:
        _refuse(status.HTTP_422_UNPROCESSABLE_CONTENT,
                f"nothing to state: no {currency} invoice, note, receipt or refund for this customer from "
                f"{start} to {end}, and nothing owed either way before it")
    charged = sum((f.amount for f in lines if f.amount > 0), ZERO).quantize(CENT)
    credited = sum((-f.amount for f in lines if f.amount < 0), ZERO).quantize(CENT)
    closing = (opening + charged - credited).quantize(CENT)
    # the statement and aging read the same facts by the same rules; a
    # disagreement is a defect to report, never a figure to choose
    for label, mine, day in (("opening", opening, start - timedelta(days=1)), ("closing", closing, end)):
        theirs = aging_net(db, tenant_id, customer_id, currency, day).quantize(CENT)
        if mine != theirs:
            _refuse(status.HTTP_500_INTERNAL_SERVER_ERROR,
                    f"the {label} balance {mine} disagrees with aging's {theirs} for {day} — a defect in the "
                    "statement read; nothing was frozen")
    statement = CustomerStatement(
        tenant_id=tenant_id, statement_no=statement_no, customer_id=customer_id, currency=currency,
        period_start=start, period_end=end, opening_balance=opening, charged_total=charged,
        credited_total=credited, closing_balance=closing, status="draft", generated_by=generated_by,
        supersedes_id=supersedes.id if supersedes else None,
    )
    db.add(statement)
    db.flush()
    running = opening
    for line_no, fact in enumerate(lines, start=1):
        running = (running + fact.amount).quantize(CENT)
        db.add(CustomerStatementItem(
            tenant_id=tenant_id, statement_id=statement.id, line_no=line_no, occurred_on=fact.day,
            entity_type=fact.entity_type, entity_id=fact.entity_id, reference=fact.reference,
            description=fact.description, due_date=fact.due_date,
            charge=fact.amount if fact.amount > 0 else ZERO, credit=-fact.amount if fact.amount < 0 else ZERO,
            balance_after=running,
        ))
    return statement


# --- frozen ------------------------------------------------------------------------


@event.listens_for(Session, "before_flush")
def _kept_statements(session: Session, flush_context, instances) -> None:
    """A statement's figures and lines never change; a draft may be deleted
    with its lines, nothing else may."""
    deleted_statements = {o.id for o in session.deleted if isinstance(o, CustomerStatement)}
    for obj in session.deleted:
        if isinstance(obj, CustomerStatement) and obj.status != "draft":
            _refuse(status.HTTP_409_CONFLICT, f"{obj.statement_no} is {obj.status} — only a draft is deleted; "
                    "supersede it instead")
        if isinstance(obj, CustomerStatementItem) and obj.statement_id not in deleted_statements:
            _refuse(status.HTTP_409_CONFLICT, "a statement's lines are frozen — supersede the statement")
    for obj in session.dirty:
        if isinstance(obj, CustomerStatementItem):
            if any(attr.history.has_changes() for attr in inspect(obj).attrs):
                _refuse(status.HTTP_409_CONFLICT, "a statement's lines are frozen — supersede the statement")
        elif isinstance(obj, CustomerStatement):
            changed = [attr.key for attr in inspect(obj).attrs
                       if attr.key not in STEP_FIELDS and attr.key != "items" and attr.history.has_changes()]
            if changed:
                _refuse(status.HTTP_409_CONFLICT,
                        f"a statement's {', '.join(sorted(changed))} never change after it is generated — "
                        "supersede it")
