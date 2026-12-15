"""Contracts: a natural-language file, and the clauses located inside it.

Deliberately not OFBiz's Agreement/AgreementItem/AgreementTerm. The
originals (PDF, scans, Word — any format) live in the attachment store
through ContractDocument links, each carrying the text an agent extracted
from that file with its own tools; ContractTerm rows point at the small
passages that answer the questions people actually ask, tagged by a
tenant-extensible term type and anchored to the file and page they came
from. "what is the payment schedule?" is one lookup by term type — the contract's own words,
verbatim, with the agent's reading beside them — never a re-read.

One functional grant, `contract.manage`, files, curates and advances (the
purchase-order shape: signing is a fact the desk records; review before
signing is the tenant's own todos and approval facts). It is scopable on
the contract's SIDE (`:purchase` / `:sales`) — the counterparty's, or the
one a snapshot-only contract states — and it
gates READS too: a contract carries the prices negotiated with a factory,
and belonging to the workspace does not entitle a credential to them.
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import String, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.common import (
    ListFilters,
    list_filters,
    ORDER_BY_DOC,
    PAGE_SIZE_DOC,
    allocate_number,
    apply_status_change,
    commit_or_conflict,
    DOCUMENT_FAMILIES,
    ensure_document_editable,
    envelope,
    get_active_document_or_404,
    get_scoped_or_404,
    list_rows,
    normalize_customer_context,
    normalize_vendor_context,
    register_attachment_source,
    requested_pagination,
    require_family_permission,
    require_machine_state,
    serve_document_attachment,
    rows_revision,
    save_rows,
)
from app.api.family_routes import Verb, register_document_verbs
from app.api.contract_sides import SIDES, of_live_contracts, restrict_to_sides, side_clause, sides_read
from app.api.parties import copy_parties, parties_of
from app.api.deps import Actor, get_actor, require_permission
from app.db.session import get_db
from app.models import (
    Attachment,
    Contract,
    ContractDocument,
    ContractItem,
    ContractTerm,
    Employee,
    Invoice,
    Opportunity,
    Payment,
    Product,
    PurchaseOrder,
    SalesOrder,
)
from app.schemas import (
    APIModel,
    ContractBase,
    ContractDocumentBase,
    ContractDocumentRead,
    ContractItemBase,
    ContractItemRead,
    ContractRead,
    ContractTermBase,
    ContractTermRead,
    Envelope,
    InlineContractDocument,
    InlineContractTerm,
    ListEnvelope,
    partial_model,
    RequestModel,
    SaveContractItemRow,
    SavedLinesEnvelope,
)
from pydantic import Field, model_validator
from typing import Any
from app.services.state_machines import counted_states, editable_states, get_builtin_machine, validate_status_filter
from app.services.type_options import require_type_option


# Request and response models of this router (docs/development/router-local-models.md).
class CreateContractRequest(ContractBase):
    title: str = Field(min_length=1, max_length=200)
    contract_no: str | None = Field(default=None, max_length=64)
    items: list[ContractItemBase] = Field(default_factory=list, max_length=500)
    # the file(s) the contract IS, and the clauses located inside them — filed
    # with the contract (gap 7). An inline term names its document by
    # `document_index` into this request's `documents`, since no ids exist yet.
    documents: list["InlineContractDocument"] = Field(default_factory=list, max_length=100)
    terms: list["InlineContractTerm"] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def _has_a_counterparty(self) -> "CreateContractRequest":
        if not self.vendor_id and not self.customer_id:
            if not (self.counterparty_name_snapshot or "").strip():
                raise ValueError(
                    "a contract names its counterparty — a vendor, a customer, or at least "
                    "a name snapshot for one not yet in master data"
                )
            if self.side is None:
                raise ValueError(
                    "a contract naming its counterparty only by snapshot states its side — "
                    "\"purchase\" (we buy) or \"sales\" (we sell)"
                )
        return self


class UpdateContractRequest(partial_model("UpdateContractRequestFields", ContractBase)):
    # vendor/customer/side are the contract's identity: settable only while
    # it names no counterparty yet — linking the vendor a snapshot already
    # described, or correcting the side such a contract was filed on. Once
    # one is linked, a contract for another party is another contract
    title: str | None = Field(default=None, min_length=1, max_length=200)


class CreateContractItemRequest(ContractItemBase):
    contract_id: str


class SaveContractLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveContractItemRow] = Field(max_length=500)


UpdateContractItemRequest = partial_model("UpdateContractItemRequest", ContractItemBase)


class CreateContractDocumentRequest(ContractDocumentBase):
    contract_id: str
    attachment_id: str


UpdateContractDocumentRequest = partial_model("UpdateContractDocumentRequest", ContractDocumentBase)


class CreateContractTermRequest(ContractTermBase):
    contract_id: str


UpdateContractTermRequest = partial_model("UpdateContractTermRequest", ContractTermBase)


ContractListEnvelope = ListEnvelope[ContractRead]


ContractEnvelope = Envelope[ContractRead]


ContractItemListEnvelope = ListEnvelope[ContractItemRead]


ContractItemEnvelope = Envelope[ContractItemRead]


ContractDocumentListEnvelope = ListEnvelope[ContractDocumentRead]


ContractDocumentEnvelope = Envelope[ContractDocumentRead]


ContractTermListEnvelope = ListEnvelope[ContractTermRead]


ContractTermEnvelope = Envelope[ContractTermRead]


class ContractExecutionRead(APIModel):
    """What has happened under the contract, derived on every call: orders
    placed against it, invoices billed, payments moved — never a stored
    progress figure. Counted: orders from confirmation on, invoices from
    issue on, payments that are paid; nothing voided or cancelled. The
    figures are in the contract's `currency`; documents in any other
    currency are summed apart in `other_currencies`, never added in."""

    contract_id: str
    side: str
    currency: str
    contracted_amount: float | None = None
    orders: int
    ordered_amount: float
    invoices: int
    invoiced_amount: float
    payments: int
    paid_amount: float
    # {currency, orders, ordered_amount, invoices, invoiced_amount, payments,
    # paid_amount} for each currency other than the contract's
    other_currencies: list[dict[str, Any]] = Field(default_factory=list)
    # by product: contracted vs ordered quantity, for the lines that name one
    lines: list[dict[str, Any]]


ContractExecutionEnvelope = Envelope[ContractExecutionRead]


router = APIRouter()

# the contract's originals are its attachments, reachable through it
register_attachment_source(Contract, ContractDocument, "contract_id")

def _require_reader(actor: Actor) -> list[str]:
    """Reads are gated by the filing capability in ANY scope — the list
    itself then shows only the side(s) the credential holds."""
    visible = sides_read(actor)
    if not visible:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "contracts are read by the desk that files them — requires "
                "contract.manage (any scope); ask that desk for the clause you need"
            ),
        )
    return visible


def _agreement_frozen(db: Session, contract: Contract) -> bool:
    """Past the machine's editable states — signed, in force, ended. The
    gate the agreement's own fields and lines already obey; it also holds
    the clauses' quoted words and the originals (review 2026-10-24,
    finding 3)."""
    machine = get_builtin_machine(db, contract.tenant_id, "contract")
    return contract.status not in editable_states(machine, "contract")


def _require_contract_access(db: Session, actor: Actor, contract_id: str) -> Contract:
    """Reads and writes are gated alike — by the contract's own side."""
    contract = get_active_document_or_404(db, Contract, actor.tenant_id, contract_id)
    require_family_permission(actor, DOCUMENT_FAMILIES[Contract], contract)
    return contract


