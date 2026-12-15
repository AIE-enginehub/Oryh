"""The treasury desk: fin accounts and the bank register.

Where the company's money actually sits and moves — bank accounts, the cash
box, third-party payment balances (WeChat Pay/Alipay/PayPal). The register is
the bank's truth: rows append, never edit; a wrong row is a counter-entry;
the account's balance is a running sum with exactly one write path
(`post_fin_account_trans`). Reconciliation state is derived — an unlinked
row is one whose links are null, and nothing stores "reconciled" anywhere.

Everything here, reads included, sits behind `fin_account.manage` — the
cashier's desk, split from the accountant's `payment.record` on purpose
(separation of treasury and accounting): cash position and salary payout lines are payroll-grade
sensitive, so the member surface deliberately never sees them.

oryh holds no PSP credentials and pulls no statements: the tenant's own
agent fetches bills with the tenant's own tools and imports them through
/bulk, where `reference_no` makes re-imports idempotent.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.common import (
    ListFilters,
    list_filters,
    ORDER_BY_DOC,
    PAGE_SIZE_DOC,
    archive_row,
    commit_or_conflict,
    envelope,
    get_scoped_or_404,
    list_rows,
    requested_pagination,
    require_active_row,
    status_scope,
)
from app.api.deps import Actor, attributed, get_actor, require_permission
from app.db.session import get_db
from app.models import FinAccount, FinAccountTrans, Payment
from app.schemas import (
    _FinTransAmounts,
    APIModel,
    BulkFinAccountTransRow,
    Envelope,
    FinAccountBase,
    FinAccountStatus,
    FinAccountTransType,
    ListEnvelope,
    partial_model,
    RequestModel,
)
from datetime import datetime
from pydantic import AliasChoices, Field
from typing import Any, Literal
from app.services.treasury import (
    line_coverage,
    linkable_payment_states,
    payment_landings,
    post_fin_account_trans,
)
from app.services.type_options import require_type_option


# Request and response models of this router (docs/development/router-local-models.md).
class CreateFinAccountRequest(FinAccountBase):
    name: str = Field(min_length=1, max_length=200)
    # lands as the register's FIRST row (trans_type `opening`) — the balance
    # column is derived and nothing ever edits it
    opening_balance: float | None = Field(default=None, le=9_999_999_999.99, ge=-9_999_999_999.99)
    opening_date: date | None = None


class UpdateFinAccountRequest(partial_model("UpdateFinAccountRequestFields", FinAccountBase)):
    # no balance field on purpose: the register is the only way money moves
    name: str | None = Field(default=None, min_length=1, max_length=200)


class FinAccountRead(APIModel):
    id: str
    name: str
    institution: str | None = None
    account_number: str | None = None
    account_type: str
    currency: str
    current_balance: float
    status: FinAccountStatus
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


FinAccountListEnvelope = ListEnvelope[FinAccountRead]


FinAccountEnvelope = Envelope[FinAccountRead]


class CreateFinAccountTransRequest(_FinTransAmounts):
    fin_account_id: str
    # omitted -> derived from the sign (deposit / withdrawal); state it for
    # fees, interest, transfers, refunds, adjustments
    trans_type: FinAccountTransType | None = None
    amount: float = Field(ge=-9_999_999_999.99, le=9_999_999_999.99)
    gross_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    fee_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    trans_date: date | None = None
    counterparty: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    reference_no: str | None = Field(default=None, max_length=128)
    payment_id: str | None = None
    entity_type: str | None = Field(default=None, max_length=50)
    entity_id: str | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class LinkFinAccountTransRequest(RequestModel):
    """The ONLY writable part of a register row after it lands: the
    reconciliation links. Everything else is the bank's fact — a wrong one is
    corrected by a counter-entry, and any other field here is a 422 by the
    strict-request rule, which is the immutability teaching itself."""

    payment_id: str | None = None
    # a batch: the reference_no the settled payments share (payroll run,
    # payment run) — the members must sum to this line exactly
    payment_reference_no: str | None = Field(default=None, max_length=100)
    entity_type: str | None = Field(default=None, max_length=50)
    entity_id: str | None = None


class FinAccountTransRead(APIModel):
    id: str
    fin_account_id: str
    trans_type: str
    amount: float
    gross_amount: float | None = None
    fee_amount: float | None = None
    trans_date: date | None = None
    counterparty: str | None = None
    description: str | None = None
    reference_no: str | None = None
    payment_id: str | None = None
    payment_reference_no: str | None = None
    # the account's status: `archived` marks the line as history
    account_status: str | None = None
    # derived on the link write: how many payments the batch link settles,
    # and what they sum to (equal to |amount| by construction)
    payments_settled: int | None = None
    payments_total: float | None = None
    entity_type: str | None = None
    entity_id: str | None = None
    created_by: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime


FinAccountTransListEnvelope = ListEnvelope[FinAccountTransRead]


FinAccountTransEnvelope = Envelope[FinAccountTransRead]


class BulkFinAccountTransImportRequest(RequestModel):
    fin_account_id: str
    rows: list[BulkFinAccountTransRow] = Field(min_length=1, max_length=500)
    dry_run: bool = False
    on_error: Literal["abort", "skip"] = "abort"


def require_entity_uuid(entity_id: str | None) -> None:
    """`entity_id` promises resolvability — the column is uuid-typed, and a
    Tmall order number there was a 500 from inside the column type, not an
    answer. The refusal names where the reference DOES go, because the
    caller's need is real; only the column is wrong."""
    if entity_id is None:
        return
    try:
        uuid.UUID(entity_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"entity_id must be the uuid of a record in this system — "
                f"{entity_id!r} is not one. An external order "
                "(Tmall, JD, another system) goes in `custom_fields`, e.g. "
                '{"source": "tmall", "order_no": "..."}'
            ),
        )


