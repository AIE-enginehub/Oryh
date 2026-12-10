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
    "onto an order settled directly is. Sales orders settled directly without an invoice are charges "
    "(a return a credit) only when includes_orders is true, as aging counts them only with orders=true; "
    "then a settlement between such an order and a receipt on this statement is not a line either, and an "
    "order invoiced later is its own charge until the invoice counts: on the invoice's day an "
    "order_invoiced line takes off what was still open on the order, and the invoice charges. "
    "Frozen when generated."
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


def facts(db: Session, tenant_id: str, customer_id: str, currency: str, through: date,
          orders: bool = False) -> list[_Fact]:
    """Every dated change to what this customer owes in this currency, up to
    `through`, signed: + they owe more, - they owe less. `orders` counts
    sales orders settled directly as claims, as aging's `orders=true`."""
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
    on_orders = {order.id: order for order in (aging_service.counted_orders(
        db, tenant_id, customer_id=customer_id, currency=currency, through=through,
        keep_invoiced=True) if orders else [])}
    # the day an order passed to its invoice, where that is by `through`:
    # from then on the invoice is the claim, and the order's open part leaves
    handed = {oid: day for oid, day in aging_service.order_billed_days(db, tenant_id).items()
              if oid in on_orders and day <= through}
    settled_before: dict[str, Decimal] = {oid: ZERO for oid in handed}
    found: list[_Fact] = []

    order_totals = aging_service.order_totals(db, on_orders.values())
    for order in on_orders.values():
        amount = order_totals[order.id]
        if amount == ZERO:
            continue
        kind = "return" if order.order_kind == "return" else "order"
        found.append(_Fact(aging_service.order_day(order), amount, "sales_order", order.id, order.order_no,
                           f"{kind}: {order.title}"))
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

    if on_invoices or on_payments or on_orders:
        touches = []
        if on_payments:
            touches += [PaymentApplication.payment_id.in_(list(on_payments)),
                        PaymentApplication.to_payment_id.in_(list(on_payments))]
        if on_invoices:
            touches.append(PaymentApplication.invoice_id.in_(list(on_invoices)))
        if on_orders:
            touches.append(PaymentApplication.sales_order_id.in_(list(on_orders)))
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
            if app_row.sales_order_id in on_orders:
                cut = handed.get(app_row.sales_order_id)
                if cut is None or day < cut:
                    change -= aging_service.order_settled(app_row, payer)
                    if cut is not None:
                        settled_before[app_row.sales_order_id] += aging_service.order_settled(app_row, payer)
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
    # an order invoiced since: what was still open on it moves to the invoice
    # on the invoice's day, so the order and its invoice never both count
    for oid, day in handed.items():
        order_row = on_orders[oid]
        left = (order_totals[oid] - settled_before[oid]).quantize(CENT)
        if left == ZERO:
            continue
        by = db.scalars(select(Invoice.invoice_no).where(
            Invoice.tenant_id == tenant_id, Invoice.sales_order_id == oid, Invoice.deleted_at.is_(None),
            Invoice.status.in_(sorted(invoice_states))).order_by(Invoice.invoice_no)).all()
        found.append(_Fact(day, -left, "order_invoiced", oid, order_row.order_no,
                           f"order {order_row.order_no} now billed by {', '.join(by)}"))
    # a day reads documents, then the money, then what moved it on
    order = {"invoice": 0, "sales_order": 0, "order_invoiced": 0, "payment": 1, "payment_application": 2,
             "invoice_offset": 3}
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


