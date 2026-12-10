"""Price rules and price candidates — plan docs/plans/price-rules-2026-12-06.md, phase A.

A rule records terms the business set: a fixed price, or a percentage or
amount off a price-book entry, for a scope, a quantity floor and a window.
Its terms never change once made; it is archived and another written, so
what a rule said on a day stays true. Writes need `master_data.manage` and
are audited; reads are open to members, as the price book is.

`GET /price-candidates` lists every price that applies and chooses none:
which to use is the workspace's pricing policy, applied by the agent.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.common import envelope, get_scoped_or_404, get_tenant_id, require_master_data_manage
from app.api.deps import Actor, get_actor
from app.core.business_date import business_today
from app.db.session import get_db
from app.api.visibility import visible_clause
from app.models import (Customer, PriceRule, Product, ProductCategory, ProductSku, SalesChannel, SalesOrder,
                        SalesQuotation, Store)
from app.schemas import APIModel, Envelope, ListEnvelope, RequestModel
from app.services import price_rules as pricing
from app.services.audit import record_audit
from app.services.type_options import require_type_option

router = APIRouter()

RuleType = Literal["fixed_price", "percent_off", "amount_off"]
RuleStatus = Literal["active", "archived"]
# what a rule said: never changed once made
TERMS = ("rule_type", "value", "currency", "base_price_type", *pricing.SCOPE, "min_quantity", "effective_from")


class PriceRuleRead(APIModel):
    id: str
    name: str
    rule_type: RuleType
    value: float
    currency: str | None = None
    base_price_type: str | None = None
    product_id: str | None = None
    sku_id: str | None = None
    product_category_id: str | None = None
    customer_id: str | None = None
    customer_type: str | None = None
    sales_channel_id: str | None = None
    store_id: str | None = None
    min_quantity: float | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    status: RuleStatus
    note: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class PriceRuleFields(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    rule_type: RuleType | None = None
    value: float | None = Field(default=None, ge=0, le=9_999_999.99)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    base_price_type: str | None = Field(default=None, max_length=50,
                                        description="the price-book type a discount is taken from, such as list")
    product_id: str | None = None
    sku_id: str | None = None
    product_category_id: str | None = None
    customer_id: str | None = None
    customer_type: str | None = Field(default=None, max_length=50)
    sales_channel_id: str | None = None
    store_id: str | None = None
    min_quantity: float | None = Field(default=None, gt=0, le=9_999_999.99)
    effective_from: date | None = None
    effective_to: date | None = Field(default=None, description="exclusive: the first day it no longer applies")
    status: RuleStatus | None = None
    note: str | None = Field(default=None, max_length=5000)


class CreatePriceRuleRequest(PriceRuleFields):
    name: str = Field(min_length=1, max_length=200)
    rule_type: RuleType
    value: float = Field(ge=0, le=9_999_999.99)


class UpdatePriceRuleRequest(PriceRuleFields):
    """Only `name`, `note`, `effective_to` and `status` change; a rule's
    terms are archived and rewritten, never edited."""


def _read(rule: PriceRule) -> dict:
    return PriceRuleRead.model_validate(rule).model_dump()


def _check_references(db: Session, tenant_id: str, values: dict) -> None:
    """Everything a rule names exists here and fits together."""
    if values.get("product_id"):
        get_scoped_or_404(db, Product, tenant_id, values["product_id"])
    if values.get("sku_id"):
        sku = get_scoped_or_404(db, ProductSku, tenant_id, values["sku_id"])
        if values.get("product_id") and sku.product_id != values["product_id"]:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="sku_id does not belong to product_id")
    if values.get("product_category_id"):
        get_scoped_or_404(db, ProductCategory, tenant_id, values["product_category_id"])
    if values.get("customer_id"):
        get_scoped_or_404(db, Customer, tenant_id, values["customer_id"])
    if values.get("sales_channel_id"):
        get_scoped_or_404(db, SalesChannel, tenant_id, values["sales_channel_id"])
    if values.get("store_id"):
        get_scoped_or_404(db, Store, tenant_id, values["store_id"])
    if values.get("customer_type"):
        require_type_option(db, tenant_id, "customer_type", values["customer_type"])
    if values.get("base_price_type"):
        require_type_option(db, tenant_id, "product_price_type", values["base_price_type"])


def _check_terms(values: dict) -> None:
    """The table's CHECKs, said in words before the database says them."""
    kind = values["rule_type"]

    def refuse(detail: str):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=detail)

    if not (values.get("product_id") or values.get("sku_id") or values.get("product_category_id")):
        refuse("a rule names its goods: product_id, sku_id or product_category_id (a top shelf for everything)")
    if kind == "percent_off" and not 0 < values["value"] <= 100:
        refuse("a percent_off value is a percentage above 0 and at most 100")
    if kind == "amount_off" and values["value"] <= 0:
        refuse("an amount_off value is above 0")
    if kind != "percent_off" and not values.get("currency"):
        refuse(f"a {kind} rule needs its currency")
    if kind == "fixed_price" and values.get("base_price_type"):
        refuse("a fixed_price rule has no base_price_type")
    if kind != "fixed_price" and not values.get("base_price_type"):
        refuse(f"a {kind} rule names the price-book type it is taken from (base_price_type), such as list")
    start, end = values.get("effective_from"), values.get("effective_to")
    if start and end and end <= start:
        refuse("effective_to is the first day it no longer applies, after effective_from")