router = APIRouter()


# register rows that explain themselves by type: nothing of ours will ever
# link to them, so the reconciliation queue never shows them
SELF_EXPLAINING_TYPES = ("opening", "fee", "interest", "adjustment", "transfer_in", "transfer_out")


def _require_treasury(actor: Actor) -> None:
    require_permission(actor, "fin_account.manage")


def _require_active_account(db: Session, tenant_id: str, fin_account_id: str) -> FinAccount:
    return require_active_row(
        db, FinAccount, tenant_id, fin_account_id, "fin account",
        detail="fin account is archived — set it active before posting to its register",
    )


def _require_same_currency(account: FinAccount, payment: Payment) -> None:
    """A register line links a payment in the account's own currency. Ten
    dollars landing on a yuan account is an exchange, and an exchange is its
    own fact — the rate, the amounts on both sides, the difference — not a
    link that lets 10 USD read as 10 CNY (deep-test F5, 2026-09-24; the
    workspace's decision is to refuse rather than model it)."""
    if payment.currency != account.currency:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"payment {payment.id} is in {payment.currency}; account {account.name} is in "
                f"{account.currency} — a register line links a payment of its own currency; "
                "record the exchange as its own line and settle in the account's currency"
            ),
        )


def _require_live_payment(db: Session, tenant_id: str, payment: Payment) -> None:
    """A bank line links a payment that moved — or is approved to move —
    money, and one that still exists (review 2026-10-26, finding 2)."""
    if payment.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail=f"payment {payment.payment_no} is deleted — a bank line links a live payment")
    if payment.status not in linkable_payment_states(db, tenant_id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"payment {payment.payment_no} is {payment.status!r} — a bank line links a payment that is "
                "approved or paid; money the bank moved for a draft, a cancelled or a voided payment is "
                "the accountant's question first"
            ),
        )


