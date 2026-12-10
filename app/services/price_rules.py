"""Price candidates — plan docs/plans/price-rules-2026-12-06.md, phase A.

Every price that applies to a product for a customer, channel, store,
quantity and day: the customer's agreed price, the price book's entries, and
each matching price rule with what it works out to. Records only: matching
is arithmetic on recorded scope, and nothing here chooses. Which candidate to
use, whether a promotion stacks with an agreed price, and rounding are the
workspace's pricing policy, applied by the agent.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import (Customer, CustomerProduct, PriceRule, Product, ProductCategory, ProductPrice, ProductSku,
                        SalesOrder, SalesOrderItem, SalesQuotation, SalesQuotationItem, Store)
from app.services.state_machines import counted_states

CENT = Decimal("0.01")
# price-book types that are bounds, internal or someone else's, never this
# business's price to sell at
BOUNDS = ("minimum", "maximum")
NOT_CANDIDATES = frozenset({"cost", "competitive", *BOUNDS})
SCOPE = ("product_id", "sku_id", "product_category_id", "customer_id", "customer_type", "sales_channel_id",
         "store_id")

BASIS = (
    "Every price that applies, nothing chosen. customer_agreement: the customer's active agreed price for "
    "the product. price_book: each active entry for the SKU and for the product (cost, a competitor's price, minimum "
    "and maximum are not prices to sell at; the bounds are given beside). price_rule: each active rule whose window "
    "covers the day and whose scope matches — product, SKU, a category the product sits on or under, "
    "customer, customer type, sales channel (a store brings its own) and store; a quantity break the asked "
    "quantity does not reach is listed with meets_quantity false. A discount is taken from its base "
    "price-book type, the SKU's entry where it has one, else the product's; without one it has no price. "
    "Candidates are grouped by source; the order is not a preference. price is exact_price rounded half-up to "
    "cents for reading; below_minimum and above_maximum compare exact_price with the bound's exact_price, "
    "before any rounding, so a 50% discount on 99.99 (49.995) is below a floor of 50 even though it reads "
    "50.00. Which to use, whether a promotion stacks with an agreed price, and rounding — and whether the "
    "rounded price still breaches — are the workspace's pricing policy."
)


def _dec(value) -> Decimal:
    return Decimal(str(value))


def _exact(value: Decimal) -> float | str:
    """The figure as computed, unrounded: a float when it survives the trip
    exactly, else its decimal string."""
    value = value.normalize()
    as_float = float(value)
    return as_float if Decimal(repr(as_float)) == value else str(value)


def _money(value: Decimal) -> float:
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP))


def _shelves(db: Session, tenant_id: str, category_id: str | None) -> set[str]:
    """The product's category and every shelf above it."""
    if not category_id:
        return set()
    parents = dict(db.execute(select(ProductCategory.id, ProductCategory.parent_id)
                              .where(ProductCategory.tenant_id == tenant_id)).all())
    found, node = set(), category_id
    while node and node not in found:
        found.add(node)
        node = parents.get(node)
    return found


def _in_window(rule: PriceRule, on: date) -> bool:
    return (rule.effective_from is None or rule.effective_from <= on) and \
        (rule.effective_to is None or on < rule.effective_to)


def _meets(floor, quantity: float | None) -> bool | None:
    if floor is None:
        return True
    if quantity is None:
        return None
    return abs(_dec(quantity)) >= _dec(floor)


def _label(value) -> str:
    return "none" if value is None else str(value)


