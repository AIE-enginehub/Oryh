"""Retail multi-axis product classifications, store group memberships, and
point-in-time (`as_of`) product price lookups."""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import Field
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.api.common import (
    commit_or_conflict,
    envelope,
    get_scoped_or_404,
    get_tenant_id,
    require_master_data_manage,
)
from app.api.deps import Actor, get_actor
from app.db.session import get_db
from app.models import (
    Product,
    ProductCategory,
    ProductClassification,
    ProductPrice,
    Store,
    StoreGroupMember,
    new_id,
)
from app.schemas import APIModel, Envelope, ListEnvelope, ProductPriceListEnvelope, ProductPriceRead, RequestModel
from app.services.audit import record_audit

router = APIRouter()


class CreateProductClassificationRequest(RequestModel):
    product_id: str
    axis: str = Field(min_length=1, max_length=50)
    value: str = Field(min_length=1, max_length=100)
    category_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ProductClassificationRead(APIModel):
    id: str
    product_id: str
    axis: str
    value: str
    category_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime | None = None


class CreateStoreGroupMemberRequest(RequestModel):
    store_id: str
    group_axis: str = Field(default="channel_group", min_length=1, max_length=50)
    group_name: str = Field(min_length=1, max_length=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class StoreGroupMemberRead(APIModel):
    id: str
    store_id: str
    group_axis: str
    group_name: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime | None = None


ProductClassificationEnvelope = Envelope[ProductClassificationRead]
ProductClassificationListEnvelope = ListEnvelope[ProductClassificationRead]
StoreGroupMemberEnvelope = Envelope[StoreGroupMemberRead]
StoreGroupMemberListEnvelope = ListEnvelope[StoreGroupMemberRead]


def _render_classification(row: ProductClassification) -> dict:
    return ProductClassificationRead(
        id=row.id,
        product_id=row.product_id,
        axis=row.axis,
        value=row.value,
        category_id=row.category_id,
        metadata=row.metadata_jsonb or {},
        created_at=row.created_at,
        updated_at=row.updated_at,
    ).model_dump(by_alias=True)


def _render_store_group(row: StoreGroupMember) -> dict:
    return StoreGroupMemberRead(
        id=row.id,
        store_id=row.store_id,
        group_axis=row.group_axis,
        group_name=row.group_name,
        metadata=row.metadata_jsonb or {},
        created_at=row.created_at,
        updated_at=row.updated_at,
    ).model_dump(by_alias=True)


@router.post(
    "/product-classifications",
    status_code=status.HTTP_201_CREATED,
    response_model=ProductClassificationEnvelope,
    response_model_exclude_unset=True,
)
def create_product_classification(
    payload: CreateProductClassificationRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_master_data_manage(actor)
    tenant_id = actor.tenant_id
    get_scoped_or_404(db, Product, tenant_id, payload.product_id)
    if payload.category_id is not None:
        get_scoped_or_404(db, ProductCategory, tenant_id, payload.category_id)
    row = ProductClassification(
        id=new_id(),
        tenant_id=tenant_id,
        product_id=payload.product_id,
        axis=payload.axis.strip().lower(),
        value=payload.value.strip(),
        category_id=payload.category_id,
        metadata_jsonb=payload.metadata,
    )
    db.add(row)
    record_audit(db, tenant_id=actor.tenant_id, action="product_classification.created",
                 entity_type="product_classification", entity_id=row.id, actor=actor.label)
    commit_or_conflict(db, "this product already carries that (axis, value) classification")
    db.refresh(row)
    return envelope(_render_classification(row))


@router.get(
    "/product-classifications",
    response_model=ProductClassificationListEnvelope,
    response_model_exclude_unset=True,
)
def list_product_classifications(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    product_id: str | None = None,
    axis: str | None = None,
    value: str | None = None,
):
    require_master_data_manage(actor)
    stmt = select(ProductClassification).where(ProductClassification.tenant_id == actor.tenant_id)
    if product_id is not None:
        stmt = stmt.where(ProductClassification.product_id == product_id)
    if axis is not None:
        stmt = stmt.where(ProductClassification.axis == axis.strip().lower())
    if value is not None:
        stmt = stmt.where(ProductClassification.value == value.strip())
    rows = db.scalars(stmt.order_by(ProductClassification.axis.asc(), ProductClassification.value.asc())).all()
    data = [_render_classification(r) for r in rows]
    return envelope(data, total=len(data))


@router.delete("/product-classifications/{classification_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product_classification(
    classification_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_master_data_manage(actor)
    row = get_scoped_or_404(db, ProductClassification, actor.tenant_id, classification_id)
    record_audit(db, tenant_id=actor.tenant_id, action="product_classification.deleted",
                 entity_type="product_classification", entity_id=row.id, actor=actor.label)
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/store-group-members",
    status_code=status.HTTP_201_CREATED,
    response_model=StoreGroupMemberEnvelope,
    response_model_exclude_unset=True,
)
def create_store_group_member(
    payload: CreateStoreGroupMemberRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_master_data_manage(actor)
    tenant_id = actor.tenant_id
    get_scoped_or_404(db, Store, tenant_id, payload.store_id)
    row = StoreGroupMember(
        id=new_id(),
        tenant_id=tenant_id,
        store_id=payload.store_id,
        group_axis=payload.group_axis.strip().lower(),
        group_name=payload.group_name.strip(),
        metadata_jsonb=payload.metadata,
    )
    db.add(row)
    record_audit(db, tenant_id=actor.tenant_id, action="store_group_member.created",
                 entity_type="store_group_member", entity_id=row.id, actor=actor.label)
    commit_or_conflict(db, "this store is already in that (group_axis, group_name) group")
    db.refresh(row)
    return envelope(_render_store_group(row))


@router.get(
    "/store-group-members",
    response_model=StoreGroupMemberListEnvelope,
    response_model_exclude_unset=True,
)
def list_store_group_members(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    store_id: str | None = None,
    group_axis: str | None = None,
    group_name: str | None = None,
):
    require_master_data_manage(actor)
    stmt = select(StoreGroupMember).where(StoreGroupMember.tenant_id == actor.tenant_id)
    if store_id is not None:
        stmt = stmt.where(StoreGroupMember.store_id == store_id)
    if group_axis is not None:
        stmt = stmt.where(StoreGroupMember.group_axis == group_axis.strip().lower())
    if group_name is not None:
        stmt = stmt.where(StoreGroupMember.group_name == group_name.strip())
    rows = db.scalars(stmt.order_by(StoreGroupMember.group_axis.asc(), StoreGroupMember.group_name.asc())).all()
    data = [_render_store_group(r) for r in rows]
    return envelope(data, total=len(data))


@router.delete("/store-group-members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_store_group_member(
    member_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_master_data_manage(actor)
    row = get_scoped_or_404(db, StoreGroupMember, actor.tenant_id, member_id)
    record_audit(db, tenant_id=actor.tenant_id, action="store_group_member.deleted",
                 entity_type="store_group_member", entity_id=row.id, actor=actor.label)
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/product-prices/effective",
    response_model=ProductPriceListEnvelope,
    response_model_exclude_unset=True,
)
def get_effective_product_prices(
    as_of: date,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    product_id: str | None = None,
    sku_id: str | None = None,
    price_type: str | None = None,
    currency: str | None = None,
):
    """Return active product prices effective on `as_of` under the half-open
    `[effective_from, effective_to)` window (nulls open-ended)."""
    stmt = select(ProductPrice).where(
        ProductPrice.tenant_id == tenant_id,
        ProductPrice.status == "active",
        or_(ProductPrice.effective_from.is_(None), ProductPrice.effective_from <= as_of),
        or_(ProductPrice.effective_to.is_(None), ProductPrice.effective_to > as_of),
    )
    if product_id is not None:
        stmt = stmt.where(ProductPrice.product_id == product_id)
    if sku_id is not None:
        stmt = stmt.where(ProductPrice.sku_id == sku_id)
    if price_type is not None:
        stmt = stmt.where(ProductPrice.price_type == price_type)
    if currency is not None:
        stmt = stmt.where(ProductPrice.currency == currency)
    rows = db.scalars(
        stmt.order_by(
            ProductPrice.sku_id.is_(None).asc(),
            ProductPrice.effective_from.desc().nulls_last(),
            ProductPrice.created_at.desc(),
        )
    ).all()
    data = [ProductPriceRead.model_validate(r).model_dump(by_alias=True) for r in rows]
    return envelope(data, total=len(data))
