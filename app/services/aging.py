"""Receivables and payables aging — plan docs/plans/statements-and-aging-2026-11-30.md, phase 1.

Who owes what, and how late, on any day. Outstanding is worked out from the
facts dated on or before `as_of` — documents, settlement rows, credit-note
offsets and payments — never from the running totals, so a past day reads as
it stood then. Today's read agrees with the running totals.

Records only: days and amounts per party and currency. Whom to chase, in what
order, is the workspace's collection policy, applied by the agent. Nothing is
converted between currencies, and nothing without a due date is overdue.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (
    Customer,
    Employee,
    ExpenseClaim,
    ExpenseItem,
    Invoice,
    InvoiceItem,
    InvoiceOffset,
    Payment,
    PaymentApplication,
    SalesOrder,
    Vendor,
)
from app.services.state_machines import counted_states

ZERO = Decimal("0")
CENT = Decimal("0.01")
DEFAULT_EDGES = (30, 60, 90)
MAX_EDGES = 6

# which invoice directions and which payment counterparty each side reads
SIDES = {
    "receivable": {"directions": ("sales",), "party_columns": ("customer_id",)},
    "payable": {"directions": ("purchase", "reimbursement"), "party_columns": ("vendor_id", "payee_employee_id")},
}
# money in the party's favour on this side: a receipt from a customer, a
# prepayment to a supplier or an employee
FAVOUR_DIRECTION = {"receivable": "inbound", "payable": "outbound"}
PARTY_TYPE = {"customer_id": "customer", "vendor_id": "vendor", "payee_employee_id": "employee"}
PARTY_MODEL = {"customer": Customer, "vendor": Vendor, "employee": Employee}

BASIS = (
    "Outstanding as of the day, from facts dated on or before it: documents counted (their workflow "
    "reached issue, or approval for an expense claim, and is not void or deleted) by their date; "
    "settlements by their payment's date (the day applied when it has none), never before the document "
    "they settle, at the amount they settled on it (target_amount across currencies); credit-note "
    "offsets by the day recorded; unapplied money from counted payments dated by then. Days past due "
    "are as_of minus due_date; a document without a due date is never overdue. Unapplied money and open "
    "credit notes in the party's favour are credits; money against them with no document is under "
    "no_due_date. Every figure is in its own currency; nothing is converted. Payslips are not included. "
    "An expense claim billed by a reimbursement invoice is counted through the invoice. With orders=true, "
    "a sales order from confirmation on (a return from approval on) with a customer is counted until an "
    "issued invoice naming it counts, at its agreed total (else its live lines and adjustments; a return "
    "is a credit), dated by order_date, never overdue, less the receipts and refunds applied to it "
    "directly. order_overlaps lists orders paid in part directly and then invoiced for more than was still "
    "open on them — money billed twice — whatever orders is; the figures keep the invoice as issued, and "
    "whether it is right is not decided here."
)


def parse_edges(raw: str | None) -> tuple[int, ...]:
    """`30,60,90` → (30, 60, 90). Raises ValueError with the reason."""
    if raw is None or not raw.strip():
        return DEFAULT_EDGES
    try:
        edges = tuple(int(part) for part in raw.split(","))
    except ValueError as exc:
        raise ValueError("buckets is a comma-separated list of whole days, such as 30,60,90") from exc
    if not edges or len(edges) > MAX_EDGES:
        raise ValueError(f"buckets takes one to {MAX_EDGES} edges")
    if edges[0] < 1 or any(b <= a for a, b in zip(edges, edges[1:])):
        raise ValueError("bucket edges are whole days above zero, ascending")
    return edges


def bucket_labels(edges: tuple[int, ...]) -> list[str]:
    labels, low = ["not_due"], 1
    for edge in edges:
        labels.append(f"{low}-{edge}")
        low = edge + 1
    labels.append(f"over_{edges[-1]}")
    return labels


def bucket_for(days: int, edges: tuple[int, ...]) -> str:
    if days <= 0:
        return "not_due"
    low = 1
    for edge in edges:
        if days <= edge:
            return f"{low}-{edge}"
        low = edge + 1
    return f"over_{edges[-1]}"


def _dec(value) -> Decimal:
    return Decimal(str(value or 0))


def _day(*candidates) -> date | None:
    for value in candidates:
        if value is None:
            continue
        return value.date() if hasattr(value, "date") and callable(value.date) else value
    return None


def _payment_day(payment: Payment) -> date | None:
    return payment.payment_date or _day(payment.paid_at, payment.created_at)


@dataclass
class _Doc:
    type: str
    id: str
    number: str
    title: str | None
    party: tuple[str, str]
    currency: str
    dated: date | None
    due: date | None
    billed: Decimal
    status: str
    settled: Decimal = ZERO
    extra: dict = field(default_factory=dict)


@dataclass
class Scope:
    """What this reader may see on the side asked for."""
    directions: tuple[str, ...]
    claims: bool
    credits: bool
    employee_payments: bool
    omitted: list[str] = field(default_factory=list)
    # sales orders settled directly, counted only when the agent asks and the
    # reader reads every order (plan §11)
    orders: bool = False


def _later(a: date | None, b: date | None) -> date | None:
    if a is None:
        return b
    if b is None:
        return a
    return max(a, b)


def billed_totals(db: Session, tenant_id: str, invoices) -> dict[str, Decimal]:
    """What each invoice bills: the declared total, else its live line sum —
    the rule settlement measures against."""
    line_sums: dict[str, Decimal] = defaultdict(lambda: ZERO)
    undeclared = [inv.id for inv in invoices if inv.total_amount is None]
    if undeclared:
        for item in db.scalars(select(InvoiceItem).where(
                InvoiceItem.tenant_id == tenant_id, InvoiceItem.invoice_id.in_(undeclared),
                InvoiceItem.deleted_at.is_(None))).all():
            if item.amount is not None:
                line_sums[item.invoice_id] += _dec(item.amount)
            elif item.quantity is not None and item.unit_price is not None:
                line_sums[item.invoice_id] += _dec(item.quantity) * _dec(item.unit_price)
    return {inv.id: (_dec(inv.total_amount) if inv.total_amount is not None else line_sums[inv.id]).quantize(CENT)
            for inv in invoices}


def invoice_day(invoice: Invoice) -> date | None:
    return _day(invoice.invoice_date, invoice.issued_at, invoice.created_at)


def claim_day(claim: ExpenseClaim) -> date | None:
    return _day(claim.claim_date, claim.created_at)


def order_day(order: SalesOrder) -> date | None:
    return _day(order.order_date, order.created_at)


def order_billed_days(db: Session, tenant_id: str, *, exclude_status: frozenset[str] = frozenset()
                      ) -> dict[str, date]:
    """The day each sales order passed to its invoice: the earliest day a
    live invoice naming it counts (from issue on, by the invoice's day).
    Before that day the order is its own claim; from it on, the invoice is
    (FIN-01). A draft invoice hands nothing over."""
    states = counted_states(db, tenant_id, "invoice") - exclude_status
    days: dict[str, date] = {}
    for inv in db.scalars(select(Invoice).where(
            Invoice.tenant_id == tenant_id, Invoice.sales_order_id.is_not(None),
            Invoice.deleted_at.is_(None), Invoice.status.in_(sorted(states)))).all():
        day = invoice_day(inv)
        if day is not None and (inv.sales_order_id not in days or day < days[inv.sales_order_id]):
            days[inv.sales_order_id] = day
    return days


def counted_orders(db: Session, tenant_id: str, *, customer_id: str | None, currency: str | None,
                   through: date, exclude_status: frozenset[str] = frozenset(),
                   keep_invoiced: bool = False) -> list[SalesOrder]:
    """Sales orders and returns that are a claim on a customer without an
    invoice on `through`: a customer named, an order from confirmation on and
    a return from approval on, not deleted, dated by `through`, and not yet
    passed to an invoice by then (`order_billed_days`). An order invoiced
    later still counts on the days before its invoice. `keep_invoiced` also
    returns the orders that were their own claim for a while and passed to
    an invoice by `through` — the statement reads that handover as a line.
    Whether the workspace treats orders as claims at all is the caller's."""
    order_states = counted_states(db, tenant_id, "sales_order") - exclude_status
    return_states = counted_states(db, tenant_id, "sales_return") - exclude_status
    billed = order_billed_days(db, tenant_id, exclude_status=exclude_status)
    stmt = select(SalesOrder).where(
        SalesOrder.tenant_id == tenant_id,
        SalesOrder.deleted_at.is_(None),
        SalesOrder.customer_id.is_not(None),
        or_((SalesOrder.order_kind == "return") & SalesOrder.status.in_(sorted(return_states)),
            (SalesOrder.order_kind != "return") & SalesOrder.status.in_(sorted(order_states))),
    )
    if customer_id:
        stmt = stmt.where(SalesOrder.customer_id == customer_id)
    if currency:
        stmt = stmt.where(SalesOrder.currency == currency)
    found = []
    for order in db.scalars(stmt).all():
        day = order_day(order) or through
        handed = billed.get(order.id)
        if day > through:
            continue
        if handed is None or handed > through or (keep_invoiced and handed > day):
            found.append(order)
    return found


def order_totals(db: Session, orders) -> dict[str, Decimal]:
    """What each order bills, signed: the rule direct settlement measures
    against (`order_live_total`)."""
    from app.api.common.charging import order_live_total

    return {order.id: _dec(order_live_total(db, order)).quantize(CENT) for order in orders}


def order_settled(app_row: PaymentApplication, payer: Payment) -> Decimal:
    """What a direct settlement moved on its order: a receipt adds, a refund
    takes away, at the order's amount across currencies."""
    moved = _dec(app_row.target_amount if app_row.target_amount is not None else app_row.amount_applied)
    return moved if payer.direction == "inbound" else -moved


def application_days(db: Session, tenant_id: str, rows) -> dict[str, date | None]:
    """The day each settlement row counts, the same on both of its sides: its
    payment's date (the day applied when the payment has none), and never
    before the document it settles — an invoice or claim by its date, a
    payment it nets against by that payment's day. `rows` are
    (PaymentApplication, paying Payment) pairs."""
    invoice_ids = {a.invoice_id for a, _p in rows if a.invoice_id}
    claim_ids = {a.expense_claim_id for a, _p in rows if a.expense_claim_id}
    order_ids = {a.sales_order_id for a, _p in rows if a.sales_order_id}
    payment_ids = {a.to_payment_id for a, _p in rows if a.to_payment_id}
    target: dict[str, date | None] = {}
    if invoice_ids:
        for inv in db.scalars(select(Invoice).where(Invoice.tenant_id == tenant_id,
                                                    Invoice.id.in_(invoice_ids))).all():
            target[inv.id] = invoice_day(inv)
    if claim_ids:
        for claim in db.scalars(select(ExpenseClaim).where(ExpenseClaim.tenant_id == tenant_id,
                                                           ExpenseClaim.id.in_(claim_ids))).all():
            target[claim.id] = claim_day(claim)
    if order_ids:
        for order in db.scalars(select(SalesOrder).where(SalesOrder.tenant_id == tenant_id,
                                                         SalesOrder.id.in_(order_ids))).all():
            target[order.id] = order_day(order)
    if payment_ids:
        for pay in db.scalars(select(Payment).where(Payment.tenant_id == tenant_id,
                                                    Payment.id.in_(payment_ids))).all():
            target[pay.id] = _payment_day(pay)
    days: dict[str, date | None] = {}
    for app_row, payer in rows:
        base = payer.payment_date or _day(app_row.applied_at)
        aim = app_row.invoice_id or app_row.expense_claim_id or app_row.sales_order_id or app_row.to_payment_id
        days[app_row.id] = _later(base, target.get(aim)) if aim else base
    return days


def order_overlaps(db: Session, tenant_id: str, invoices, billed: dict[str, Decimal], as_of: date
                   ) -> dict[str, dict]:
    """Sales orders settled directly in part and then invoiced for more than
    was still open on them: the overlap is money the invoices bill that the
    customer already paid on the order. Reported, never corrected — a full
    invoice may be right (it shows the payment as a deduction) or may need a
    credit note or the payment moved onto it; that is the agent's call. Read
    per order, in the order's currency; invoices in another currency are not
    compared."""
    by_order: dict[str, list] = defaultdict(list)
    for inv in invoices:
        if inv.direction == "sales" and inv.sales_order_id:
            by_order[inv.sales_order_id].append(inv)
    if not by_order:
        return {}
    orders = {o.id: o for o in db.scalars(select(SalesOrder).where(
        SalesOrder.tenant_id == tenant_id, SalesOrder.id.in_(list(by_order)))).all()}
    rows = db.execute(
        select(PaymentApplication, Payment).join(Payment, PaymentApplication.payment_id == Payment.id)
        .where(PaymentApplication.tenant_id == tenant_id, PaymentApplication.sales_order_id.in_(list(orders)))
    ).all()
    days = application_days(db, tenant_id, rows)
    settled: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for app_row, payer in rows:
        day = days[app_row.id]
        if day is not None and day <= as_of:
            settled[app_row.sales_order_id] += order_settled(app_row, payer)
    totals = order_totals(db, orders.values())
    found: dict[str, dict] = {}
    for order_id, billing in by_order.items():
        order = orders.get(order_id)
        if order is None or not settled[order_id] or any(inv.currency != order.currency for inv in billing):
            continue
        invoiced = sum((billed[inv.id] for inv in billing), ZERO)
        overlap = (settled[order_id] + invoiced - totals[order_id]).quantize(CENT)
        if overlap > ZERO:
            found[order_id] = {
                "order_id": order_id, "order_no": order.order_no, "currency": order.currency,
                "order_total": float(totals[order_id]), "settled_directly": float(settled[order_id].quantize(CENT)),
                "invoiced": float(invoiced.quantize(CENT)), "overlap": float(overlap),
                "invoices": [{"id": inv.id, "number": inv.invoice_no} for inv in billing],
            }
    return found


def offset_day(offset: InvoiceOffset, invoice_dated: date | None, note_dated: date | None) -> date | None:
    """An offset counts on the day it was recorded, and never before either
    document."""
    return _later(_later(_day(offset.created_at), invoice_dated), note_dated)


def aging(
    db: Session,
    tenant_id: str,
    side: str,
    as_of: date,
    edges: tuple[int, ...],
    scope: Scope,
    *,
    party_id: str | None = None,
    currency: str | None = None,
    detail: bool = True,
    exclude_status: frozenset[str] = frozenset(),
) -> dict:
    invoice_states = counted_states(db, tenant_id, "invoice")
    payment_states = counted_states(db, tenant_id, "payment")
    docs: dict[str, _Doc] = {}
    overlaps: dict[str, dict] = {}

    # --- invoices and notes --------------------------------------------------
    if scope.directions:
        stmt = select(Invoice).where(
            Invoice.tenant_id == tenant_id,
            Invoice.direction.in_(scope.directions),
            Invoice.deleted_at.is_(None),
            Invoice.status.in_(sorted(invoice_states - exclude_status)),
        )
        if currency:
            stmt = stmt.where(Invoice.currency == currency)
        if party_id:
            stmt = stmt.where((Invoice.customer_id == party_id) | (Invoice.vendor_id == party_id)
                              | (Invoice.payee_employee_id == party_id))
        invoices = [inv for inv in db.scalars(stmt).all() if (invoice_day(inv) or as_of) <= as_of]
        totals = billed_totals(db, tenant_id, invoices)
        for inv in invoices:
            column = "customer_id" if inv.direction == "sales" else (
                "vendor_id" if inv.direction == "purchase" else "payee_employee_id")
            billed = totals[inv.id]
            docs[inv.id] = _Doc(
                type=inv.invoice_kind or "invoice", id=inv.id, number=inv.invoice_no, title=inv.title,
                party=(PARTY_TYPE[column], getattr(inv, column)), currency=inv.currency,
                dated=invoice_day(inv), due=inv.due_date,
                billed=billed.quantize(CENT), status=inv.status,
                extra={"direction": inv.direction},
            )
        if side == "receivable":
            overlaps = order_overlaps(db, tenant_id, invoices, totals, as_of)
            for overlap in overlaps.values():
                for named in overlap["invoices"]:
                    docs[named["id"]].extra["order_overlap"] = {
                        "order_id": overlap["order_id"], "overlap": overlap["overlap"]}

    # --- expense claims settled directly (payable, employees) -----------------
    if scope.claims:
        claim_states = counted_states(db, tenant_id, "expense_claim")
        billed_claims = select(Invoice.expense_claim_id).where(
            Invoice.tenant_id == tenant_id, Invoice.expense_claim_id.is_not(None), Invoice.deleted_at.is_(None))
        stmt = select(ExpenseClaim).where(
            ExpenseClaim.tenant_id == tenant_id,
            ExpenseClaim.deleted_at.is_(None),
            ExpenseClaim.status.in_(sorted(claim_states - exclude_status)),
            ExpenseClaim.id.not_in(billed_claims),
        )
        if currency:
            stmt = stmt.where(ExpenseClaim.currency == currency)
        if party_id:
            stmt = stmt.where(ExpenseClaim.employee_id == party_id)
        claims = [c for c in db.scalars(stmt).all() if (claim_day(c) or as_of) <= as_of]
        totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
        if claims:
            for item in db.scalars(select(ExpenseItem).where(
                    ExpenseItem.tenant_id == tenant_id, ExpenseItem.claim_id.in_([c.id for c in claims]),
                    ExpenseItem.deleted_at.is_(None))).all():
                totals[item.claim_id] += _dec(item.amount)
        for claim in claims:
            docs[claim.id] = _Doc(
                type="expense_claim", id=claim.id, number=claim.title, title=claim.title,
                party=("employee", claim.employee_id), currency=claim.currency,
                dated=claim_day(claim), due=None,
                billed=totals[claim.id].quantize(CENT), status=claim.status,
            )

    # --- sales orders settled directly (receivable, when asked) ---------------
    if side == "receivable" and scope.orders:
        orders = counted_orders(db, tenant_id, customer_id=party_id, currency=currency, through=as_of,
                                exclude_status=exclude_status)
        totals = order_totals(db, orders)
        for order in orders:
            docs[order.id] = _Doc(
                type="sales_return" if order.order_kind == "return" else "sales_order", id=order.id,
                number=order.order_no, title=order.title, party=("customer", order.customer_id),
                currency=order.currency, dated=order_day(order), due=None, billed=totals[order.id],
                status=order.status, extra={"billing_account_id": order.billing_account_id},
            )

    # --- settlements and offsets on those documents ----------------------------
    if docs:
        ids = list(docs)
        apps = db.execute(
            select(PaymentApplication, Payment)
            .join(Payment, PaymentApplication.payment_id == Payment.id)
            .where(PaymentApplication.tenant_id == tenant_id,
                   (PaymentApplication.invoice_id.in_(ids)) | (PaymentApplication.expense_claim_id.in_(ids))
                   | (PaymentApplication.sales_order_id.in_(ids)))
        ).all()
        days = application_days(db, tenant_id, apps)
        for app_row, payer in apps:
            doc = docs[app_row.invoice_id or app_row.expense_claim_id or app_row.sales_order_id]
            day = days[app_row.id]
            if day is None or day > as_of:
                continue
            if app_row.sales_order_id:
                doc.settled += order_settled(app_row, payer)
                continue
            moved = _dec(app_row.target_amount if app_row.target_amount is not None else app_row.amount_applied)
            doc.settled += -moved if doc.type == "credit_note" else moved
        offsets = db.scalars(select(InvoiceOffset).where(
            InvoiceOffset.tenant_id == tenant_id,
            (InvoiceOffset.invoice_id.in_(ids)) | (InvoiceOffset.credit_note_id.in_(ids)))).all()
        for offset in offsets:
            invoice, note = docs.get(offset.invoice_id), docs.get(offset.credit_note_id)
            dated = {inv.id: invoice_day(inv) for inv in db.scalars(select(Invoice).where(
                Invoice.tenant_id == tenant_id, Invoice.id.in_([offset.invoice_id, offset.credit_note_id]))).all()}
            day = offset_day(offset, dated.get(offset.invoice_id), dated.get(offset.credit_note_id))
            if day is None or day > as_of:
                continue
            if invoice is not None:
                invoice.settled += _dec(offset.amount)
            if note is not None:
                note.settled -= _dec(offset.amount)

    # --- unapplied money -------------------------------------------------------
    if scope.credits:
        columns = [c for c in SIDES[side]["party_columns"]
                   if c != "payee_employee_id" or scope.employee_payments]
        if columns:
            stmt = select(Payment).where(
                Payment.tenant_id == tenant_id,
                Payment.deleted_at.is_(None),
                Payment.status.in_(sorted(payment_states)),
                or_(*[getattr(Payment, c).is_not(None) for c in columns]),
            )
            if currency:
                stmt = stmt.where(Payment.currency == currency)
            if party_id:
                stmt = stmt.where(or_(*[getattr(Payment, c) == party_id for c in columns]))
            payments = [p for p in db.scalars(stmt).all() if (_payment_day(p) or as_of) <= as_of]
            if payments:
                by_id = {p.id: p for p in payments}
                pids = list(by_id)
                # money leaves a payment on the day its settlement counts —
                # the same day the document it settles sees it
                used: dict[str, Decimal] = defaultdict(lambda: ZERO)
                rows = db.execute(
                    select(PaymentApplication, Payment)
                    .join(Payment, PaymentApplication.payment_id == Payment.id)
                    .where(PaymentApplication.tenant_id == tenant_id,
                           (PaymentApplication.payment_id.in_(pids)) | (PaymentApplication.to_payment_id.in_(pids)))
                ).all()
                payroll = _payroll_settling(db, tenant_id, pids)
                days = application_days(db, tenant_id, rows)
                for app_row, _payer in rows:
                    target_payment = by_id.get(app_row.to_payment_id) if app_row.to_payment_id else None
                    day = days[app_row.id]
                    if day is None or day > as_of:
                        continue
                    if app_row.payment_id in by_id:
                        used[app_row.payment_id] += _dec(app_row.amount_applied)
                    if target_payment is not None:
                        used[target_payment.id] += _dec(app_row.amount_applied)
                for payment in payments:
                    if payment.id in payroll:
                        continue
                    left = (_dec(payment.amount) - used[payment.id]).quantize(CENT)
                    if left == ZERO:
                        continue
                    column = next(c for c in columns if getattr(payment, c) is not None)
                    favour = payment.direction == FAVOUR_DIRECTION[side]
                    docs[payment.id] = _Doc(
                        type="payment", id=payment.id, number=payment.payment_no, title=payment.reference_no,
                        party=(PARTY_TYPE[column], getattr(payment, column)), currency=payment.currency,
                        dated=_payment_day(payment), due=None, billed=_dec(payment.amount).quantize(CENT),
                        status=payment.status, settled=_dec(payment.amount) - left,
                        extra={"direction": payment.direction, "unapplied": left, "favour": favour},
                    )

    result = _assemble(db, tenant_id, side, as_of, edges, scope, docs, detail)
    result["excluded_statuses"] = sorted(exclude_status)
    # invoices billing money already paid on their order, beside the figures
    result["order_overlaps"] = sorted(overlaps.values(), key=lambda row: row["order_no"] or "")
    return result


def _payroll_settling(db: Session, tenant_id: str, payment_ids: list[str]) -> set[str]:
    """Payments that settle a payslip: their amount is someone's net pay."""
    return set(db.scalars(
        select(PaymentApplication.payment_id)
        .join(Invoice, PaymentApplication.invoice_id == Invoice.id)
        .where(PaymentApplication.tenant_id == tenant_id, PaymentApplication.payment_id.in_(payment_ids),
               Invoice.direction == "payroll")
    ).all())


def _assemble(db, tenant_id, side, as_of, edges, scope, docs: dict[str, _Doc], detail: bool) -> dict:
    labels = bucket_labels(edges)
    columns = [*labels, "no_due_date", "credits", "net"]

    def empty() -> dict[str, Decimal]:
        return {key: ZERO for key in columns}

    per_currency: dict[str, dict] = {}
    for doc in docs.values():
        if doc.type == "payment":
            unapplied = doc.extra["unapplied"]
            amount = -unapplied if doc.extra["favour"] else unapplied
            bucket, days = ("credits" if amount < 0 else "no_due_date"), None
        else:
            amount = (doc.billed - doc.settled).quantize(CENT)
            if amount == ZERO:
                continue
            if amount < 0:
                bucket, days = "credits", None
            elif doc.due is None:
                bucket, days = "no_due_date", None
            else:
                days = (as_of - doc.due).days
                bucket = bucket_for(days, edges)
        block = per_currency.setdefault(doc.currency, {"totals": empty(), "parties": {}})
        party = block["parties"].setdefault(doc.party, {"totals": empty(), "documents": [], "oldest": None})
        for target in (block["totals"], party["totals"]):
            target[bucket] += amount
            target["net"] += amount
        if days is not None and days > 0:
            party["oldest"] = days if party["oldest"] is None else max(party["oldest"], days)
        party["documents"].append(_doc_read(doc, amount, bucket, days))

    names = _party_names(db, tenant_id, {p for block in per_currency.values() for p in block["parties"]})
    currencies = []
    for code in sorted(per_currency):
        block = per_currency[code]
        parties = []
        for key, party in block["parties"].items():
            entry = {
                "party_type": key[0], "party_id": key[1], "name": names.get(key),
                "totals": {k: float(v) for k, v in party["totals"].items()},
                "oldest_days_past_due": party["oldest"],
            }
            if detail:
                entry["documents"] = sorted(
                    party["documents"], key=lambda d: (d["due_date"] or d["date"] or date.max, d["number"] or ""))
            parties.append(entry)
        parties.sort(key=lambda p: (-p["totals"]["net"], p["name"] or "", p["party_id"]))
        currencies.append({"currency": code, "totals": {k: float(v) for k, v in block["totals"].items()},
                           "parties": parties})
    return {
        "side": side, "as_of": as_of, "buckets": labels,
        "currencies": currencies,
        "credits_omitted": not scope.credits,
        "omitted": scope.omitted,
        "basis": BASIS,
    }


def _doc_read(doc: _Doc, outstanding: Decimal, bucket: str, days: int | None) -> dict:
    read = {
        "type": doc.type, "id": doc.id, "number": doc.number, "title": doc.title, "status": doc.status,
        "date": doc.dated, "due_date": doc.due, "days_past_due": days, "bucket": bucket,
        "billed": float(doc.billed), "settled": float(doc.settled.quantize(CENT)),
        "outstanding": float(outstanding),
    }
    if doc.type == "payment":
        read["direction"] = doc.extra["direction"]
    if doc.type in ("sales_order", "sales_return"):
        read["billing_account_id"] = doc.extra["billing_account_id"]
    if "order_overlap" in doc.extra:
        read["order_overlap"] = doc.extra["order_overlap"]
    return read


def _party_names(db: Session, tenant_id: str, keys: set[tuple[str, str]]) -> dict[tuple[str, str], str]:
    names: dict[tuple[str, str], str] = {}
    by_type: dict[str, list[str]] = defaultdict(list)
    for party_type, party_id in keys:
        by_type[party_type].append(party_id)
    for party_type, ids in by_type.items():
        model = PARTY_MODEL[party_type]
        for row_id, name in db.execute(
                select(model.id, model.name).where(model.tenant_id == tenant_id, model.id.in_(ids))).all():
            names[(party_type, row_id)] = name
    return names