def mismatches(rule: PriceRule, *, product_id: str | None, sku_id: str | None, shelves: set[str],
               customer_id: str | None, customer_type: str | None, sales_channel_id: str | None,
               store_id: str | None, currency: str | None, on: date,
               quantity: float | None = None) -> list[str]:
    """Why a rule does not apply, in words; empty when it does. The one
    matching the candidates read and a line's `price_rule_id` both use. A
    `currency` or `quantity` of None is not asked about."""
    reasons: list[str] = []
    if not _in_window(rule, on):
        reasons.append(f"the rule runs from {_label(rule.effective_from)} until {_label(rule.effective_to)} "
                       f"(exclusive); the day is {on}")
    if rule.product_id is not None and rule.product_id != product_id:
        reasons.append("the rule is for another product")
    if rule.sku_id is not None and rule.sku_id != sku_id:
        reasons.append("the rule is for another SKU")
    if rule.product_category_id is not None and rule.product_category_id not in shelves:
        reasons.append("the product is not on the rule's category or under it")
    asked = {"customer_id": customer_id, "customer_type": customer_type,
             "sales_channel_id": sales_channel_id, "store_id": store_id}
    for field, value in asked.items():
        wanted = getattr(rule, field)
        if wanted is not None and wanted != value:
            reasons.append(f"the rule's {field} is {wanted}; here it is {_label(value)}")
    if currency is not None and rule.currency is not None and rule.currency != currency:
        reasons.append(f"the rule is in {rule.currency}; here the currency is {currency}")
    if quantity is not None and _meets(rule.min_quantity, quantity) is False:
        reasons.append(f"the rule starts at {float(rule.min_quantity):g}; the quantity is {abs(float(quantity)):g}")
    return reasons


def document_facts(db: Session, tenant_id: str, document, today: date) -> dict:
    """What a quotation or order brings to matching: its customer and that
    customer's type, its store and the store's channel, its currency and day
    (the document's date, else today)."""
    customer = db.get(Customer, document.customer_id) if document.customer_id else None
    store_id = getattr(document, "store_id", None)
    store = db.get(Store, store_id) if store_id else None
    day = getattr(document, "quote_date", None) if hasattr(document, "quote_date") else document.order_date
    return {"customer_id": customer.id if customer else None,
            "customer_type": customer.customer_type if customer else None,
            "store_id": store.id if store else None,
            "sales_channel_id": store.sales_channel_id if store else None,
            "currency": document.currency, "on": day or today}


def line_mismatches(db: Session, tenant_id: str, rule: PriceRule, document, *, product_id: str | None,
                    sku_id: str | None, quantity: float | None, today: date) -> list[str]:
    """Why `rule` did not apply to this line on its document's day."""
    if product_id is None:
        return ["the line names no product, so no rule can apply to it"]
    product = db.get(Product, product_id)
    return mismatches(rule, product_id=product_id, sku_id=sku_id,
                      shelves=_shelves(db, tenant_id, product.category_id if product else None),
                      quantity=quantity, **document_facts(db, tenant_id, document, today))


