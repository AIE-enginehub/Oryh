"""Price rules and price candidates — plan docs/plans/price-rules-2026-12-06.md, phase A.

A rule records terms the business set and never changes them; the
candidates read lists every price that applies and chooses none.
"""

from __future__ import annotations

import pytest

from conftest import invite_member, make_client, provision_tenant

DAY = "2026-09-20"


@pytest.fixture()
def shop():
    with make_client([]) as c:
        t = provision_tenant(c, company_name="Lantau Tea Co", email="owner@lantau-tea.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}

        def call(method: str, path: str, body: dict | None = None, who: dict | None = None, **params):
            return c.request(method, f"/api/v1/{path}", headers=who or admin, json=body, params=params or None)

        def ok(response, code=201):
            assert response.status_code == code, response.text
            return response.json()["data"] if response.content else None

        drinks = ok(call("POST", "product-categories", {"name": "Drinks"}))["id"]
        tea = ok(call("POST", "product-categories", {"name": "Tea", "parent_id": drinks}))["id"]
        oolong = ok(call("POST", "products", {"name": "Oolong", "product_code": "OL", "category_id": tea}))["id"]
        jar = ok(call("POST", "product-skus", {"product_id": oolong, "sku_code": "OL-500"}))["id"]
        other = ok(call("POST", "products", {"name": "Teapot", "product_code": "TP"}))["id"]
        for price_type, price, sku in (("list", 120, None), ("list", 110, jar), ("wholesale", 100, None),
                                       ("minimum", 90, None), ("cost", 50, None), ("competitive", 105, None)):
            ok(call("POST", "product-prices", {"product_id": oolong, "sku_id": sku, "price_type": price_type,
                                               "price": price, "currency": "CNY"}))
        teahouse = ok(call("POST", "customers", {"name": "Teahouse", "customer_type": "wholesale"}))["id"]
        ok(call("POST", "customer-products", {"product_id": oolong, "customer_id": teahouse, "agreed_price": 88,
                                              "currency": "CNY", "min_order_quantity": 10}))
        channel = ok(call("POST", "sales-channels", {"channel_code": "shops", "name": "Own shops",
                                                     "channel_kind": "offline"}))["id"]
        store = ok(call("POST", "stores", {"name": "Central", "channel": "offline",
                                           "sales_channel_id": channel}))["id"]

        def rule(**body):
            return ok(call("POST", "price-rules", {"name": body.pop("name", "rule"), **body}))

        yield dict(c=c, admin=admin, call=call, ok=ok, drinks=drinks, oolong=oolong, jar=jar, other=other,
                   teahouse=teahouse, channel=channel, store=store, rule=rule)


def _candidates(s, **params) -> dict:
    return s["ok"](s["call"]("GET", "price-candidates", product_id=s["oolong"], **params), 200)


def test_every_price_that_applies_is_listed_and_none_is_chosen(shop) -> None:
    s = shop
    autumn = s["rule"](name="Mid-autumn 15% off drinks", rule_type="percent_off", value=15, base_price_type="list",
                       product_category_id=s["drinks"], effective_from="2026-09-01", effective_to="2026-10-01")
    tier = s["rule"](name="20 and up", rule_type="fixed_price", value=95, currency="CNY", product_id=s["oolong"],
                     min_quantity=20)
    trade = s["rule"](name="Trade 5 off", rule_type="amount_off", value=5, currency="CNY", base_price_type="list",
                      product_id=s["oolong"], customer_type="wholesale")
    shops = s["rule"](name="Shop price", rule_type="fixed_price", value=99, currency="CNY", product_id=s["oolong"],
                      sales_channel_id=s["channel"])
    promo = s["rule"](name="Promo-based", rule_type="percent_off", value=10, base_price_type="promo",
                      product_id=s["oolong"])
    s["rule"](name="Teapot only", rule_type="fixed_price", value=80, currency="CNY", product_id=s["other"])
    gone = s["rule"](name="Old", rule_type="fixed_price", value=70, currency="CNY", product_id=s["oolong"])
    s["ok"](s["call"]("DELETE", f"price-rules/{gone['id']}"), 204)

    read = _candidates(s, sku_id=s["jar"], quantity=12, customer_id=s["teahouse"], store_id=s["store"],
                       currency="CNY", on=DAY)
    assert read["sales_channel_id"] == s["channel"], "a store brings its channel"
    assert read["bounds"] == {"CNY": {"minimum": {"product_price_id": read["bounds"]["CNY"]["minimum"]["product_price_id"],
                                                  "price": 90.0, "exact_price": 90.0}, "maximum": None}}
    by_source = {}
    for candidate in read["candidates"]:
        by_source.setdefault(candidate["source"], []).append(candidate)

    agreement = by_source["customer_agreement"][0]
    assert (agreement["price"], agreement["meets_quantity"], agreement["below_minimum"]) == (88.0, True, True)
    book = {(c["price_type"], c["price"], c["sku_level"]) for c in by_source["price_book"]}
    assert book == {("list", 110.0, True), ("wholesale", 100.0, False)}, "cost, competitor and bounds are not prices"

    rules = {c["price_rule_id"]: c for c in by_source["price_rule"]}
    assert set(rules) == {autumn["id"], tier["id"], trade["id"], shops["id"], promo["id"]}
    assert (rules[autumn["id"]]["price"], rules[autumn["id"]]["base"]["price"]) == (93.5, 110.0), "the SKU's list"
    assert rules[autumn["id"]]["scoped_by"] == ["product_category_id"]
    assert (rules[tier["id"]]["price"], rules[tier["id"]]["meets_quantity"]) == (95.0, False)
    assert rules[trade["id"]]["price"] == 105.0
    assert rules[shops["id"]]["price"] == 99.0
    assert rules[promo["id"]]["price"] is None and rules[promo["id"]]["base"]["product_price_id"] is None

    # the window is [from, to); without the SKU the product's list is the base
    after = _candidates(s, currency="CNY", on="2026-10-01")
    assert autumn["id"] not in {c.get("price_rule_id") for c in after["candidates"]}
    plain = _candidates(s, currency="CNY", on=DAY)
    base = next(c for c in plain["candidates"] if c.get("price_rule_id") == autumn["id"])
    assert (base["base"]["price"], base["price"]) == (120.0, 102.0)
    # nothing the reader did not ask about: no customer, so no customer-type or channel rule
    assert {trade["id"], shops["id"]}.isdisjoint({c.get("price_rule_id") for c in plain["candidates"]})


def test_a_rules_terms_never_change(shop) -> None:
    s = shop
    rule = s["rule"](name="Launch", rule_type="fixed_price", value=99, currency="CNY", product_id=s["oolong"])
    refused = s["call"]("PATCH", f"price-rules/{rule['id']}", {"value": 89})
    assert refused.status_code == 409 and "archive it" in refused.text
    renamed = s["ok"](s["call"]("PATCH", f"price-rules/{rule['id']}",
                                {"name": "Launch price", "effective_to": "2026-12-31"}), 200)
    assert (renamed["name"], renamed["value"], renamed["effective_to"]) == ("Launch price", 99.0, "2026-12-31")

    from app.models import AuditLog
    with s["c"].session_factory() as db:
        actions = [row.action for row in db.query(AuditLog).filter(AuditLog.entity_id == rule["id"])
                   .order_by(AuditLog.created_at)]
    assert actions == ["price_rule.created", "price_rule.updated"]


@pytest.mark.parametrize("body, words", [
    ({"rule_type": "percent_off", "value": 150, "base_price_type": "list"}, "at most 100"),
    ({"rule_type": "fixed_price", "value": 10}, "needs its currency"),
    ({"rule_type": "amount_off", "value": 5, "currency": "CNY"}, "base_price_type"),
    ({"rule_type": "fixed_price", "value": 10, "currency": "CNY", "goods": False}, "names its goods"),
    ({"rule_type": "fixed_price", "value": 10, "currency": "CNY", "effective_from": "2026-09-01",
      "effective_to": "2026-09-01"}, "after effective_from"),
])
def test_terms_are_refused_in_words(shop, body, words) -> None:
    s = shop
    goods = {} if body.pop("goods", True) is False else {"product_id": s["oolong"]}
    response = s["call"]("POST", "price-rules", {"name": "bad", **goods, **body})
    assert response.status_code == 422 and words in response.text


def test_members_read_rules_and_candidates_and_only_master_data_writes(shop) -> None:
    s = shop
    clerk = invite_member(s["c"], s["admin"], "clerk", [], email="clerk@lantau-tea.example", employee="Clerk")
    who = {"X-API-Key": clerk["X-API-Key"]}
    refused = s["call"]("POST", "price-rules", {"name": "mine", "rule_type": "fixed_price", "value": 1,
                                               "currency": "CNY", "product_id": s["oolong"]}, who=who)
    assert refused.status_code == 403
    s["rule"](name="Open", rule_type="fixed_price", value=99, currency="CNY", product_id=s["oolong"])
    assert len(s["ok"](s["call"]("GET", "price-rules", who=who), 200)) == 1
    assert s["ok"](s["call"]("GET", "price-candidates", who=who, product_id=s["oolong"]), 200)["candidates"]


# --- phase B: which rule a line used


def _order(s, *, quantity=25, price=95, rule=None, day=DAY, status="draft", kind="order", **extra):
    line = {"line_no": 1, "product_id": s["oolong"], "quantity": quantity, "unit_price": price,
            "list_price_snapshot": 120}
    if rule:
        line["price_rule_id"] = rule
    return s["call"]("POST", "sales-orders", {
        "customer_id": s["teahouse"], "title": f"{kind} {quantity}", "order_kind": kind, "status": status,
        "order_date": day, "currency": "CNY", "items": [line], **extra})


def test_a_line_names_only_a_rule_that_applied_to_it(shop) -> None:
    s = shop
    tier = s["rule"](name="20 and up", rule_type="fixed_price", value=95, currency="CNY", product_id=s["oolong"],
                     min_quantity=20)
    shops = s["rule"](name="Shop price", rule_type="fixed_price", value=99, currency="CNY", product_id=s["oolong"],
                      sales_channel_id=s["channel"])
    autumn = s["rule"](name="Mid-autumn", rule_type="percent_off", value=15, base_price_type="list",
                       product_category_id=s["drinks"], effective_from="2026-09-01", effective_to="2026-10-01")
    gone = s["rule"](name="Withdrawn", rule_type="fixed_price", value=70, currency="CNY", product_id=s["oolong"])
    s["ok"](s["call"]("DELETE", f"price-rules/{gone['id']}"), 204)

    order = s["ok"](_order(s, rule=tier["id"]))
    assert order["items"][0]["price_rule_id"] == tier["id"]

    for response, words in (
            (_order(s, quantity=12, rule=tier["id"]), "starts at 20; the quantity is 12"),
            (_order(s, rule=shops["id"]), "sales_channel_id"),
            (_order(s, rule=autumn["id"], day="2026-10-05"), "the day is 2026-10-05"),
            (_order(s, rule=gone["id"]), "archived")):
        assert response.status_code == 422 and words in response.text, response.text
    # through the store, the channel rule applies; the price stays the agent's
    assert s["ok"](_order(s, price=97, rule=shops["id"], store_id=s["store"]))["items"][0]["unit_price"] == 97

    # a quotation has no store, so a channel rule cannot apply; a customer-day rule can
    rep = s["ok"](s["call"]("POST", "employees", {"name": "Rep"}))["id"]
    def quote(rule_id):
        return s["call"]("POST", "sales-quotations", {
            "employee_id": rep, "customer_id": s["teahouse"], "title": "q", "quote_date": DAY, "currency": "CNY",
            "items": [{"product_id": s["oolong"], "quantity": 25, "unit_price": 95, "price_rule_id": rule_id}]})
    assert quote(shops["id"]).status_code == 422
    assert s["ok"](quote(autumn["id"]))["items"][0]["price_rule_id"] == autumn["id"]

    # the line changing under its rule is checked again
    line_id = order["items"][0]["id"]
    refused = s["call"]("PATCH", f"sales-order-items/{line_id}", {"quantity": 5})
    assert refused.status_code == 422 and "starts at 20" in refused.text
    # and so is a header change the rule reads
    seasonal = s["ok"](_order(s, rule=autumn["id"]))
    moved = s["call"]("PATCH", f"sales-orders/{seasonal['id']}", {"order_date": "2026-10-02"})
    assert moved.status_code == 409 and "Mid-autumn" in moved.text
    assert s["ok"](s["call"]("PATCH", f"sales-orders/{seasonal['id']}", {"remarks": "ok"}), 200)

    # an archived rule stays on the lines that used it, and a revision keeps it
    s["ok"](s["call"]("PATCH", f"price-rules/{tier['id']}", {"status": "archived"}), 200)
    assert s["ok"](s["call"]("PATCH", f"sales-order-items/{line_id}", {"notes": "kept"}), 200)["price_rule_id"] \
        == tier["id"]
    confirmed = s["ok"](_order(s, rule=autumn["id"], status="confirmed"))
    revision = s["ok"](s["call"]("POST", f"sales-orders/{confirmed['id']}/revise"))
    lines = s["ok"](s["call"]("GET", "sales-order-items", order_id=revision["id"]), 200)
    assert [line["price_rule_id"] for line in lines] == [autumn["id"]]


def test_usage_lists_the_lines_and_totals_what_happened(shop) -> None:
    s = shop
    tier = s["rule"](name="20 and up", rule_type="fixed_price", value=95, currency="CNY", product_id=s["oolong"],
                     min_quantity=20)
    s["ok"](_order(s, rule=tier["id"], status="confirmed"))                     # 25 under the list's 120
    s["ok"](_order(s, rule=tier["id"], quantity=30))                            # a draft: listed, not counted
    s["ok"](_order(s, rule=tier["id"], quantity=-20, kind="return", status="approved", day="2026-09-25"))

    read = s["ok"](s["call"]("GET", f"price-rules/{tier['id']}/usage"), 200)
    assert read["complete"] is True
    assert [(line["quantity"], line["counted"], line["under_list"]) for line in read["lines"]] == \
        [(25.0, True, 625.0), (30.0, False, 750.0), (-20.0, True, -500.0)]
    assert read["totals"] == {"CNY": {"lines": 2, "quantity": 5.0, "amount": 475.0, "under_list": 125.0,
                                      "under_list_unknown": 0}}

    # a reader who sees no one else's orders is told the list is partial
    clerk = invite_member(s["c"], s["admin"], "clerk", [], email="clerk@lantau-tea.example", employee="Clerk")
    partial = s["ok"](s["call"]("GET", f"price-rules/{tier['id']}/usage", who={"X-API-Key": clerk["X-API-Key"]}), 200)
    assert partial["complete"] is False and partial["lines"] == []

    # the window cannot close over a day a line used it
    late = s["call"]("PATCH", f"price-rules/{tier['id']}", {"effective_to": "2026-09-25"})
    assert late.status_code == 409 and "2026-09-25" in late.text
    assert s["ok"](s["call"]("PATCH", f"price-rules/{tier['id']}", {"effective_to": "2026-09-26"}), 200)


def test_candidates_read_the_price_book_in_force_on_the_day_asked(shop) -> None:
    """FIN-04 (review 2026-12-08): a price, a bound and a rule's base all come
    from the entries in force on `on`, across a changeover."""
    s = shop
    puer = s["ok"](s["call"]("POST", "products", {"name": "Pu-erh", "product_code": "PE"}))["id"]
    for price_type, before, after in (("wholesale", 100, 150), ("minimum", 80, 120)):
        s["ok"](s["call"]("POST", "product-prices", {"product_id": puer, "price_type": price_type, "price": before,
                                                     "currency": "CNY", "effective_to": "2026-07-01"}))
        s["ok"](s["call"]("POST", "product-prices", {"product_id": puer, "price_type": price_type, "price": after,
                                                     "currency": "CNY", "effective_from": "2026-07-01"}))
    tenth = s["rule"](name="10% off wholesale", rule_type="percent_off", value=10, base_price_type="wholesale",
                      product_id=puer)

    def read(on: str) -> tuple:
        got = s["ok"](s["call"]("GET", "price-candidates", product_id=puer, currency="CNY", on=on), 200)
        book = {c["price_type"]: c["price"] for c in got["candidates"] if c["source"] == "price_book"}
        rule = next(c for c in got["candidates"] if c.get("price_rule_id") == tenth["id"])
        return book.get("wholesale"), got["bounds"]["CNY"]["minimum"]["price"], rule["price"]

    assert read("2026-06-30") == (100.0, 80.0, 90.0)
    assert read("2026-07-01") == (150.0, 120.0, 135.0)
    effective = s["ok"](s["call"]("GET", "product-prices/effective", product_id=puer, price_type="wholesale",
                                  as_of="2026-06-30"), 200)
    assert [row["price"] for row in effective] == [100.0]


def test_a_floor_is_compared_before_rounding_and_the_exact_price_is_given(shop) -> None:
    """FIN-08 (review 2026-12-08): 50% off 99.99 is 49.995, below a floor of
    50 although it reads 50.00. Rounding is the workspace's policy."""
    s = shop
    item = s["ok"](s["call"]("POST", "products", {"name": "Sampler", "product_code": "SM"}))["id"]
    for price_type, price in (("list", 99.99), ("minimum", 50)):
        s["ok"](s["call"]("POST", "product-prices", {"product_id": item, "price_type": price_type, "price": price,
                                                     "currency": "CNY"}))
    half = s["rule"](name="Half off", rule_type="percent_off", value=50, base_price_type="list", product_id=item)
    read = s["ok"](s["call"]("GET", "price-candidates", product_id=item, currency="CNY", on=DAY), 200)
    rule = next(c for c in read["candidates"] if c.get("price_rule_id") == half["id"])
    assert (rule["price"], rule["exact_price"], rule["below_minimum"]) == (50.0, 49.995, True)
    assert "before any rounding" in read["basis"]