@router.post("/price-rules", status_code=status.HTTP_201_CREATED, response_model=Envelope[PriceRuleRead],
             response_model_exclude_unset=True)
def create_price_rule(
    payload: CreatePriceRuleRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Record a price the business set: a promotion, a quantity break, a
    customer type's, a channel's or a store's price. It sets no priority and
    stacks with nothing: whether it is used is the workspace's pricing
    policy."""
    require_master_data_manage(actor)
    tenant_id = actor.tenant_id
    values = payload.model_dump(exclude_unset=True)
    if values.get("currency"):
        values["currency"] = values["currency"].upper()
    _check_terms(values)
    _check_references(db, tenant_id, values)
    rule = PriceRule(tenant_id=tenant_id, **values)
    db.add(rule)
    db.flush()
    record_audit(db, tenant_id=tenant_id, action="price_rule.created", entity_type="price_rule", entity_id=rule.id,
                 actor=actor.label, detail={k: str(v) for k, v in values.items() if v is not None})
    db.commit()
    db.refresh(rule)
    return envelope(_read(rule))


@router.get("/price-rules", response_model=ListEnvelope[PriceRuleRead], response_model_exclude_unset=True)
def list_price_rules(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    product_id: str | None = None,
    product_category_id: str | None = None,
    customer_id: str | None = None,
    store_id: str | None = None,
    rule_type: RuleType | None = None,
    status_filter: Annotated[RuleStatus | None, Query(alias="status")] = None,
    on: Annotated[date | None, Query(description="only rules whose window covers this day")] = None,
):
    """The rules as recorded, newest first. Filters narrow by what a rule
    names; to see what applies to a sale, read `/price-candidates`."""
    stmt = select(PriceRule).where(PriceRule.tenant_id == tenant_id)
    for column, value in (("product_id", product_id), ("product_category_id", product_category_id),
                          ("customer_id", customer_id), ("store_id", store_id), ("rule_type", rule_type),
                          ("status", status_filter)):
        if value:
            stmt = stmt.where(getattr(PriceRule, column) == value)
    rows = db.scalars(stmt.order_by(PriceRule.created_at.desc(), PriceRule.id.desc())).all()
    if on is not None:
        rows = [row for row in rows if pricing._in_window(row, on)]
    return envelope([_read(row) for row in rows], total=len(rows))


@router.get("/price-rules/{rule_id}", response_model=Envelope[PriceRuleRead], response_model_exclude_unset=True)
def get_price_rule(
    rule_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    return envelope(_read(get_scoped_or_404(db, PriceRule, tenant_id, rule_id)))


@router.patch("/price-rules/{rule_id}", response_model=Envelope[PriceRuleRead], response_model_exclude_unset=True)
def update_price_rule(
    rule_id: str,
    payload: UpdatePriceRuleRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Rename it, add to its note, end it (`effective_to`), archive or
    restore it. Its terms never change: archive it and write another, so
    what it said on a day stays true. Audited, with what was before."""
    require_master_data_manage(actor)
    tenant_id = actor.tenant_id
    rule = get_scoped_or_404(db, PriceRule, tenant_id, rule_id)
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("currency"):
        updates["currency"] = updates["currency"].upper()
    changed_terms = sorted(field for field in TERMS if field in updates and updates[field] != getattr(rule, field))
    if changed_terms:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"a price rule's {', '.join(changed_terms)} never change — archive it "
                   f"(PATCH status archived) and write a new rule, so what this one said stays true")
    if "name" in updates and not updates["name"]:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="a rule keeps a name")
    if "effective_to" in updates:
        end = updates["effective_to"]
        if end is not None and rule.effective_from is not None and end <= rule.effective_from:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="effective_to is the first day it no longer applies, after effective_from")
        days = pricing.used_days(db, tenant_id, rule.id) if end is not None else []
        if days and end <= max(days):
            # a line priced from this rule on a day stays priced from a rule that applied that day
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"a line used this rule on {max(days)}; effective_to (the first day it no longer "
                       f"applies) must be after that day")
    before = {field: str(getattr(rule, field)) for field in updates if field not in TERMS}
    for field, value in updates.items():
        if field not in TERMS:
            setattr(rule, field, value)
    record_audit(db, tenant_id=tenant_id, action="price_rule.updated", entity_type="price_rule", entity_id=rule.id,
                 actor=actor.label, detail={"before": before,
                                            "after": {k: str(v) for k, v in updates.items() if k not in TERMS}})
    db.commit()
    db.refresh(rule)
    return envelope(_read(rule))