CONTRACT_ROWS = (ContractItem, "contract_id", ContractItemRead)


def _contract_read(db: Session, tenant_id: str, contract: Contract, *, full: bool) -> dict:
    data = ContractRead.model_validate(contract).model_dump(by_alias=True)
    if not full:
        return data
    data["revision"] = rows_revision(db, contract, ContractRead, {"items": CONTRACT_ROWS})
    data["items"] = [
        ContractItemRead.model_validate(row).model_dump(by_alias=True)
        for row in db.scalars(
            select(ContractItem)
            .options(selectinload(ContractItem.product))
            .where(ContractItem.tenant_id == tenant_id, ContractItem.contract_id == contract.id)
            .order_by(ContractItem.line_no.asc(), ContractItem.created_at.asc())
        )
    ]
    data["documents"] = [
        _contract_document_read(row, with_text=False)
        for row in db.scalars(
            select(ContractDocument)
            .where(ContractDocument.tenant_id == tenant_id, ContractDocument.contract_id == contract.id)
            .order_by(
                ContractDocument.sort_order.asc().nulls_last(),
                ContractDocument.page_no.asc().nulls_last(),
                ContractDocument.created_at.asc(),
            )
        )
    ]
    grouped: dict[str, list[dict]] = {}
    for row in db.scalars(
        select(ContractTerm)
        .where(ContractTerm.tenant_id == tenant_id, ContractTerm.contract_id == contract.id)
        .order_by(ContractTerm.sort_order.asc().nulls_last(), ContractTerm.created_at.asc())
    ):
        grouped.setdefault(row.term_type, []).append(
            ContractTermRead.model_validate(row).model_dump(by_alias=True)
        )
    data["terms_by_type"] = grouped
    data["parties"] = [row.model_dump(by_alias=True) for row in parties_of(db, tenant_id, "contract", contract.id, contract.customer_id)]
    return data


def _contract_document_read(row: ContractDocument, *, with_text: bool) -> dict:
    data = ContractDocumentRead.model_validate(row).model_dump(by_alias=True)
    data["has_text"] = bool(row.extracted_text)
    if not with_text:
        data.pop("extracted_text", None)
    return data


# --- contracts ----------------------------------------------------------------


