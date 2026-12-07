"""Receivables and payables aging — plan docs/plans/statements-and-aging-2026-11-30.md, phase 1."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.billing import handles_money
from app.api.common import envelope
from app.api.common.documents import may_read_payroll
from app.api.deps import Actor, get_actor
from app.api.visibility import FAMILY_BY_MODEL, SHARED_BY_MODEL, _scopes_held, can_read_all
from app.core.business_date import business_today
from app.core.permissions import permissions_cover_any_scope
from app.db.session import get_db
from app.models import ExpenseClaim, Invoice, Payment, SalesOrder
from app.services import aging as aging_service

router = APIRouter()


def _invoice_scopes(actor: Actor) -> set[str] | None:
    """The invoice directions this reader reads in full, or None for all."""
    if actor.bypasses_permissions:
        return None
    family = SHARED_BY_MODEL[Invoice]
    scopes = _scopes_held(actor.permissions, (family.capability, *family.implied_by))
    if scopes is None:
        return None
    return scopes | {scope for verb, scope in family.scope_implied_by
                     if permissions_cover_any_scope(actor.permissions, verb)}


def _reads_payments(actor: Actor) -> bool:
    if actor.bypasses_permissions:
        return True
    family = SHARED_BY_MODEL[Payment]
    return any(permissions_cover_any_scope(actor.permissions, verb) for verb in (family.capability, *family.implied_by))


def reads_all_orders(actor: Actor) -> bool:
    return actor.bypasses_permissions or can_read_all(actor, FAMILY_BY_MODEL[SalesOrder])


def reader_scope(actor: Actor, side: str, orders: bool = False) -> aging_service.Scope:
    """What this reader sees of a side. A side they read none of is a 403; a
    part they cannot read is left out and named in `omitted`, so a total is
    never quietly different from what the reader thinks it is."""
    held = _invoice_scopes(actor)
    wanted = aging_service.SIDES[side]["directions"]
    directions = tuple(d for d in wanted if held is None or d in held)
    if not directions:
        needed = " or ".join(f"invoice.read:{d}" for d in wanted)
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"the {side} side needs {needed}")
    omitted = [f"{d} invoices" for d in wanted if d not in directions]
    claims = "reimbursement" in directions and (
        actor.bypasses_permissions or can_read_all(actor, FAMILY_BY_MODEL[ExpenseClaim]))
    if "reimbursement" in directions and not claims:
        omitted.append("expense claims settled directly (needs expense.read_all)")
    credits = _reads_payments(actor)
    if not credits:
        omitted.append("unapplied payments (needs payment.read)")
    employee_payments = credits and (actor.bypasses_permissions or handles_money(actor) or may_read_payroll(actor))
    if side == "payable" and credits and "reimbursement" in directions and not employee_payments:
        omitted.append("unapplied payments to employees (needs payment.record, payment.apply or payment.advance)")
    counted_orders = orders and side == "receivable" and reads_all_orders(actor)
    if orders and side == "receivable" and not counted_orders:
        omitted.append("sales orders settled directly (needs order.read_all)")
    return aging_service.Scope(directions=directions, claims=claims, credits=credits,
                               employee_payments=employee_payments, omitted=omitted, orders=counted_orders)


@router.get("/aging")
def get_aging(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    side: Annotated[Literal["receivable", "payable"], Query(description="receivable: customers; payable: vendors and employees")],
    as_of: Annotated[date | None, Query(description="default: today")] = None,
    buckets: Annotated[str | None, Query(description="ascending day edges, at most six; default 30,60,90")] = None,
    party_id: Annotated[str | None, Query(description="one customer, vendor or employee")] = None,
    currency: Annotated[str | None, Query(min_length=3, max_length=3)] = None,
    detail: Annotated[bool, Query(description="false leaves out each party's documents")] = True,
    exclude_status: Annotated[str | None, Query(
        description="comma-separated document states to leave out, such as written_off — the workspace's call")] = None,
    orders: Annotated[bool, Query(description=(
        "receivable side: also count sales orders and returns settled directly, without an invoice — "
        "whether they are claims on the customer is the workspace's call"))] = False,
):
    """Who owes what, and how late, as of a day — per currency, per party.

    Open invoices and notes, approved expense claims settled directly, and
    unapplied money, worked out from the facts dated on or before `as_of`
    (so a past day reads as it stood then) and grouped by days past due:
    `not_due`, one column per bucket, `over_N`, `no_due_date` (never
    overdue), and `credits` (unapplied money and open credit notes in the
    party's favour), with `net`. Nothing is converted between currencies.
    Parties are ordered by `net`, largest first — an order, not a priority:
    whom to chase is the workspace's collection policy. The receivable side
    needs `invoice.read:sales`; the payable side `invoice.read:purchase`
    and/or `:reimbursement`; credits need `payment.read`. What the reader
    cannot see is named in `omitted` (`credits_omitted` for unapplied
    money). Payslips are never included. Every state from issue on counts
    (approval on, for a claim); which of them mean "no longer owed", such as
    a write-off, is the workspace's to say with `exclude_status`. Whether
    sales orders settled directly without an invoice are claims on the
    customer is the workspace's too: `orders=true` counts them (needs
    `order.read_all`), never overdue, as `sales_order` / `sales_return`."""
    scope = reader_scope(actor, side, orders)
    try:
        edges = aging_service.parse_edges(buckets)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    read = aging_service.aging(
        db, actor.tenant_id, side, as_of or business_today(), edges, scope,
        party_id=party_id, currency=currency.upper() if currency else None, detail=detail,
        exclude_status=frozenset(part.strip() for part in (exclude_status or "").split(",") if part.strip()),
    )
    read["orders"] = scope.orders
    return envelope(read)