def aging_net(db: Session, tenant_id: str, customer_id: str, currency: str, day: date,
              orders: bool = False) -> Decimal:
    scope = aging_service.Scope(directions=("sales",), claims=False, credits=True, employee_payments=False,
                                orders=orders)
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
             *, generated_by: str | None, statement_no: str, supersedes: CustomerStatement | None = None,
             include_orders: bool = False) -> CustomerStatement:
    if end < start:
        _refuse(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_end is before period_start")
    check_overlap(db, tenant_id, customer_id, currency, start, end, supersedes.id if supersedes else None)
    every = facts(db, tenant_id, customer_id, currency, end, orders=include_orders)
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
        theirs = aging_net(db, tenant_id, customer_id, currency, day, orders=include_orders).quantize(CENT)
        if mine != theirs:
            _refuse(status.HTTP_500_INTERNAL_SERVER_ERROR,
                    f"the {label} balance {mine} disagrees with aging's {theirs} for {day} — a defect in the "
                    "statement read; nothing was frozen")
    statement = CustomerStatement(
        tenant_id=tenant_id, statement_no=statement_no, customer_id=customer_id, currency=currency,
        period_start=start, period_end=end, includes_orders=include_orders, opening_balance=opening, charged_total=charged,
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


# --- drift ---------------------------------------------------------------------------

DRIFT_BASIS = (
    "What the book says now for this statement's customer, currency and period, read by the same rules "
    "as when it was generated, set against the lines it froze. added: facts in the period not on it "
    "(recorded or dated into the period since); removed: lines whose fact no longer counts (the document "
    "voided, deleted or no longer issued — its state now is given); changed: the same fact with another "
    "amount or day. Opening and closing now are what aging says for the day before the period and its "
    "last day. Facts only: whether a difference matters, and what to do about it, is not decided here."
)


def _recorded_at(db: Session, entity_type: str, entity_id: str):
    model = {"invoice": Invoice, "payment": Payment, "payment_application": PaymentApplication,
             "invoice_offset": InvoiceOffset, "sales_order": SalesOrder, "order_invoiced": SalesOrder}[entity_type]
    row = db.get(model, entity_id)
    return getattr(row, "created_at", None) if row is not None else None


def _state_now(db: Session, entity_type: str, entity_id: str) -> dict:
    """The entity's own state now — for a line that no longer counts."""
    if entity_type in ("invoice", "payment", "sales_order", "order_invoiced"):
        row = db.get({"invoice": Invoice, "payment": Payment, "sales_order": SalesOrder,
                      "order_invoiced": SalesOrder}[entity_type], entity_id)
        if row is None:
            return {"exists": False}
        state = {"exists": True, "status": row.status, "deleted": row.deleted_at is not None}
        if entity_type in ("sales_order", "order_invoiced"):
            # an order invoiced since is counted through its invoice now
            state["invoiced_by"] = list(db.scalars(select(Invoice.invoice_no).where(
                Invoice.tenant_id == row.tenant_id, Invoice.sales_order_id == row.id,
                Invoice.deleted_at.is_(None)).order_by(Invoice.invoice_no)).all())
        return state
    if entity_type == "payment_application":
        row = db.get(PaymentApplication, entity_id)
        return {"exists": row is not None}
    return {"exists": db.get(InvoiceOffset, entity_id) is not None}


def _line(fact_type: str, fact_id: str, day, amount: Decimal, reference, description) -> dict:
    return {"entity_type": fact_type, "entity_id": fact_id, "occurred_on": day, "reference": reference,
            "description": description, "charge": float(amount) if amount > 0 else 0.0,
            "credit": float(-amount) if amount < 0 else 0.0}


def drift(db: Session, statement: CustomerStatement) -> dict:
    now = facts(db, statement.tenant_id, statement.customer_id, statement.currency, statement.period_end,
                orders=statement.includes_orders)
    opening_now = sum((f.amount for f in now if f.day < statement.period_start), ZERO).quantize(CENT)
    current = {(f.entity_type, f.entity_id): f for f in now if f.day >= statement.period_start}
    frozen = {(item.entity_type, item.entity_id): item for item in db.scalars(
        select(CustomerStatementItem).where(CustomerStatementItem.statement_id == statement.id)
        .order_by(CustomerStatementItem.line_no)).all()}
    closing_now = (opening_now + sum((f.amount for f in current.values()), ZERO)).quantize(CENT)

    added, removed, changed = [], [], []
    for key, fact in current.items():
        item = frozen.get(key)
        if item is None:
            recorded = _recorded_at(db, *key)
            added.append({**_line(*key, fact.day, fact.amount, fact.reference, fact.description),
                          "recorded_at": recorded,
                          # at or after: generation and a later write never share a
                          # transaction, so an equal stamp is SQLite's whole seconds
                          "recorded_after_generation": bool(recorded and statement.generated_at
                                                            and recorded >= statement.generated_at)})
            continue
        was = (_dec(item.charge) - _dec(item.credit)).quantize(CENT)
        if was != fact.amount.quantize(CENT) or item.occurred_on != fact.day:
            changed.append({"line_no": item.line_no, "entity_type": key[0], "entity_id": key[1],
                            "reference": item.reference,
                            "was": {"occurred_on": item.occurred_on, "amount": float(was)},
                            "now": {"occurred_on": fact.day, "amount": float(fact.amount)}})
    for key, item in frozen.items():
        if key not in current:
            removed.append({"line_no": item.line_no, "entity_type": key[0], "entity_id": key[1],
                            "reference": item.reference, "occurred_on": item.occurred_on,
                            "charge": float(item.charge), "credit": float(item.credit),
                            "state_now": _state_now(db, *key)})
    added.sort(key=lambda row: (row["occurred_on"], row["reference"] or ""))
    opening_was, closing_was = _dec(statement.opening_balance), _dec(statement.closing_balance)
    differences = {"opening": float(opening_now - opening_was), "closing": float(closing_now - closing_was)}
    return {
        "statement_id": statement.id, "statement_no": statement.statement_no, "status": statement.status,
        "customer_id": statement.customer_id, "currency": statement.currency,
        "period_start": statement.period_start, "period_end": statement.period_end,
        "generated_at": statement.generated_at,
        "frozen": {"opening_balance": float(opening_was), "closing_balance": float(closing_was)},
        "now": {"opening_balance": float(opening_now), "closing_balance": float(closing_now)},
        "difference": differences,
        "added": added, "removed": removed, "changed": changed,
        "has_drift": bool(added or removed or changed or any(differences.values())),
        "basis": DRIFT_BASIS,
    }