@router.get("/contracts", response_model=ContractListEnvelope, response_model_exclude_unset=True)
def list_contracts(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    side: str | None = None,
    contract_type: str | None = None,
    vendor_id: str | None = None,
    customer_id: str | None = None,
    parent_contract_id: str | None = None,
    opportunity_id: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    include_deleted: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(Contract, ranges=('created_at', 'effective_from', 'effective_to', 'signed_at', 'signed_date'), equals=('currency', 'employee_id')))] = None,
):
    visible = _require_reader(actor)
    tenant_id = actor.tenant_id
    validate_status_filter(db, tenant_id, "contract", status_filter)
    stmt = select(Contract).where(Contract.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(Contract.deleted_at.is_(None))
    stmt = restrict_to_sides(stmt, visible)
    if side in SIDES:
        stmt = stmt.where(side_clause(side))
    return list_rows(
        db, stmt,
        filters={
            Contract.contract_type: contract_type,
            Contract.vendor_id: vendor_id,
            Contract.customer_id: customer_id,
            Contract.parent_contract_id: parent_contract_id,
            Contract.opportunity_id: opportunity_id,
            Contract.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(
            cast(Contract.id, String), Contract.contract_no, Contract.title,
            Contract.counterparty_name_snapshot, Contract.summary, Contract.remarks,
        ),
        order_by=(Contract.created_at.desc(), Contract.id.desc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=ContractRead,
        extra=extra,
    )


def side_of(vendor_id: str | None, customer_id: str | None, stated: str | None) -> str:
    """A vendor is the purchase side, a customer the sales side; with
    neither, the side the request states (the schema requires one)."""
    if vendor_id:
        return "purchase"
    if customer_id:
        return "sales"
    return stated


def _resolve_counterparty(db: Session, tenant_id: str, payload) -> tuple[str | None, str | None, str | None]:
    """The side's master-data pointer, checked and backfilling the snapshot."""
    snapshot = payload.counterparty_name_snapshot
    if payload.vendor_id:
        vendor_id, snapshot = normalize_vendor_context(db, tenant_id, payload.vendor_id, snapshot)
        return vendor_id, None, snapshot
    customer_id, snapshot = normalize_customer_context(db, tenant_id, payload.customer_id, snapshot)
    return None, customer_id, snapshot


def build_contract_item(db: Session, tenant_id: str, contract: Contract, line, *, index: int | None = None) -> ContractItem:
    """One validated contract line, inline or standalone — one constructor
    (gap 4)."""
    if line.product_id:
        get_scoped_or_404(db, Product, tenant_id, line.product_id)
    item = ContractItem(
        tenant_id=tenant_id, contract_id=contract.id,
        line_no=line.line_no if line.line_no is not None else index,
        product_id=line.product_id, description=line.description,
        quantity=line.quantity, unit=line.unit, unit_price=line.unit_price,
        currency=line.currency, delivery_note=line.delivery_note,
        metadata_jsonb=line.metadata,
    )
    db.add(item)
    return item


def build_contract_document(db: Session, tenant_id: str, contract: Contract, row) -> ContractDocument:
    require_type_option(db, tenant_id, "contract_document_type", row.document_type)
    # any format: the store neither reads nor judges bytes, and a contract
    # arrives as a PDF, a folder of scanned pages, a Word file alike
    get_scoped_or_404(db, Attachment, tenant_id, row.attachment_id)
    document = ContractDocument(
        tenant_id=tenant_id, contract_id=contract.id, attachment_id=row.attachment_id,
        document_type=row.document_type, sort_order=row.sort_order,
        page_no=row.page_no, caption=row.caption,
        extracted_text=row.extracted_text, metadata_jsonb=row.metadata,
    )
    db.add(document)
    return document


def build_contract_term(db: Session, tenant_id: str, contract: Contract, row, document_id: str | None) -> ContractTerm:
    require_type_option(db, tenant_id, "contract_term_type", row.term_type)
    _require_term_document(db, tenant_id, contract.id, document_id)
    term = ContractTerm(
        tenant_id=tenant_id, contract_id=contract.id, term_type=row.term_type,
        clause_ref=row.clause_ref, title=row.title, content=row.content,
        summary=row.summary, document_id=document_id, page_no=row.page_no,
        sort_order=row.sort_order, metadata_jsonb=row.metadata,
    )
    db.add(term)
    return term


@router.post("/contracts", response_model=ContractEnvelope, response_model_exclude_unset=True,
             status_code=status.HTTP_201_CREATED)
def create_contract(
    payload: CreateContractRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    tenant_id = actor.tenant_id
    side = side_of(payload.vendor_id, payload.customer_id, payload.side)
    require_permission(actor, "contract.manage", side)
    require_type_option(db, tenant_id, "contract_type", payload.contract_type)
    vendor_id, customer_id, snapshot = _resolve_counterparty(db, tenant_id, payload)
    if payload.employee_id:
        get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    if payload.parent_contract_id:
        _require_parent(db, tenant_id, side, payload.parent_contract_id)
    if payload.opportunity_id:
        get_active_document_or_404(db, Opportunity, tenant_id, payload.opportunity_id)
    if payload.upstream and payload.upstream.attachment_id:
        get_scoped_or_404(db, Attachment, tenant_id, payload.upstream.attachment_id)
    initial_status = require_machine_state(db, actor, Contract, payload.status)
    contract_no = payload.contract_no or allocate_number(db, Contract, tenant_id)
    contract = Contract(
        tenant_id=tenant_id,
        contract_no=contract_no,
        title=payload.title,
        contract_type=payload.contract_type,
        vendor_id=vendor_id,
        customer_id=customer_id,
        side=side,
        counterparty_name_snapshot=snapshot,
        total_amount=payload.total_amount,
        currency=payload.currency,
        signed_date=payload.signed_date,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        our_signatory=payload.our_signatory,
        counterparty_signatory=payload.counterparty_signatory,
        employee_id=payload.employee_id,
        parent_contract_id=payload.parent_contract_id,
        opportunity_id=payload.opportunity_id,
        upstream_jsonb=payload.upstream.model_dump(mode="json") if payload.upstream else None,
        summary=payload.summary,
        status=initial_status,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    if initial_status == "signed":
        contract.signed_at = datetime.now(timezone.utc)
    db.add(contract)
    try:
        db.flush()
        if payload.opportunity_id:
            # the deal's parties ride into the agreement that closes it
            copy_parties(db, tenant_id, "opportunity", payload.opportunity_id, "contract", contract.id)
        for index, line in enumerate(payload.items, start=1):
            build_contract_item(db, tenant_id, contract, line, index=index)
        documents = [build_contract_document(db, tenant_id, contract, row) for row in payload.documents]
        db.flush()
        for index, row in enumerate(payload.terms):
            document_id = None
            if row.document_index is not None:
                if row.document_index >= len(documents):
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                        detail=f"terms[{index}].document_index {row.document_index} names no document of this request ({len(documents)} documents)",
                    )
                document_id = documents[row.document_index].id
            elif row.document_id is not None:
                # no document exists before the contract does; a term filed
                # with the contract points at a document filed with it
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=f"terms[{index}].document_id names a document that cannot exist yet — use document_index",
                )
            build_contract_term(db, tenant_id, contract, row, document_id)
        if validate_only:
            db.flush()
            data = _contract_read(db, tenant_id, contract, full=True)
            db.rollback()
            return {"data": data, "meta": {"validate_only": True, "written": False}}
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"contract_no {contract_no!r} already exists",
        )
    db.refresh(contract)
    return envelope(_contract_read(db, tenant_id, contract, full=True))


@router.get("/contracts/{contract_id}", response_model=ContractEnvelope,
            response_model_exclude_unset=True)
def get_contract(
    contract_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    contract = _require_contract_access(db, actor, contract_id)
    return envelope(_contract_read(db, actor.tenant_id, contract, full=True))


def _require_parent(db: Session, tenant_id: str, side: str, parent_id: str, child_id: str | None = None) -> Contract:
    """A supplement or renewal points at a live contract on its own side,
    and the chain of parents ends: no contract supplements itself, however
    many steps away (review 2026-10-24, finding 6)."""
    parent = get_active_document_or_404(db, Contract, tenant_id, parent_id)
    if parent.side != side:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"contract {parent_id} is a {parent.side} contract — a {side} contract supplements one of its own side",
        )
    seen: set[str] = set()
    current: Contract | None = parent
    while current is not None and current.id not in seen:
        if current.id == child_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="a contract cannot supplement itself, directly or through its supplements",
            )
        seen.add(current.id)
        current = db.get(Contract, current.parent_contract_id) if current.parent_contract_id else None
    return parent


def _identify_counterparty(db: Session, actor: Actor, contract: Contract, updates: dict) -> None:
    """`vendor_id` / `customer_id` / `side` on a PATCH: settable only while
    the contract names no counterparty, and at any state — linking the
    vendor a snapshot already described, once it is in master data, or
    correcting a snapshot-only contract filed on the wrong side, changes
    who the contract IS for no one. A move across sides needs that side's
    grant too: the contract is leaving one desk for the other (review
    2026-10-24, finding 1). Pops the three keys from `updates`."""
    stated = {key: updates.pop(key) for key in ("vendor_id", "customer_id", "side") if key in updates}
    if not stated:
        return
    if contract.vendor_id or contract.customer_id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "this contract already names its counterparty — a contract for another "
                "party is another contract"
            ),
        )
    vendor_id, customer_id = stated.get("vendor_id"), stated.get("customer_id")
    side = side_of(vendor_id, customer_id, stated.get("side") or contract.side)
    if side != contract.side:
        require_permission(actor, "contract.manage", side)
        executing = [
            model.__tablename__ for model in (PurchaseOrder, SalesOrder, Invoice, Payment)
            if db.scalar(select(model.id).where(
                model.tenant_id == actor.tenant_id, model.contract_id == contract.id).limit(1))
        ]
        if contract.parent_contract_id or db.scalar(select(Contract.id).where(
                Contract.tenant_id == actor.tenant_id, Contract.parent_contract_id == contract.id).limit(1)):
            # a supplement and its parent sit on one side (finding 6)
            executing.append("supplement links")
        if executing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"{', '.join(executing)} already execute this contract on the {contract.side} side — "
                    "point them elsewhere before moving it"
                ),
            )
    if vendor_id:
        contract.vendor_id, contract.counterparty_name_snapshot = normalize_vendor_context(
            db, actor.tenant_id, vendor_id, contract.counterparty_name_snapshot)
    elif customer_id:
        contract.customer_id, contract.counterparty_name_snapshot = normalize_customer_context(
            db, actor.tenant_id, customer_id, contract.counterparty_name_snapshot)
    contract.side = side


