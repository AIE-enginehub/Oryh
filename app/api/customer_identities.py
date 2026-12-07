"""Multi-source customer identities and evidenced, revocable cross-source links.

Preserves independent CRM, Weimob, Bojun (or any external source) member
identities without destructive merging. Cross-source links carry explicit
evidence, confidence, optional validity windows, and auditable revocation;
graph resolution traverses only currently effective active links.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.common import commit_or_conflict, envelope, get_scoped_or_404
from app.api.deps import Actor, attributed, get_actor, require_permission
from app.api.visibility import visible_clause
from app.db.session import get_db
from app.models import Customer, CustomerIdentity, CustomerIdentityLink, SalesOrder, new_id
from app.schemas import APIModel, Envelope, ListEnvelope, RequestModel
from app.services.audit import record_audit

router = APIRouter()

IdentityStatus = Literal["active", "archived"]
IdentityLinkStatus = Literal["active", "revoked", "expired"]


# --- Schemas -----------------------------------------------------------------


class CustomerIdentityInput(RequestModel):
    source: str = Field(min_length=1, max_length=50)
    external_id: str = Field(min_length=1, max_length=128)
    identity_kind: str | None = Field(default=None, max_length=50)
    customer_id: str | None = None
    display_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=50)
    union_id: str | None = Field(default=None, max_length=128)
    card_no: str | None = Field(default=None, max_length=64)
    registered_at: datetime | None = None
    status: IdentityStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateCustomerIdentityRequest(RequestModel):
    identity_kind: str | None = Field(default=None, max_length=50)
    customer_id: str | None = None
    display_name: str | None = Field(default=None, max_length=200)
    phone: str | None = Field(default=None, max_length=50)
    union_id: str | None = Field(default=None, max_length=128)
    card_no: str | None = Field(default=None, max_length=64)
    registered_at: datetime | None = None
    status: IdentityStatus | None = None
    metadata: dict[str, Any] | None = None


class BulkCustomerIdentityImportRequest(RequestModel):
    dry_run: bool = False
    rows: list[CustomerIdentityInput] = Field(min_length=1, max_length=1000)


class CustomerIdentityRead(APIModel):
    id: str
    source: str
    external_id: str
    identity_kind: str | None = None
    customer_id: str | None = None
    display_name: str | None = None
    phone: str | None = None
    union_id: str | None = None
    card_no: str | None = None
    registered_at: datetime | None = None
    status: IdentityStatus
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime | None = None


class CustomerIdentityImportResult(BaseModel):
    dry_run: bool
    applied: bool
    created: int
    updated: int
    total: int


class CreateCustomerIdentityLinkRequest(RequestModel):
    left_identity_id: str
    right_identity_id: str
    link_type: str = Field(default="same_person", min_length=1, max_length=50)
    evidence_type: str = Field(min_length=1, max_length=50)
    confidence: float | None = Field(default=None, ge=0, le=1)
    evidence: dict[str, Any] = Field(default_factory=dict)
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    asserted_by: str | None = Field(default=None, max_length=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RevokeCustomerIdentityLinkRequest(RequestModel):
    revoke_reason: str = Field(min_length=1, max_length=2000)


class CustomerIdentityLinkRead(APIModel):
    id: str
    left_identity_id: str
    right_identity_id: str
    link_type: str
    status: IdentityLinkStatus
    evidence_type: str
    confidence: float | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    asserted_by: str | None = None
    revoked_at: datetime | None = None
    revoked_by: str | None = None
    revoke_reason: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime | None = None


class ResolvedIdentityOrderSummary(BaseModel):
    order_id: str
    order_no: str
    order_kind: str
    customer_identity_id: str
    total_amount: float | None = None
    status: str


class ResolvedCustomerIdentityGraph(BaseModel):
    root_identity_id: str
    as_of: datetime | None = None
    identities: list[CustomerIdentityRead]
    active_links: list[CustomerIdentityLinkRead]
    orders: list[ResolvedIdentityOrderSummary]


CustomerIdentityEnvelope = Envelope[CustomerIdentityRead]
CustomerIdentityListEnvelope = ListEnvelope[CustomerIdentityRead]
CustomerIdentityImportEnvelope = Envelope[CustomerIdentityImportResult]
CustomerIdentityLinkEnvelope = Envelope[CustomerIdentityLinkRead]
CustomerIdentityLinkListEnvelope = ListEnvelope[CustomerIdentityLinkRead]
ResolvedIdentityGraphEnvelope = Envelope[ResolvedCustomerIdentityGraph]


# --- Helpers -----------------------------------------------------------------


def _render_identity(row: CustomerIdentity) -> dict:
    return CustomerIdentityRead(
        id=row.id,
        source=row.source,
        external_id=row.external_id,
        identity_kind=row.identity_kind,
        customer_id=row.customer_id,
        display_name=row.display_name,
        phone=row.phone,
        union_id=row.union_id,
        card_no=row.card_no,
        registered_at=row.registered_at,
        status=row.status,
        metadata=row.metadata_jsonb or {},
        created_at=row.created_at,
        updated_at=row.updated_at,
    ).model_dump(by_alias=True)


def _render_link(row: CustomerIdentityLink) -> dict:
    return CustomerIdentityLinkRead(
        id=row.id,
        left_identity_id=row.left_identity_id,
        right_identity_id=row.right_identity_id,
        link_type=row.link_type,
        status=row.status,
        evidence_type=row.evidence_type,
        confidence=float(row.confidence) if row.confidence is not None else None,
        evidence=row.evidence_jsonb or {},
        effective_from=row.effective_from,
        effective_to=row.effective_to,
        asserted_by=row.asserted_by,
        revoked_at=row.revoked_at,
        revoked_by=row.revoked_by,
        revoke_reason=row.revoke_reason,
        metadata=row.metadata_jsonb or {},
        created_at=row.created_at,
        updated_at=row.updated_at,
    ).model_dump(by_alias=True)


def _upsert_identity(db: Session, tenant_id: str, payload: CustomerIdentityInput) -> tuple[CustomerIdentity, bool]:
    source = payload.source.strip().lower()
    external_id = payload.external_id.strip()
    if not source or not external_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="source and external_id cannot be blank",
        )
    if payload.customer_id is not None:
        get_scoped_or_404(db, Customer, tenant_id, payload.customer_id)

    existing = db.scalar(
        select(CustomerIdentity).where(
            CustomerIdentity.tenant_id == tenant_id,
            CustomerIdentity.source == source,
            CustomerIdentity.external_id == external_id,
        )
    )
    if existing is not None:
        existing.identity_kind = payload.identity_kind
        existing.customer_id = payload.customer_id
        existing.display_name = payload.display_name
        existing.phone = payload.phone
        existing.union_id = payload.union_id
        existing.card_no = payload.card_no
        existing.registered_at = payload.registered_at
        existing.status = payload.status
        existing.metadata_jsonb = payload.metadata
        return existing, False

    row = CustomerIdentity(
        id=new_id(),
        tenant_id=tenant_id,
        source=source,
        external_id=external_id,
        identity_kind=payload.identity_kind,
        customer_id=payload.customer_id,
        display_name=payload.display_name,
        phone=payload.phone,
        union_id=payload.union_id,
        card_no=payload.card_no,
        registered_at=payload.registered_at,
        status=payload.status,
        metadata_jsonb=payload.metadata,
    )
    db.add(row)
    return row, True


def _link_effective_at(link: CustomerIdentityLink, as_of: datetime | None) -> bool:
    if link.status != "active":
        return False
    if as_of is None:
        return True
    ref = as_of if as_of.tzinfo is not None else as_of.replace(tzinfo=timezone.utc)
    if link.effective_from is not None:
        ef = link.effective_from if link.effective_from.tzinfo is not None else link.effective_from.replace(tzinfo=timezone.utc)
        if ref < ef:
            return False
    if link.effective_to is not None:
        et = link.effective_to if link.effective_to.tzinfo is not None else link.effective_to.replace(tzinfo=timezone.utc)
        if ref > et:
            return False
    return True


# --- Customer Identity endpoints ---------------------------------------------


@router.post(
    "/customer-identities",
    status_code=status.HTTP_201_CREATED,
    response_model=CustomerIdentityEnvelope,
    response_model_exclude_unset=True,
)
def upsert_customer_identity(
    payload: CustomerIdentityInput,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "master_data.manage")
    row, is_new = _upsert_identity(db, tenant_id, payload)
    record_audit(db, tenant_id=actor.tenant_id, action=f"customer_identity.{'created' if is_new else 'updated'}",
                 entity_type="customer_identity", entity_id=row.id, actor=actor.label)
    db.commit()
    db.refresh(row)
    return envelope(_render_identity(row))


@router.post(
    "/customer-identities/import",
    response_model=CustomerIdentityImportEnvelope,
    response_model_exclude_unset=True,
)
def import_customer_identities(
    payload: BulkCustomerIdentityImportRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "master_data.manage")
    created = 0
    updated = 0
    for item in payload.rows:
        row, is_new = _upsert_identity(db, tenant_id, item)
        record_audit(db, tenant_id=actor.tenant_id, action=f"customer_identity.{'created' if is_new else 'updated'}",
                     entity_type="customer_identity", entity_id=row.id, actor=actor.label)
        if is_new:
            created += 1
        else:
            updated += 1
    if payload.dry_run:
        db.rollback()
    else:
        db.commit()
    return envelope(
        CustomerIdentityImportResult(
            dry_run=payload.dry_run,
            applied=not payload.dry_run,
            created=created,
            updated=updated,
            total=len(payload.rows),
        ).model_dump()
    )


@router.get(
    "/customer-identities",
    response_model=CustomerIdentityListEnvelope,
    response_model_exclude_unset=True,
)
def list_customer_identities(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    source: str | None = None,
    external_id: str | None = None,
    customer_id: str | None = None,
    phone: str | None = None,
    union_id: str | None = None,
    card_no: str | None = None,
    status_filter: Annotated[IdentityStatus | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
):
    require_permission(actor, "master_data.manage")
    stmt = select(CustomerIdentity).where(CustomerIdentity.tenant_id == actor.tenant_id)
    if source is not None:
        stmt = stmt.where(CustomerIdentity.source == source.strip().lower())
    if external_id is not None:
        stmt = stmt.where(CustomerIdentity.external_id == external_id.strip())
    if customer_id is not None:
        stmt = stmt.where(CustomerIdentity.customer_id == customer_id)
    if phone is not None:
        stmt = stmt.where(CustomerIdentity.phone == phone)
    if union_id is not None:
        stmt = stmt.where(CustomerIdentity.union_id == union_id)
    if card_no is not None:
        stmt = stmt.where(CustomerIdentity.card_no == card_no)
    if status_filter is not None:
        stmt = stmt.where(CustomerIdentity.status == status_filter)
    rows = db.scalars(stmt.order_by(CustomerIdentity.created_at.desc(), CustomerIdentity.id.asc()).limit(limit)).all()
    data = [_render_identity(r) for r in rows]
    return envelope(data, total=len(data))


@router.get(
    "/customer-identities/{identity_id}",
    response_model=CustomerIdentityEnvelope,
    response_model_exclude_unset=True,
)
def get_customer_identity(
    identity_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_permission(actor, "master_data.manage")
    row = get_scoped_or_404(db, CustomerIdentity, actor.tenant_id, identity_id)
    return envelope(_render_identity(row))


@router.patch(
    "/customer-identities/{identity_id}",
    response_model=CustomerIdentityEnvelope,
    response_model_exclude_unset=True,
)
def update_customer_identity(
    identity_id: str,
    payload: UpdateCustomerIdentityRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "master_data.manage")
    row = get_scoped_or_404(db, CustomerIdentity, tenant_id, identity_id)
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("customer_id") is not None:
        get_scoped_or_404(db, Customer, tenant_id, updates["customer_id"])
    if "metadata" in updates:
        row.metadata_jsonb = updates.pop("metadata")
    for field, value in updates.items():
        setattr(row, field, value)
    record_audit(db, tenant_id=actor.tenant_id, action="customer_identity.updated",
                 entity_type="customer_identity", entity_id=row.id, actor=actor.label)
    db.commit()
    db.refresh(row)
    return envelope(_render_identity(row))


# --- Cross-source Identity Link endpoints ------------------------------------


@router.post(
    "/customer-identity-links",
    status_code=status.HTTP_201_CREATED,
    response_model=CustomerIdentityLinkEnvelope,
    response_model_exclude_unset=True,
)
def create_customer_identity_link(
    payload: CreateCustomerIdentityLinkRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "master_data.manage")
    if payload.left_identity_id == payload.right_identity_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="cannot link an identity to itself",
        )
    if (
        payload.effective_from is not None
        and payload.effective_to is not None
        and payload.effective_to < payload.effective_from
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="effective_to must be on or after effective_from",
        )
    get_scoped_or_404(db, CustomerIdentity, tenant_id, payload.left_identity_id)
    get_scoped_or_404(db, CustomerIdentity, tenant_id, payload.right_identity_id)

    # Canonical pair order prevents duplicate A-B / B-A active edges
    left_id, right_id = sorted((payload.left_identity_id, payload.right_identity_id))
    link = CustomerIdentityLink(
        id=new_id(),
        tenant_id=tenant_id,
        left_identity_id=left_id,
        right_identity_id=right_id,
        link_type=payload.link_type.strip(),
        status="active",
        evidence_type=payload.evidence_type.strip(),
        confidence=payload.confidence,
        evidence_jsonb=payload.evidence,
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        asserted_by=payload.asserted_by or attributed(actor, None),
        metadata_jsonb=payload.metadata,
    )
    db.add(link)
    record_audit(db, tenant_id=actor.tenant_id, action="customer_identity_link.created",
                 entity_type="customer_identity_link", entity_id=link.id, actor=actor.label)
    commit_or_conflict(
        db,
        f"an active {payload.link_type!r} link already exists between these two identities",
    )
    db.refresh(link)
    return envelope(_render_link(link))


@router.get(
    "/customer-identity-links",
    response_model=CustomerIdentityLinkListEnvelope,
    response_model_exclude_unset=True,
)
def list_customer_identity_links(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    identity_id: str | None = None,
    status_filter: Annotated[IdentityLinkStatus | None, Query(alias="status")] = None,
    link_type: str | None = None,
    evidence_type: str | None = None,
):
    require_permission(actor, "master_data.manage")
    stmt = select(CustomerIdentityLink).where(CustomerIdentityLink.tenant_id == actor.tenant_id)
    if identity_id is not None:
        stmt = stmt.where(
            or_(
                CustomerIdentityLink.left_identity_id == identity_id,
                CustomerIdentityLink.right_identity_id == identity_id,
            )
        )
    if status_filter is not None:
        stmt = stmt.where(CustomerIdentityLink.status == status_filter)
    if link_type is not None:
        stmt = stmt.where(CustomerIdentityLink.link_type == link_type)
    if evidence_type is not None:
        stmt = stmt.where(CustomerIdentityLink.evidence_type == evidence_type)
    rows = db.scalars(stmt.order_by(CustomerIdentityLink.created_at.desc(), CustomerIdentityLink.id.asc())).all()
    data = [_render_link(r) for r in rows]
    return envelope(data, total=len(data))


@router.post(
    "/customer-identity-links/{link_id}/revoke",
    response_model=CustomerIdentityLinkEnvelope,
    response_model_exclude_unset=True,
)
def revoke_customer_identity_link(
    link_id: str,
    payload: RevokeCustomerIdentityLinkRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "master_data.manage")
    link = get_scoped_or_404(db, CustomerIdentityLink, tenant_id, link_id)
    if link.status == "revoked":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="this identity link is already revoked",
        )
    reason = payload.revoke_reason.strip()
    if not reason:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="revoke_reason cannot be blank",
        )
    link.status = "revoked"
    link.revoked_at = datetime.now(timezone.utc)
    link.revoked_by = attributed(actor, None)
    link.revoke_reason = reason
    record_audit(db, tenant_id=actor.tenant_id, action="customer_identity_link.revoked",
                 entity_type="customer_identity_link", entity_id=link.id, actor=actor.label)
    db.commit()
    db.refresh(link)
    return envelope(_render_link(link))


@router.get(
    "/customer-identities/{identity_id}/resolved",
    response_model=ResolvedIdentityGraphEnvelope,
    response_model_exclude_unset=True,
)
def resolve_customer_identity_graph(
    identity_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    link_type: str = "same_person",
    as_of: datetime | None = None,
):
    """Expand the connected component of identities reachable via currently
    effective active links of `link_type`, along with visible live sales
    orders tagged to any identity in that component."""
    require_permission(actor, "master_data.manage")
    tenant_id = actor.tenant_id
    root = get_scoped_or_404(db, CustomerIdentity, tenant_id, identity_id)
    all_links = db.scalars(
        select(CustomerIdentityLink).where(
            CustomerIdentityLink.tenant_id == tenant_id,
            CustomerIdentityLink.link_type == link_type,
            CustomerIdentityLink.status == "active",
        )
    ).all()
    effective_links = [lk for lk in all_links if _link_effective_at(lk, as_of)]

    adj: dict[str, list[CustomerIdentityLink]] = {}
    for lk in effective_links:
        adj.setdefault(lk.left_identity_id, []).append(lk)
        adj.setdefault(lk.right_identity_id, []).append(lk)

    visited: set[str] = {root.id}
    used_links: dict[str, CustomerIdentityLink] = {}
    queue: deque[str] = deque([root.id])
    while queue:
        cur = queue.popleft()
        for lk in adj.get(cur, ()):
            used_links[lk.id] = lk
            nxt = lk.right_identity_id if lk.left_identity_id == cur else lk.left_identity_id
            if nxt not in visited:
                visited.add(nxt)
                queue.append(nxt)

    identities = db.scalars(
        select(CustomerIdentity)
        .where(CustomerIdentity.tenant_id == tenant_id, CustomerIdentity.id.in_(visited))
        .order_by(CustomerIdentity.source.asc(), CustomerIdentity.external_id.asc())
    ).all()
    order_query = select(SalesOrder).where(
        SalesOrder.tenant_id == tenant_id,
        SalesOrder.deleted_at.is_(None),
        SalesOrder.customer_identity_id.in_(visited),
    )
    order_visibility = visible_clause(actor, SalesOrder)
    if order_visibility is not None:
        order_query = order_query.where(order_visibility)
    orders = db.scalars(
        order_query.order_by(SalesOrder.order_date.desc().nulls_last(), SalesOrder.created_at.desc())
    ).all()

    return envelope(
        ResolvedCustomerIdentityGraph(
            root_identity_id=root.id,
            as_of=as_of,
            identities=[CustomerIdentityRead.model_validate(_render_identity(i)) for i in identities],
            active_links=[CustomerIdentityLinkRead.model_validate(_render_link(lk)) for lk in used_links.values()],
            orders=[
                ResolvedIdentityOrderSummary(
                    order_id=o.id,
                    order_no=o.order_no,
                    order_kind=o.order_kind,
                    customer_identity_id=o.customer_identity_id,
                    total_amount=float(o.total_amount) if o.total_amount is not None else None,
                    status=o.status,
                )
                for o in orders
                if o.customer_identity_id is not None
            ],
        ).model_dump(by_alias=True)
    )