def candidates(db: Session, tenant_id: str, *, product: Product, sku: ProductSku | None = None,
               quantity: float | None = None, customer: Customer | None = None,
               sales_channel_id: str | None = None, store: Store | None = None,
               currency: str | None = None, on: date) -> dict:
    channel = sales_channel_id or (store.sales_channel_id if store is not None else None)

    # --- the price book on the day asked: the SKU's entry where it has one,
    # else the product's. Entries are half-open [effective_from, effective_to)
    # and may not overlap, so at most one per key is in force on `on` (FIN-04).
    entries = [row for row in db.scalars(select(ProductPrice).where(
        ProductPrice.tenant_id == tenant_id, ProductPrice.product_id == product.id,
        ProductPrice.status == "active",
        or_(ProductPrice.effective_from.is_(None), ProductPrice.effective_from <= on),
        or_(ProductPrice.effective_to.is_(None), ProductPrice.effective_to > on))).all()
        if (row.sku_id is None or (sku is not None and row.sku_id == sku.id))
        and (currency is None or row.currency == currency)]
    book: dict[tuple[str, str], ProductPrice] = {}
    for row in sorted(entries, key=lambda r: r.sku_id is not None):     # SKU entries last, so they win
        book[(row.price_type, row.currency)] = row

    bounds: dict[str, dict] = defaultdict(lambda: {"minimum": None, "maximum": None})
    for (price_type, code), row in book.items():
        if price_type in BOUNDS:
            bounds[code][price_type] = {"product_price_id": row.id, "price": _money(_dec(row.price)),
                                        "exact_price": _exact(_dec(row.price))}

    found: list[dict] = []

    # --- the customer's agreed price
    if customer is not None:
        agreement = db.scalar(select(CustomerProduct).where(
            CustomerProduct.tenant_id == tenant_id, CustomerProduct.product_id == product.id,
            CustomerProduct.customer_id == customer.id, CustomerProduct.status == "active"))
        if agreement is not None and agreement.agreed_price is not None and \
                (currency is None or agreement.currency == currency):
            found.append({"source": "customer_agreement", "customer_product_id": agreement.id,
                          "price": _money(_dec(agreement.agreed_price)),
                          "exact_price": _exact(_dec(agreement.agreed_price)), "currency": agreement.currency,
                          "min_order_quantity": float(agreement.min_order_quantity)
                          if agreement.min_order_quantity is not None else None,
                          "meets_quantity": _meets(agreement.min_order_quantity, quantity)})

    for (price_type, code), row in sorted(book.items()):
        if price_type in NOT_CANDIDATES:
            continue
        found.append({"source": "price_book", "product_price_id": row.id, "price_type": price_type,
                      "price": _money(_dec(row.price)),
                      "exact_price": _exact(_dec(row.price)), "currency": code, "sku_level": row.sku_id is not None,
                      "tax_in_price": row.tax_in_price})

    # --- rules whose recorded scope and window match
    shelves = _shelves(db, tenant_id, product.category_id)
    asked = {"customer_id": customer.id if customer else None,
             "customer_type": customer.customer_type if customer else None,
             "sales_channel_id": channel, "store_id": store.id if store else None}
    for rule in db.scalars(select(PriceRule).where(PriceRule.tenant_id == tenant_id,
                                                   PriceRule.status == "active")).all():
        # a quantity break not reached is still listed, flagged below
        if mismatches(rule, product_id=product.id, sku_id=sku.id if sku else None, shelves=shelves,
                      currency=currency, on=on, **asked):
            continue
        # a percentage without a currency applies in each currency its base is priced in
        codes = [rule.currency] if rule.currency else (
            [currency] if currency else sorted({code for (_t, code) in book}) or [None])
        for code in codes:
            base, price = None, None
            if rule.rule_type == "fixed_price":
                price = _dec(rule.value)
            else:
                entry = book.get((rule.base_price_type, code)) if code else None
                if entry is not None:
                    base = {"price_type": rule.base_price_type, "product_price_id": entry.id,
                            "price": _money(_dec(entry.price))}
                    off = _dec(entry.price) * _dec(rule.value) / 100 if rule.rule_type == "percent_off" \
                        else _dec(rule.value)
                    price = _dec(entry.price) - off
                else:
                    base = {"price_type": rule.base_price_type, "product_price_id": None, "price": None}
            found.append({
                "source": "price_rule", "price_rule_id": rule.id, "name": rule.name, "rule_type": rule.rule_type,
                "value": float(rule.value), "base": base,
                "price": _money(price) if price is not None else None,
                "exact_price": _exact(price) if price is not None else None, "currency": code,
                "min_quantity": float(rule.min_quantity) if rule.min_quantity is not None else None,
                "meets_quantity": _meets(rule.min_quantity, quantity),
                "effective_from": rule.effective_from, "effective_to": rule.effective_to,
                "scoped_by": [field for field in SCOPE if getattr(rule, field) is not None],
            })

    # bounds compare the exact figures: rounding first would decide a breach
    # by a rounding policy the server does not own (FIN-08)
    for candidate in found:
        limits = bounds.get(candidate["currency"]) if candidate["currency"] else None
        price = candidate["exact_price"]
        low = limits["minimum"] if limits else None
        high = limits["maximum"] if limits else None
        candidate["below_minimum"] = None if price is None or low is None else \
            _dec(price) < _dec(low["exact_price"])
        candidate["above_maximum"] = None if price is None or high is None else \
            _dec(price) > _dec(high["exact_price"])

    return {
        "product_id": product.id, "sku_id": sku.id if sku else None, "quantity": quantity,
        "customer_id": asked["customer_id"], "sales_channel_id": channel, "store_id": asked["store_id"],
        "currency": currency, "on": on, "candidates": found,
        "bounds": {code: limits for code, limits in sorted(bounds.items())},
        "basis": BASIS,
    }


# --- phase B: which lines used a rule

USAGE_BASIS = (
    "The live quotation and order lines that name this rule as where their price came from, with their "
    "document's day and status. under_list is (list_price_snapshot - unit_price) x quantity: what the line "
    "sold under the list price captured when it was written, null where either is missing. It is measured "
    "against that snapshot, not the rule's base type, because the price book's entry on the day is not kept. "
    "totals count orders from confirmation on and returns from approval on, signed (a return is negative); "
    "quotations are listed and not totalled. Whether a rule paid for itself is the reader's judgment."
)