@router.patch("/contracts/{contract_id}", response_model=ContractEnvelope,
              response_model_exclude_unset=True)
def update_contract(
    contract_id: str,
    payload: UpdateContractRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    contract = _require_contract_access(db, actor, contract_id)
    updates = payload.model_dump(exclude_unset=True)
    status_change = updates.pop("status", None)
    _identify_counterparty(db, actor, contract, updates)
    if "contract_type" in updates:
        require_type_option(db, tenant_id, "contract_type", updates["contract_type"])
    if updates.get("employee_id"):
        get_scoped_or_404(db, Employee, tenant_id, updates["employee_id"])
    if updates.get("parent_contract_id"):
        _require_parent(db, tenant_id, contract.side, updates["parent_contract_id"], contract.id)
    # judged on the merged row, not the request alone (review 2026-10-24,
    # finding 5 — the R13/F08 pattern)
    effective_from = updates.get("effective_from", contract.effective_from)
    effective_to = updates.get("effective_to", contract.effective_to)
    if effective_from is not None and effective_to is not None and effective_to < effective_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"effective_to {effective_to} must not precede effective_from {effective_from}",
        )
    if updates.get("opportunity_id"):
        get_active_document_or_404(db, Opportunity, tenant_id, updates["opportunity_id"])
    if "upstream" in updates:
        upstream = updates.pop("upstream")
        if upstream and upstream.get("attachment_id"):
            get_scoped_or_404(db, Attachment, tenant_id, upstream["attachment_id"])
        contract.upstream_jsonb = (
            payload.upstream.model_dump(mode="json") if payload.upstream is not None else None
        )
    # summary/remarks/custom_fields are the desk's notes and move at any
    # state; the AGREEMENT's own fields obey the machine's editable states;
    # the upstream reference and the deal link are notes too
    notes = {"summary", "remarks", "custom_fields", "employee_id", "opportunity_id"}
    if any(field not in notes for field in updates):
        ensure_document_editable(db, contract)
    if status_change is not None and status_change != contract.status:
        apply_status_change(db, actor, contract, status_change)
        contract.status = status_change
        if status_change == "signed" and contract.signed_at is None:
            contract.signed_at = datetime.now(timezone.utc)
    if "custom_fields" in updates:
        contract.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(contract, field, value)
    db.commit()
    db.refresh(contract)
    return envelope(_contract_read(db, tenant_id, contract, full=False))