def _require_link_coherence(
    db: Session, tenant_id: str, account: FinAccount, payment_id: str | None, amount: float,
    *, gross_amount: float | None = None, line_id: str | None = None,
) -> None:
    """A register line linked to a payment must move money the way the
    payment says it moves: outbound documents land as negative lines,
    inbound as positive. Amounts may differ (fees, partial legs) — the sign
    may not, because a backwards link is a wrong answer the three-way reader
    would repeat. The currency may not differ either. And the payment lands
    once: its lines together carry no more than its amount, and a payment
    its batch line already settles takes no line of its own (review
    2026-10-26, finding 1). `line_id` is the line being re-linked, which
    does not count against itself."""
    if payment_id is None:
        return
    payment = get_scoped_or_404(db, Payment, tenant_id, payment_id)
    _require_live_payment(db, tenant_id, payment)
    _require_same_currency(account, payment)
    wanted = -1 if payment.direction == "outbound" else 1
    if amount * wanted <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"payment {payment_id} is {payment.direction} — its cash landing "
                f"is a {'negative' if wanted < 0 else 'positive'} register line, "
                f"not {amount}"
            ),
        )
    others = [(line, via) for line, via in payment_landings(db, tenant_id, payment) if line.id != line_id]
    batch = next((line for line, via in others if via == "batch"), None)
    if batch is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"payment {payment.payment_no} already lands through batch line {batch.id} "
                f"({payment.reference_no}) — one payment, one landing"
            ),
        )
    carried = sum(line_coverage(line) for line, _ in others)
    this = abs(float(gross_amount if gross_amount is not None else amount))
    if carried + this > float(payment.amount) + 0.005:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"payment {payment.payment_no} is {float(payment.amount):.2f}; its lines already carry "
                f"{carried:.2f}, and this one {this:.2f} would make {carried + this:.2f} — a payment lands "
                "once. A bank charge is the line's fee_amount or its own `fee` line"
            ),
        )


def _require_batch_coherence(
    db: Session, tenant_id: str, account: FinAccount, reference_no: str, amount: float,
    *, line_id: str | None = None,
) -> tuple[int, float]:
    """One bank line settling a BATCH: every live payment sharing this
    reference_no must move money the way the line does, and they must sum
    to the line exactly — a payroll run or a payment run leaves the bank as
    one debit of the batch total, and the bank's own charge for it is a
    separate `fee` line. A mismatch is a person's question: the refusal
    names the count, the sum and the difference."""
    # live members only: a voided member was bounced and reissued, a draft
    # never left — neither is part of what the bank debited (review
    # 2026-10-26, finding 3)
    members = db.scalars(
        select(Payment).where(
            Payment.tenant_id == tenant_id,
            Payment.reference_no == reference_no,
            Payment.deleted_at.is_(None),
            Payment.status.in_(linkable_payment_states(db, tenant_id)),
        )
    ).all()
    if not members:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"no approved or paid payments share reference_no {reference_no!r} — a batch link names "
                "the payments' own batch number"
            ),
        )
    for member in members:
        _require_same_currency(account, member)
    wanted = -1 if members[0].direction == "outbound" else 1
    if any((-1 if m.direction == "outbound" else 1) != wanted for m in members) or amount * wanted <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"the {len(members)} payments under {reference_no!r} must all move money "
                f"the way this line does ({'out' if amount < 0 else 'in'})"
            ),
        )
    total = round(sum(float(m.amount) for m in members), 2)
    if abs(total - abs(amount)) > 0.005:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"{len(members)} payments under {reference_no!r} sum to {total}, this line is "
                f"{abs(amount)} — a difference of {round(abs(amount) - total, 2)}. A batch settles "
                "exactly; a bank charge is its own `fee` line, a bounced member is voided and "
                "reissued, never absorbed here"
            ),
        )
    # the landing rules last: a backwards or short batch says so first
    taken = db.scalar(select(FinAccountTrans.id).where(
        FinAccountTrans.tenant_id == tenant_id, FinAccountTrans.payment_reference_no == reference_no,
        *([FinAccountTrans.id != line_id] if line_id else []),
    ).limit(1))
    if taken is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"batch {reference_no!r} already lands on line {taken} — one batch, one landing",
        )
    alone = db.scalars(select(Payment.payment_no).join(FinAccountTrans, FinAccountTrans.payment_id == Payment.id).where(
        FinAccountTrans.tenant_id == tenant_id, Payment.id.in_([m.id for m in members]),
        *([FinAccountTrans.id != line_id] if line_id else []),
    )).all()
    if alone:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{', '.join(sorted(set(alone)))} already land on lines of their own — a payment lands once; "
                "unlink those lines or settle the batch without them"
            ),
        )
    return len(members), total


