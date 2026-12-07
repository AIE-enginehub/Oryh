"""Budgets, phase 4 — retail sales in income budgets, plan
docs/plans/budgets-2026-10-27.md §14.

A store's target reads its returns on their own day, the cash its till
applied straight to orders, and who sold each line as the staff
attributions record it.
"""

from __future__ import annotations

import pytest

from conftest import make_client, provision_tenant

YEAR = {"period_start": "2026-01-01", "period_end": "2026-12-31"}
MARCH = "2026-03-01"


@pytest.fixture()
def store():
    with make_client([]) as c:
        t = provision_tenant(c, company_name="Harbour Tea House", email="owner@harbour-tea.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}

        def post(path: str, body: dict):
            return c.post(f"/api/v1/{path}", headers=admin, json=body)

        def ok(response, code=201):
            assert response.status_code == code, response.text
            return response.json()["data"]

        owner = ok(post("employees", {"name": "Owner"}))["id"]
        ann = ok(post("employees", {"name": "Ann"}))["id"]
        ben = ok(post("employees", {"name": "Ben"}))["id"]
        regular = ok(post("customers", {"name": "Regular"}))["id"]
        product = ok(post("products", {"name": "Oolong tin", "product_code": "OT-1", "unit": "tin"}))["id"]

        channel = ok(post("sales-channels", {
            "channel_code": "direct", "name": "Direct Retail", "channel_kind": "offline",
        }))["id"]
        shop_id = ok(post("stores", {
            "store_code": "HARBOUR", "name": "Harbour Store", "channel": "offline", "sales_channel_id": channel,
        }))["id"]

        def order(day: str, lines: list[tuple[float, float, list | None]], kind: str = "order",
                  status: str = "confirmed") -> dict:
            items = []
            for number, (quantity, price, attributions) in enumerate(lines, start=1):
                item = {"line_no": number, "product_id": product, "quantity": quantity, "unit_price": price}
                if attributions is not None:
                    item["attributions"] = attributions
                items.append(item)
            return ok(post("sales-orders", {"employee_id": owner, "customer_id": regular, "title": f"{kind} {day}", "order_kind": kind,
                                            "status": status, "order_date": day, "store_id": shop_id, "items": items}))

        def settle(order_id: str, direction: str, amount: float, day: str) -> None:
            payment = ok(post("payments", {"direction": direction, "amount": amount, "payment_date": day,
                                           "status": "paid"}))
            ok(post(f"payments/{payment['id']}/apply", {"lines": [
                {"applied_to_type": "sales_order", "applied_to_id": order_id, "amount_applied": amount}]}), 200)

        budget = ok(post("budgets", {"name": "2026 store", "direction": "income", **YEAR,
                                     "lines": [{"line_code": "SAL", "name": "Sales", "category": "sales"}]}))
        ok(post("budget-changes", {"budget_id": budget["id"], "employee_id": owner, "reason": "the target",
                                   "status": "posted",
                                   "lines": [{"line_code": "SAL", "period_month": MARCH, "amount": 5000}]}))
        for code, dimension in (
            ("ANN", {"employee_id": ann}), ("BEN", {"employee_id": ben}), ("OWN", {"employee_id": owner}),
            ("STORE", {"store_id": shop_id}), ("CHANNEL", {"sales_channel_id": channel}),
        ):
            line = ok(post("budget-lines", {"budget_id": budget["id"], "line_code": code, "name": code,
                                            "parent_line_id": budget["lines"][0]["id"], **dimension}))
            ok(post("budget-changes", {"budget_id": budget["id"], "employee_id": owner, "reason": code,
                                       "status": "posted",
                                       "lines": [{"budget_line_id": line["id"], "period_month": MARCH,
                                                  "amount": 1000}]}))

        def execution() -> dict:
            read = ok(c.get(f"/api/v1/budgets/{budget['id']}/execution", headers=admin), 200)
            return next(row for row in read["lines"] if row["line_code"] == "SAL")

        def invoice(order: dict, amount: float) -> dict:
            return ok(post("invoices", {
                "direction": "sales", "employee_id": owner, "customer_id": regular, "sales_order_id": order["id"], "title": "billed",
                "invoice_date": "2026-03-20", "status": "issued", "items": [
                    {"invoice_item_type": "goods", "product_name_snapshot": "Oolong tin", "amount": amount,
                     "sales_order_item_id": order["items"][0]["id"]}]}))

        yield dict(ann=ann, ben=ben, order=order, settle=settle, invoice=invoice, execution=execution)


def _sub(row: dict, code: str) -> dict:
    return next(sub for sub in row["sub_targets"] if sub["line_code"] == code)


def test_returns_till_cash_and_staff_attributions_reach_the_target(store) -> None:
    s = store
    # 1000, sold 60/40 by Ann and Ben; the till took 600 straight onto the order
    split = s["order"]("2026-03-05", [(1, 1000, [{"employee_id": s["ann"], "share_ratio": 0.6},
                                                 {"employee_id": s["ben"], "share_ratio": 0.4,
                                                  "eligible_for_ranking": False}])])
    s["settle"](split["id"], "inbound", 600, "2026-03-05")
    # 500 with no attributions: the order's owner
    s["order"]("2026-03-06", [(1, 500, None)])
    # 200, half Ann's and half credited to no one
    s["order"]("2026-03-07", [(1, 200, [{"employee_id": s["ann"], "share_ratio": 0.5},
                                        {"attribution_status": "unattributed", "share_ratio": 0.5}])])
    # a sale with a line given back on the same ticket
    s["order"]("2026-03-08", [(1, 400, None), (-1, 100, None)])
    # a return approved in April, refunded at the till; one only asked for never counts
    giveback = s["order"]("2026-04-02", [(-1, 300, None)], kind="return", status="approved")
    s["settle"](giveback["id"], "outbound", 300, "2026-04-02")
    s["order"]("2026-04-03", [(-1, 999, None)], kind="return", status="submitted")

    sales = s["execution"]()
    assert (sales["totals"]["ordered"], sales["totals"]["received"]) == (1700.0, 300.0)
    for code in ("STORE", "CHANNEL"):
        totals = _sub(sales, code)["totals"]
        assert (totals["ordered"], totals["received"]) == (1700.0, 300.0)
    april = next(month for month in sales["by_month"] if month["month"] == "2026-04-01")
    assert (april["ordered"], april["received"]) == (-300.0, -300.0)

    ann, ben, own = (_sub(sales, code)["totals"] for code in ("ANN", "BEN", "OWN"))
    assert (ann["ordered"], ann["received"]) == (700.0, 360.0)
    assert (ben["ordered"], ben["received"]) == (400.0, 240.0)    # a target is not a ranking
    assert (own["ordered"], own["received"]) == (500.0, -300.0)
    # the unattributed 100 is credited to no one: the splits fall short of the line by it
    assert ann["ordered"] + ben["ordered"] + own["ordered"] == sales["totals"]["ordered"] - 100.0


def test_an_invoice_line_follows_the_attributions_of_the_order_line_it_bills(store) -> None:
    s = store
    sold = s["order"]("2026-03-05", [(1, 1000, [{"employee_id": s["ann"], "share_ratio": 0.6},
                                                {"employee_id": s["ben"], "share_ratio": 0.4}])])
    s["invoice"](sold, 1000)
    sales = s["execution"]()
    assert (sales["totals"]["ordered"], sales["totals"]["invoiced"]) == (0.0, 1000.0)
    assert (_sub(sales, "ANN")["totals"]["invoiced"], _sub(sales, "BEN")["totals"]["invoiced"]) == (600.0, 400.0)
    assert _sub(sales, "OWN")["totals"]["invoiced"] == 0.0
    for code in ("STORE", "CHANNEL"):
        assert _sub(sales, code)["totals"]["invoiced"] == 1000.0