register_document_verbs(router, Contract, path="/contracts", id_param="contract_id", delete=Verb(), restore=Verb())


@router.get("/contracts/{contract_id}/attachments/{attachment_id}/content")
def get_contract_attachment(
    contract_id: str,
    attachment_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """An original's bytes, reached through the contract that carries it,
    by the desk that may read the contract."""
    contract = _require_contract_access(db, actor, contract_id)
    return serve_document_attachment(db, actor.tenant_id, contract, attachment_id)


@router.get("/contracts/{contract_id}/execution", response_model=ContractExecutionEnvelope,
            response_model_exclude_unset=True)
def contract_execution(
    contract_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """What has happened under the contract — orders placed, invoices
    billed, payments moved, contracted vs ordered quantity by product —
    derived from the documents that point at it, stored nowhere. Only what
    happened counts (see `counted_states` in app/services/state_machines.py), and money is summed per
    currency: the contract's own currency in the top-level figures, any
    other in `other_currencies`, never added together."""
    tenant_id = actor.tenant_id
    contract = _require_contract_access(db, actor, contract_id)
    order_model = PurchaseOrder if contract.side == "purchase" else SalesOrder

    def counted(model, object_type: str) -> list:
        return list(db.scalars(select(model).where(
            model.tenant_id == tenant_id, model.contract_id == contract.id,
            model.deleted_at.is_(None),
            model.status.in_(counted_states(db, tenant_id, object_type)),
        )))

    orders = counted(order_model, "purchase_order" if contract.side == "purchase" else "sales_order")
    invoices = counted(Invoice, "invoice")
    payments = counted(Payment, "payment")

    by_currency: dict[str, dict] = {}

    def add(currency: str | None, count_key: str, amount_key: str, amount) -> None:
        bucket = by_currency.setdefault(currency or contract.currency, {
            "orders": 0, "ordered_amount": Decimal(0), "invoices": 0, "invoiced_amount": Decimal(0),
            "payments": 0, "paid_amount": Decimal(0)})
        bucket[count_key] += 1
        bucket[amount_key] += Decimal(str(amount or 0))

    for order in orders:
        add(order.currency, "orders", "ordered_amount", order.total_amount)
    for invoice in invoices:
        add(invoice.currency, "invoices", "invoiced_amount", invoice.total_amount)
    for payment in payments:
        add(payment.currency, "payments", "paid_amount", payment.amount)

    def figures(bucket: dict) -> dict:
        return {key: float(round(value, 2)) if isinstance(value, Decimal) else value
                for key, value in bucket.items()}

    own = figures(by_currency.pop(contract.currency, {
        "orders": 0, "ordered_amount": Decimal(0), "invoices": 0, "invoiced_amount": Decimal(0),
        "payments": 0, "paid_amount": Decimal(0)}))

    ordered_by_product: dict[str, Decimal] = {}
    if orders:
        # the lines table and its parent column, taken from the family's
        # own relationship so a renamed FK cannot strand this read
        relationship = order_model.__mapper__.relationships["items"]
        item_model = relationship.mapper.class_
        parent_col = next(iter(relationship.remote_side))
        for product_id, total in db.execute(
            select(item_model.product_id, func.sum(item_model.quantity)).where(
                item_model.tenant_id == tenant_id,
                parent_col.in_([o.id for o in orders]),
                item_model.deleted_at.is_(None),
                item_model.product_id.is_not(None),
            ).group_by(item_model.product_id)
        ).all():
            ordered_by_product[product_id] = Decimal(str(total or 0))
    # one row per product: two contract lines for the same valve are one
    # contracted quantity against one ordered quantity
    contracted: dict[str, dict] = {}
    for item in db.scalars(
        select(ContractItem).options(selectinload(ContractItem.product)).where(
            ContractItem.tenant_id == tenant_id, ContractItem.contract_id == contract.id,
            ContractItem.product_id.is_not(None),
        ).order_by(ContractItem.line_no.asc(), ContractItem.created_at.asc())
    ):
        row = contracted.setdefault(item.product_id, {
            "product_id": item.product_id, "product_name": item.product_name, "contracted_quantity": None})
        if item.quantity is not None:
            row["contracted_quantity"] = (row["contracted_quantity"] or Decimal(0)) + Decimal(str(item.quantity))
    lines = [
        {**row,
         "contracted_quantity": float(row["contracted_quantity"]) if row["contracted_quantity"] is not None else None,
         "ordered_quantity": float(ordered_by_product.get(product_id, Decimal(0)))}
        for product_id, row in contracted.items()
    ]
    return envelope(ContractExecutionRead(
        contract_id=contract.id,
        side=contract.side,
        currency=contract.currency,
        contracted_amount=float(contract.total_amount) if contract.total_amount is not None else None,
        **own,
        other_currencies=[{"currency": currency, **figures(bucket)} for currency, bucket in sorted(by_currency.items())],
        lines=lines,
    ).model_dump(by_alias=True))


# --- lines --------------------------------------------------------------------


@router.get("/contract-items", response_model=ContractItemListEnvelope,
            response_model_exclude_unset=True)
def list_contract_items(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    contract_id: str | None = None,
    product_id: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(ContractItem, ranges=('created_at',), equals=('currency',)))] = None,
):
    visible = _require_reader(actor)
    if contract_id:
        _require_contract_access(db, actor, contract_id)
    stmt = select(ContractItem).options(selectinload(ContractItem.product)).where(ContractItem.tenant_id == actor.tenant_id)
    stmt = of_live_contracts(restrict_to_sides(stmt, visible, through=ContractItem.contract_id), ContractItem.contract_id)
    return list_rows(
        db, stmt,
        filters={ContractItem.contract_id: contract_id, ContractItem.product_id: product_id},
        order_by=(ContractItem.line_no.asc(), ContractItem.created_at.asc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=ContractItemRead,
        extra=extra,
    )


@router.post("/contract-items", response_model=ContractItemEnvelope,
             response_model_exclude_unset=True, status_code=status.HTTP_201_CREATED)
def create_contract_item(
    payload: CreateContractItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    contract = _require_contract_access(db, actor, payload.contract_id)
    ensure_document_editable(db, contract)
    item = build_contract_item(db, tenant_id, contract, payload)
    db.commit()
    db.refresh(item)
    return envelope(ContractItemRead.model_validate(item).model_dump(by_alias=True))


@router.post("/contracts/{contract_id}/save", response_model=SavedLinesEnvelope, response_model_exclude_unset=True)
def save_contract_lines(
    contract_id: str,
    payload: SaveContractLinesRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    """What was agreed — the contract's lines — restated in one act, as a
    diff under the contract's `revision`. Documents and located terms keep
    their own routes: a scan is uploaded once, not restated."""
    tenant_id = actor.tenant_id
    contract = _require_contract_access(db, actor, contract_id)
    ensure_document_editable(db, contract)

    def update(item: ContractItem, changed: dict) -> None:
        if changed.get("product_id"):
            get_scoped_or_404(db, Product, tenant_id, changed["product_id"])
        if "metadata" in changed:
            item.metadata_jsonb = changed.pop("metadata")
        for field_name, value in changed.items():
            setattr(item, field_name, value)

    return save_rows(
        db, actor, document=contract, parent_model=Contract, header_read=ContractRead, spec=CONTRACT_ROWS,
        payload=payload, build=lambda row: build_contract_item(db, tenant_id, contract, row),
        update=update, remove=db.delete, new_model=ContractItemBase, update_model=UpdateContractItemRequest, validate_only=validate_only,
    )


@router.patch("/contract-items/{item_id}", response_model=ContractItemEnvelope,
              response_model_exclude_unset=True)
def update_contract_item(
    item_id: str,
    payload: UpdateContractItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    item = get_scoped_or_404(db, ContractItem, tenant_id, item_id)
    contract = _require_contract_access(db, actor, item.contract_id)
    ensure_document_editable(db, contract)
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("product_id"):
        get_scoped_or_404(db, Product, tenant_id, updates["product_id"])
    if "metadata" in updates:
        item.metadata_jsonb = updates.pop("metadata")
    for field, value in updates.items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return envelope(ContractItemRead.model_validate(item).model_dump(by_alias=True))


@router.delete("/contract-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contract_item(
    item_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    item = get_scoped_or_404(db, ContractItem, actor.tenant_id, item_id)
    contract = _require_contract_access(db, actor, item.contract_id)
    ensure_document_editable(db, contract)
    db.delete(item)
    db.commit()
    return None


# --- originals ----------------------------------------------------------------


@router.get("/contract-documents", response_model=ContractDocumentListEnvelope,
            response_model_exclude_unset=True)
def list_contract_documents(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    contract_id: str | None = None,
    document_type: str | None = None,
    # searches the extracted text — "search the document file", as opposed to the terms'
    # "find the specific clause"; rows come back with their text when a keyword is given
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(ContractDocument, ranges=('created_at',), equals=('attachment_id',)))] = None,
):
    visible = _require_reader(actor)
    if contract_id:
        _require_contract_access(db, actor, contract_id)
    stmt = select(ContractDocument).where(ContractDocument.tenant_id == actor.tenant_id)
    stmt = of_live_contracts(restrict_to_sides(stmt, visible, through=ContractDocument.contract_id), ContractDocument.contract_id)
    with_text = bool(keyword)
    return list_rows(
        db, stmt,
        filters={ContractDocument.contract_id: contract_id, ContractDocument.document_type: document_type},
        keyword=keyword,
        keyword_columns=(ContractDocument.extracted_text, ContractDocument.caption),
        order_by=(
            ContractDocument.contract_id.asc(),
            ContractDocument.sort_order.asc().nulls_last(),
            ContractDocument.page_no.asc().nulls_last(),
            ContractDocument.created_at.asc(),
        ),
        pagination=requested_pagination(page, size),
        sort=order_by,
        render=lambda rows: [_contract_document_read(row, with_text=with_text) for row in rows],
        extra=extra,
    )


@router.post("/contract-documents", response_model=ContractDocumentEnvelope,
             response_model_exclude_unset=True, status_code=status.HTTP_201_CREATED)
def create_contract_document(
    payload: CreateContractDocumentRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    contract = _require_contract_access(db, actor, payload.contract_id)
    row = build_contract_document(db, tenant_id, contract, payload)
    commit_or_conflict(db, "this file is already on this contract — PATCH that row")
    db.refresh(row)
    return envelope(_contract_document_read(row, with_text=True))


@router.get("/contract-documents/{document_id}", response_model=ContractDocumentEnvelope,
            response_model_exclude_unset=True)
def get_contract_document(
    document_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    row = get_scoped_or_404(db, ContractDocument, actor.tenant_id, document_id)
    _require_contract_access(db, actor, row.contract_id)
    return envelope(_contract_document_read(row, with_text=True))


@router.patch("/contract-documents/{document_id}", response_model=ContractDocumentEnvelope,
              response_model_exclude_unset=True)
def update_contract_document(
    document_id: str,
    payload: UpdateContractDocumentRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    row = get_scoped_or_404(db, ContractDocument, tenant_id, document_id)
    _require_contract_access(db, actor, row.contract_id)
    updates = payload.model_dump(exclude_unset=True)
    if "document_type" in updates:
        require_type_option(db, tenant_id, "contract_document_type", updates["document_type"])
    if "metadata" in updates:
        row.metadata_jsonb = updates.pop("metadata")
    for field, value in updates.items():
        setattr(row, field, value)
    db.commit()
    db.refresh(row)
    return envelope(_contract_document_read(row, with_text=True))


@router.delete("/contract-documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contract_document(
    document_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Removes the LINK; the attachment store keeps the bytes. Terms that
    pointed at this file keep their words and lose only their page."""
    row = get_scoped_or_404(db, ContractDocument, actor.tenant_id, document_id)
    contract = _require_contract_access(db, actor, row.contract_id)
    if row.document_type != "draft" and _agreement_frozen(db, contract):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"contract is {contract.status}: its originals stay linked — a wrongly filed file is "
                "retyped (document_type), and a negotiation draft (document_type draft) may be unlinked"
            ),
        )
    for term in db.scalars(
        select(ContractTerm).where(
            ContractTerm.tenant_id == actor.tenant_id, ContractTerm.document_id == row.id
        )
    ):
        term.document_id = None
    db.delete(row)
    db.commit()
    return None


# --- located clauses ---------------------------------------------------------


@router.get("/contract-terms", response_model=ContractTermListEnvelope,
            response_model_exclude_unset=True)
def list_contract_terms(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    contract_id: str | None = None,
    # THE question: "what is the payment schedule?" is term_type=payment_terms on one contract
    term_type: str | None = None,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(ContractTerm, ranges=('created_at',), equals=('document_id',)))] = None,
):
    visible = _require_reader(actor)
    if contract_id:
        _require_contract_access(db, actor, contract_id)
    stmt = select(ContractTerm).where(ContractTerm.tenant_id == actor.tenant_id)
    stmt = of_live_contracts(restrict_to_sides(stmt, visible, through=ContractTerm.contract_id), ContractTerm.contract_id)
    return list_rows(
        db, stmt,
        filters={ContractTerm.contract_id: contract_id, ContractTerm.term_type: term_type},
        keyword=keyword,
        keyword_columns=(ContractTerm.content, ContractTerm.summary, ContractTerm.title,
                         ContractTerm.clause_ref),
        order_by=(
            ContractTerm.contract_id.asc(),
            ContractTerm.sort_order.asc().nulls_last(),
            ContractTerm.created_at.asc(),
        ),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=ContractTermRead,
        extra=extra,
    )


def _require_term_document(db: Session, tenant_id: str, contract_id: str, document_id: str | None) -> None:
    if document_id is None:
        return
    document = get_scoped_or_404(db, ContractDocument, tenant_id, document_id)
    if document.contract_id != contract_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"document {document_id} belongs to contract {document.contract_id}, not this one",
        )


@router.post("/contract-terms", response_model=ContractTermEnvelope,
             response_model_exclude_unset=True, status_code=status.HTTP_201_CREATED)
def create_contract_term(
    payload: CreateContractTermRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    contract = _require_contract_access(db, actor, payload.contract_id)
    term = build_contract_term(db, tenant_id, contract, payload, payload.document_id)
    db.commit()
    db.refresh(term)
    return envelope(ContractTermRead.model_validate(term).model_dump(by_alias=True))


@router.patch("/contract-terms/{term_id}", response_model=ContractTermEnvelope,
              response_model_exclude_unset=True)
def update_contract_term(
    term_id: str,
    payload: UpdateContractTermRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    term = get_scoped_or_404(db, ContractTerm, tenant_id, term_id)
    contract = _require_contract_access(db, actor, term.contract_id)
    updates = payload.model_dump(exclude_unset=True)
    if "content" in updates and updates["content"] != term.content and _agreement_frozen(db, contract):
        # the reading (summary), the type and the place stay writable; a
        # quote that was wrong is deleted and the right one filed — two
        # acts in the trail, not one silent rewrite of what was signed
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"contract is {contract.status}: a clause's content is the signed words — correct the "
                "reading in summary, or delete this term and file the passage as the original says it"
            ),
        )
    if "term_type" in updates:
        require_type_option(db, tenant_id, "contract_term_type", updates["term_type"])
    if "document_id" in updates:
        _require_term_document(db, tenant_id, term.contract_id, updates["document_id"])
    if "metadata" in updates:
        term.metadata_jsonb = updates.pop("metadata")
    for field, value in updates.items():
        setattr(term, field, value)
    db.commit()
    db.refresh(term)
    return envelope(ContractTermRead.model_validate(term).model_dump(by_alias=True))


@router.delete("/contract-terms/{term_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_contract_term(
    term_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    term = get_scoped_or_404(db, ContractTerm, actor.tenant_id, term_id)
    _require_contract_access(db, actor, term.contract_id)
    db.delete(term)
    db.commit()
    return None