POSITIVE_TYPES = frozenset({"deposit", "interest", "transfer_in"})
NEGATIVE_TYPES = frozenset({"withdrawal", "fee", "transfer_out"})


def _sign_error(amount: float, trans_type: str) -> str | None:
    """The teaching half of the database's own sign CHECK — the refusal
    reaches the agent as words instead of a constraint name."""
    if trans_type in POSITIVE_TYPES and amount < 0:
        return f"a {trans_type} moves money IN — its amount is positive, not {amount}"
    if trans_type in NEGATIVE_TYPES and amount > 0:
        return f"a {trans_type} moves money OUT — its amount is negative, not {amount}"
    return None


def _derived_type(amount: float, stated: str | None) -> str:
    if stated is not None:
        return stated
    return "deposit" if amount > 0 else "withdrawal"


# --- accounts ---------------------------------------------------------------


@router.get("/fin-accounts", response_model=FinAccountListEnvelope, response_model_exclude_unset=True)
def list_fin_accounts(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    account_type: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(FinAccount, ranges=('created_at',), equals=('currency',)))] = None,
):
    _require_treasury(actor)
    return list_rows(
        db,
        select(FinAccount).where(FinAccount.tenant_id == actor.tenant_id),
        filters={
            FinAccount.account_type: account_type,
            FinAccount.status: status_scope(status_filter),
        },
        keyword=keyword,
        keyword_columns=(FinAccount.name, FinAccount.institution, FinAccount.account_number),
        order_by=(FinAccount.created_at.asc(), FinAccount.id.asc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=FinAccountRead,
        extra=extra,
    )


@router.post("/fin-accounts", response_model=FinAccountEnvelope, response_model_exclude_unset=True,
             status_code=status.HTTP_201_CREATED)
def create_fin_account(
    payload: CreateFinAccountRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    _require_treasury(actor)
    tenant_id = actor.tenant_id
    require_type_option(db, tenant_id, "fin_account_type", payload.account_type)
    account = FinAccount(
        tenant_id=tenant_id,
        name=payload.name,
        institution=payload.institution,
        account_number=payload.account_number,
        account_type=payload.account_type,
        currency=payload.currency,
        status=payload.status,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(account)
    try:
        db.flush()
        if payload.opening_balance is not None and payload.opening_balance != 0:
            # the opening balance IS the register's first row — the balance
            # column is derived and starts moving here, never by an edit
            post_fin_account_trans(
                db, account=account,
                amount=payload.opening_balance,
                trans_type="opening",
                trans_date=payload.opening_date,
                description="opening balance",
                created_by=attributed(actor, None),
            )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"a fin account named {payload.name!r} already exists",
        )
    db.refresh(account)
    return envelope(FinAccountRead.model_validate(account).model_dump(by_alias=True))


@router.get("/fin-accounts/{account_id}", response_model=FinAccountEnvelope,
            response_model_exclude_unset=True)
def get_fin_account(
    account_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    _require_treasury(actor)
    account = get_scoped_or_404(db, FinAccount, actor.tenant_id, account_id)
    return envelope(FinAccountRead.model_validate(account).model_dump(by_alias=True))


@router.patch("/fin-accounts/{account_id}", response_model=FinAccountEnvelope,
              response_model_exclude_unset=True)
def update_fin_account(
    account_id: str,
    payload: UpdateFinAccountRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    _require_treasury(actor)
    account = get_scoped_or_404(db, FinAccount, actor.tenant_id, account_id)
    updates = payload.model_dump(exclude_unset=True)
    if "currency" in updates and updates["currency"] != account.currency:
        # the balance and every register line are amounts IN a currency;
        # renaming the unit would restate all of them (deep-test F5)
        lines = db.scalar(
            select(func.count()).select_from(FinAccountTrans).where(
                FinAccountTrans.tenant_id == actor.tenant_id, FinAccountTrans.fin_account_id == account.id,
            )
        ) or 0
        if lines or abs(float(account.current_balance or 0)) > 0.005:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"account {account.name} holds {lines} register line(s) and a balance of "
                    f"{float(account.current_balance or 0):.2f} {account.currency} — its currency is not "
                    "restated; open an account in the other currency"
                ),
            )
    if updates.get("account_type"):
        require_type_option(db, actor.tenant_id, "fin_account_type", updates["account_type"])
    if "custom_fields" in updates:
        account.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(account, field, value)
    commit_or_conflict(db, "a fin account with that name already exists")
    db.refresh(account)
    return envelope(FinAccountRead.model_validate(account).model_dump(by_alias=True))


@router.delete("/fin-accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_fin_account(
    account_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    return archive_row(db, actor, FinAccount, account_id, permission="fin_account.manage")


# --- the register -----------------------------------------------------------


@router.get("/fin-account-transactions", response_model=FinAccountTransListEnvelope,
            response_model_exclude_unset=True)
def list_fin_account_transactions(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    fin_account_id: str | None = None,
    trans_type: str | None = None,
    payment_id: str | None = None,
    reference_no: str | None = None,
    unlinked: bool = False,
    include_archived_accounts: bool = False,
    date_from: Annotated[date | None, Query()] = None,
    date_to: Annotated[date | None, Query()] = None,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(FinAccountTrans, ranges=('created_at',), equals=('entity_id', 'entity_type')))] = None,
):
    _require_treasury(actor)
    stmt = (
        select(FinAccountTrans)
        .options(selectinload(FinAccountTrans.account))
        .where(FinAccountTrans.tenant_id == actor.tenant_id)
    )
    if fin_account_id is None and not include_archived_accounts:
        # an archived account's register is history: it answers only when
        # that account is named, or when history is asked for explicitly —
        # never inside "show me this month's lines" or the reconciliation queue
        stmt = stmt.where(FinAccountTrans.account.has(FinAccount.status == "active"))
    if unlinked:
        # the reconciliation queue, derived: no payment, no entity — nothing
        # of ours yet explains this bank fact. Rows whose TYPE is the
        # explanation stay out of it: a bank fee, interest, the opening, an
        # adjustment or a transfer between our own accounts is a fact about
        # the account, not a payment waiting to be found — there is no
        # document, and the bank is not a counterparty we pay.
        stmt = stmt.where(
            FinAccountTrans.payment_id.is_(None),
            FinAccountTrans.payment_reference_no.is_(None),
            FinAccountTrans.entity_id.is_(None),
            FinAccountTrans.trans_type.not_in(SELF_EXPLAINING_TYPES),
        )
    if date_from is not None:
        stmt = stmt.where(FinAccountTrans.trans_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(FinAccountTrans.trans_date <= date_to)
    return list_rows(
        db, stmt,
        filters={
            FinAccountTrans.fin_account_id: fin_account_id,
            FinAccountTrans.trans_type: trans_type,
            FinAccountTrans.payment_id: payment_id,
            FinAccountTrans.reference_no: reference_no,
        },
        keyword=keyword,
        keyword_columns=(
            FinAccountTrans.counterparty,
            FinAccountTrans.description,
            FinAccountTrans.reference_no,
            cast(FinAccountTrans.amount, String),
        ),
        order_by=(FinAccountTrans.trans_date.desc(), FinAccountTrans.created_at.desc(),
                  FinAccountTrans.id.desc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=FinAccountTransRead,
        extra=extra,
    )


@router.post("/fin-account-transactions", response_model=FinAccountTransEnvelope,
             response_model_exclude_unset=True, status_code=status.HTTP_201_CREATED)
def create_fin_account_trans(
    payload: CreateFinAccountTransRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    _require_treasury(actor)
    tenant_id = actor.tenant_id
    account = _require_active_account(db, tenant_id, payload.fin_account_id)
    if payload.trans_type == "opening":
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "`opening` is the account-create's first row — a later opening "
                "would rewrite history; corrections are counter-entries"
            ),
        )
    require_entity_uuid(payload.entity_id)
    _require_link_coherence(db, tenant_id, account, payload.payment_id, payload.amount,
                            gross_amount=payload.gross_amount)
    trans_type = _derived_type(payload.amount, payload.trans_type)
    sign_problem = _sign_error(payload.amount, trans_type)
    if sign_problem:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail=sign_problem)
    # The posting is INSIDE the try on purpose. `fin_account_trans_reference_uq`
    # is a partial unique index, so it fires on the flush that
    # post_fin_account_trans does — not on the commit. With only the commit
    # guarded, the except below never ran and a re-imported statement line came
    # back 500 instead of the 409 it plainly means to give (found live). SQLite
    # cannot build a `where reference_no is not null` index, which is why the
    # whole SQLite suite was blind to it; tests/postgres pins it now.
    try:
        trans = post_fin_account_trans(
            db, account=account,
            amount=payload.amount,
            trans_type=trans_type,
            trans_date=payload.trans_date,
            gross_amount=payload.gross_amount,
            fee_amount=payload.fee_amount,
            counterparty=payload.counterparty,
            description=payload.description,
            reference_no=payload.reference_no,
            payment_id=payload.payment_id,
            entity_type=payload.entity_type,
            entity_id=payload.entity_id,
            custom_fields=payload.custom_fields,
            created_by=attributed(actor, None),
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        # Zero amount, the gross/fee/net identity, the sign rules and the
        # trans_type vocabulary are all refused as 422 before we get here, so
        # the reference index is what is left — but only when a reference was
        # actually sent. Anything else is a defect worth seeing whole, not a
        # 409 blaming a field the caller never used.
        if payload.reference_no is None:
            raise
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"reference_no {payload.reference_no!r} already sits on this "
                "account's register — the same statement line is one row, ever"
            ),
        )
    db.refresh(trans)
    return envelope(FinAccountTransRead.model_validate(trans).model_dump(by_alias=True))