@router.delete("/price-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_price_rule(
    rule_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Archive: it no longer applies, and what it said stays readable."""
    require_master_data_manage(actor)
    rule = get_scoped_or_404(db, PriceRule, actor.tenant_id, rule_id)
    rule.status = "archived"
    record_audit(db, tenant_id=actor.tenant_id, action="price_rule.archived", entity_type="price_rule",
                 entity_id=rule.id, actor=actor.label, detail={"name": rule.name})
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/price-rules/{rule_id}/usage")
def get_price_rule_usage(
    rule_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """The quotation and order lines whose price came from this rule, and
    for orders that happened, what they sold and how far under the list
    snapshot. A reader sees the documents they may read; `complete` says
    whether that is all of them."""
    tenant_id = actor.tenant_id
    rule = get_scoped_or_404(db, PriceRule, tenant_id, rule_id)
    clauses = {"quotation": visible_clause(actor, SalesQuotation), "order": visible_clause(actor, SalesOrder)}
    return envelope(pricing.usage(db, tenant_id, rule, clauses=clauses))


@router.get("/price-candidates")
def get_price_candidates(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    product_id: str,
    sku_id: str | None = None,
    quantity: Annotated[float | None, Query(description="the line's quantity; a return's is negative")] = None,
    customer_id: str | None = None,
    sales_channel_id: str | None = None,
    store_id: Annotated[str | None, Query(description="brings its sales channel when none is given")] = None,
    currency: Annotated[str | None, Query(min_length=3, max_length=3)] = None,
    on: Annotated[date | None, Query(description="default: today")] = None,
):
    """Every price that applies to a product for a customer, channel, store,
    quantity and day — the customer's agreed price, the price book, and each
    matching price rule with what it works out to — with the price book's
    minimum and maximum beside them. Nothing is chosen: which to use,
    whether a promotion stacks with an agreed price, and rounding are the
    workspace's pricing policy (`GET /business-rules?kind=policy&category=pricing`)."""
    product = get_scoped_or_404(db, Product, tenant_id, product_id)
    sku = get_scoped_or_404(db, ProductSku, tenant_id, sku_id) if sku_id else None
    if sku is not None and sku.product_id != product.id:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="sku_id does not belong to product_id")
    customer = get_scoped_or_404(db, Customer, tenant_id, customer_id) if customer_id else None
    store = get_scoped_or_404(db, Store, tenant_id, store_id) if store_id else None
    if sales_channel_id:
        get_scoped_or_404(db, SalesChannel, tenant_id, sales_channel_id)
    return envelope(pricing.candidates(
        db, tenant_id, product=product, sku=sku, quantity=quantity, customer=customer,
        sales_channel_id=sales_channel_id, store=store, currency=currency.upper() if currency else None,
        on=on or business_today()))