KINDS = (("quotation", SalesQuotation, SalesQuotationItem, "quotation_id", "quote_number", "quote_date"),
         ("order", SalesOrder, SalesOrderItem, "order_id", "order_no", "order_date"))


def _day(document, date_field: str) -> date:
    return getattr(document, date_field) or document.created_at.date()


def used_days(db: Session, tenant_id: str, rule_id: str) -> list[date]:
    """Every day a line named this rule, deleted lines and documents too: a
    restored document must not find its rule's window moved out from under it."""
    days = []
    for _kind, doc_model, item_model, parent_field, _number, date_field in KINDS:
        rows = db.execute(select(doc_model).join(item_model, getattr(item_model, parent_field) == doc_model.id)
                          .where(item_model.tenant_id == tenant_id, item_model.price_rule_id == rule_id)).scalars()
        days.extend(_day(document, date_field) for document in rows)
    return days


def usage(db: Session, tenant_id: str, rule: PriceRule, *, clauses: dict) -> dict:
    """`clauses` maps quotation/order to the reader's visibility condition on
    that document table (None = sees all)."""
    order_states = counted_states(db, tenant_id, "sales_order")
    return_states = counted_states(db, tenant_id, "sales_return")
    lines: list[dict] = []
    totals: dict[str, dict] = defaultdict(lambda: {"lines": 0, "quantity": Decimal(0), "amount": Decimal(0),
                                                   "under_list": Decimal(0), "under_list_unknown": 0})
    for kind, doc_model, item_model, parent_field, number_field, date_field in KINDS:
        stmt = (select(item_model, doc_model).join(doc_model, getattr(item_model, parent_field) == doc_model.id)
                .where(item_model.tenant_id == tenant_id, item_model.price_rule_id == rule.id,
                       item_model.deleted_at.is_(None), doc_model.deleted_at.is_(None)))
        if clauses.get(kind) is not None:
            stmt = stmt.where(clauses[kind])
        for item, document in db.execute(stmt).all():
            quantity = _dec(item.quantity)
            amount = _dec(item.amount) if item.amount is not None else None
            under = None
            if item.list_price_snapshot is not None and item.unit_price is not None:
                under = (_dec(item.list_price_snapshot) - _dec(item.unit_price)) * quantity
            order_kind = getattr(document, "order_kind", None)
            counted = kind == "order" and document.status in (return_states if order_kind == "return"
                                                              else order_states)
            lines.append({
                "kind": kind, "document_id": document.id, "number": getattr(document, number_field),
                "revision_no": getattr(document, "revision_no", None), "order_kind": order_kind,
                "day": _day(document, date_field), "status": document.status, "counted": counted,
                "customer_id": document.customer_id, "currency": document.currency,
                "line_id": item.id, "line_no": item.line_no, "product_id": item.product_id, "sku_id": item.sku_id,
                "quantity": float(quantity), "unit_price": float(item.unit_price) if item.unit_price is not None else None,
                "amount": float(amount) if amount is not None else None,
                "list_price_snapshot": float(item.list_price_snapshot) if item.list_price_snapshot is not None
                else None,
                "under_list": _money(under) if under is not None else None,
            })
            if counted:
                total = totals[document.currency]
                total["lines"] += 1
                total["quantity"] += quantity
                total["amount"] += amount or Decimal(0)
                if under is None:
                    total["under_list_unknown"] += 1
                else:
                    total["under_list"] += under
    lines.sort(key=lambda line: (line["day"], line["kind"], line["number"] or "", line["line_no"] or 0))
    return {
        "price_rule_id": rule.id, "name": rule.name, "status": rule.status,
        "complete": all(clause is None for clause in clauses.values()),
        "lines": lines,
        "totals": {code: {"lines": t["lines"], "quantity": float(t["quantity"]), "amount": _money(t["amount"]),
                          "under_list": _money(t["under_list"]), "under_list_unknown": t["under_list_unknown"]}
                   for code, t in sorted(totals.items())},
        "basis": USAGE_BASIS,
    }