@router.patch("/fin-account-transactions/{trans_id}", response_model=FinAccountTransEnvelope,
              response_model_exclude_unset=True)
def link_fin_account_trans(
    trans_id: str,
    payload: LinkFinAccountTransRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """The bank facts are frozen; the LINKS are ours to set, correct and
    clear — the frozen-row-gains-a-name rule. Any bank-fact field in this
    PATCH is refused by the strict request model, which is the immutability
    teaching delivered as a 422 naming the field."""
    _require_treasury(actor)
    trans = get_scoped_or_404(db, FinAccountTrans, actor.tenant_id, trans_id)
    updates = payload.model_dump(exclude_unset=True)
    if "entity_id" in updates:
        require_entity_uuid(updates["entity_id"])
    if "payment_id" in updates and updates["payment_id"] is not None:
        _require_link_coherence(db, actor.tenant_id, trans.account, updates["payment_id"], float(trans.amount),
                                gross_amount=trans.gross_amount, line_id=trans.id)
    settled = None
    if updates.get("payment_reference_no") is not None:
        settled = _require_batch_coherence(
            db, actor.tenant_id, trans.account, updates["payment_reference_no"], float(trans.amount),
            line_id=trans.id,
        )
    if (updates.get("payment_id", trans.payment_id) is not None
            and updates.get("payment_reference_no", trans.payment_reference_no) is not None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="a line settles one payment or one batch, not both — clear the other link first",
        )
    for field, value in updates.items():
        setattr(trans, field, value)
    db.commit()
    db.refresh(trans)
    data = FinAccountTransRead.model_validate(trans).model_dump(by_alias=True)
    if settled is not None:
        data["payments_settled"], data["payments_total"] = settled
    return envelope(data)


@router.post("/fin-account-transactions/bulk")
def bulk_import_fin_account_trans(
    payload: BulkFinAccountTransImportRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Statement import, the master-data contract: dry_run runs the identical
    write path and rolls back; `reference_no` is the idempotence key — the
    same line re-imported reports `unchanged`, and the same reference with a
    DIFFERENT amount is an error row, because a bank that reuses line ids
    with new numbers is a question for a person, not a silent overwrite."""
    _require_treasury(actor)
    tenant_id = actor.tenant_id
    account = _require_active_account(db, tenant_id, payload.fin_account_id)

    # only the batch's own reference numbers can collide — one IN read, not
    # the account's whole register in memory for a fifty-line statement
    batch_refs = {row.reference_no for row in payload.rows if row.reference_no}
    existing_by_ref: dict[str, FinAccountTrans] = {
        t.reference_no: t
        for t in db.scalars(
            select(FinAccountTrans).where(
                FinAccountTrans.tenant_id == tenant_id,
                FinAccountTrans.fin_account_id == account.id,
                FinAccountTrans.reference_no.in_(batch_refs),
            )
        )
    } if batch_refs else {}
    seen_in_batch: set[str] = set()
    results: list[dict] = []
    created = unchanged = failed = 0
    aborted = False
    for index, row in enumerate(payload.rows):
        error: str | None = None
        trans_type = _derived_type(row.amount, row.trans_type)
        if row.trans_type == "opening":
            error = "`opening` belongs to account creation, not a statement"
        elif _sign_error(row.amount, trans_type):
            error = _sign_error(row.amount, trans_type)
        elif row.reference_no and row.reference_no in seen_in_batch:
            error = f"duplicate reference_no {row.reference_no!r} in this batch"
        elif row.reference_no and row.reference_no in existing_by_ref:
            prior = existing_by_ref[row.reference_no]
            if float(prior.amount) == row.amount:
                unchanged += 1
                results.append({"index": index, "reference_no": row.reference_no,
                                "outcome": "unchanged", "id": prior.id})
                continue
            error = (
                f"reference_no {row.reference_no!r} already on the register "
                f"with amount {float(prior.amount)} — a changed statement line "
                "is a person's question, never an overwrite"
            )
        if error is None:
            post_fin_account_trans(
                db, account=account,
                amount=row.amount,
                trans_type=trans_type,
                trans_date=row.trans_date,
                gross_amount=row.gross_amount,
                fee_amount=row.fee_amount,
                counterparty=row.counterparty,
                description=row.description,
                reference_no=row.reference_no,
                custom_fields=row.custom_fields,
                created_by=attributed(actor, None),
            )
            created += 1
            if row.reference_no:
                seen_in_batch.add(row.reference_no)
            results.append({"index": index, "reference_no": row.reference_no,
                            "outcome": "created"})
            continue
        failed += 1
        results.append({"index": index, "reference_no": row.reference_no,
                        "outcome": "error", "error": error})
        if payload.on_error == "abort":
            aborted = True
            break

    applied = not payload.dry_run and not aborted
    if applied:
        db.commit()
    else:
        db.rollback()
    return envelope({
        "dry_run": payload.dry_run,
        "applied": applied,
        "summary": {"total": len(payload.rows), "created": created,
                    "unchanged": unchanged, "failed": failed},
        "results": results,
    })
