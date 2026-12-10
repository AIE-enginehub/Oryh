"""Sales orders settled directly in aging and customer statements — plan
docs/plans/statements-and-aging-2026-11-30.md, §11 (phase 4).

Whether a workspace's uninvoiced orders are claims on the customer is the
agent's call (`orders=true`, `include_orders`); which orders can be, what they
bill and what settled them are recorded facts.
"""

from __future__ import annotations

import pytest

from conftest import invite_member, make_client, provision_tenant


@pytest.fixture()
def shop():
    with make_client([]) as c:
        t = provision_tenant(c, company_name="Kowloon Bakery", email="owner@kowloon.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}

        def call(method: str, path: str, body: dict | None = None, who: dict | None = None, **params):
            return c.request(method, f"/api/v1/{path}", headers=who or admin, json=body, params=params or None)

        def ok(response, code=201):
            assert response.status_code == code, response.text
            return response.json()["data"] if response.content else None

        clerk = ok(call("POST", "employees", {"name": "Clerk"}))["id"]
        member = ok(call("POST", "customers", {"name": "Member Wong"}))["id"]
        product = ok(call("POST", "products", {"name": "Mooncake box", "product_code": "MC-1", "unit": "box"}))["id"]

        def order(amount: float, day: str, status: str = "confirmed", kind: str = "order", **extra) -> dict:
            quantity = -1 if kind == "return" else 1
            return ok(call("POST", "sales-orders", {
                "customer_id": member, "title": f"{kind} {amount}", "order_kind": kind, "status": status,
                "order_date": day, "currency": "HKD",
                "items": [{"line_no": 1, "product_id": product, "quantity": quantity, "unit_price": amount}],
                **extra}))

        def payment(direction: str, amount: float, day: str, **party) -> dict:
            return ok(call("POST", "payments", {"direction": direction, "employee_id": clerk, "amount": amount,
                                                "currency": "HKD", "payment_date": day, "status": "paid", **party}))

        def apply(payment_id: str, target: str, amount: float, kind: str = "sales_order"):
            return ok(call("POST", f"payments/{payment_id}/apply", {"lines": [
                {"applied_to_type": kind, "applied_to_id": target, "amount_applied": amount}]}), 200)

        # an order on account, part paid by the member and part by an anonymous till receipt
        on_account = order(300, "2026-06-01")
        apply(payment("inbound", 100, "2026-06-05", customer_id=member)["id"], on_account["id"], 100)
        apply(payment("inbound", 50, "2026-06-06")["id"], on_account["id"], 50)
        # an invoiced order: counted once, through its invoice
        invoiced = order(400, "2026-06-02")
        ok(call("POST", "invoices", {
            "direction": "sales", "employee_id": clerk, "customer_id": member, "sales_order_id": invoiced["id"],
            "title": "invoice for the order", "invoice_date": "2026-06-03", "due_date": "2026-06-20",
            "status": "issued", "currency": "HKD", "total_amount": 400}))
        # a return not yet refunded is a credit; one refunded nets to nothing
        order(80, "2026-06-10", status="approved", kind="return")
        refunded = order(50, "2026-06-11", status="approved", kind="return")
        apply(payment("outbound", 50, "2026-06-12", customer_id=member)["id"], refunded["id"], 50)
        # never claims: a draft order, and a return only asked for
        order(999, "2026-06-01", status="draft")
        order(70, "2026-06-01", status="submitted", kind="return")

        yield dict(c=c, admin=admin, call=call, ok=ok, member=member, order=order, payment=payment, apply=apply,
                   on_account=on_account)


def _aging(s: dict, who: dict | None = None, **params) -> dict:
    params = {"side": "receivable", "as_of": "2026-06-30", **params}
    return s["ok"](s["call"]("GET", "aging", who=who, **params), 200)


def test_orders_count_in_aging_only_when_asked_and_are_never_overdue(shop) -> None:
    s = shop
    without = _aging(s)
    assert without["orders"] is False
    assert without["currencies"][0]["totals"]["net"] == 400.0  # the invoice alone

    read = _aging(s, orders="true")
    assert read["orders"] is True
    totals = read["currencies"][0]["totals"]
    assert (totals["no_due_date"], totals["credits"], totals["1-30"], totals["net"]) == (150.0, -80.0, 400.0, 470.0)
    documents = read["currencies"][0]["parties"][0]["documents"]
    by_type = {(d["type"], d["outstanding"]) for d in documents}
    assert by_type == {("sales_order", 150.0), ("sales_return", -80.0), ("invoice", 400.0)}
    order = next(d for d in documents if d["type"] == "sales_order")
    assert (order["billed"], order["settled"], order["bucket"], order["days_past_due"]) == (
        300.0, 150.0, "no_due_date", None)
    assert "billing_account_id" in order

    # as it stood before the receipts: the whole order
    early = _aging(s, orders="true", as_of="2026-06-04")
    assert early["currencies"][0]["totals"]["no_due_date"] == 300.0
    # a state the workspace says is no longer owed
    excluded = _aging(s, orders="true", exclude_status="confirmed")
    assert {d["type"] for d in excluded["currencies"][0]["parties"][0]["documents"]} == {"sales_return", "invoice"}


def test_orders_need_every_order_to_be_read(shop) -> None:
    s = shop
    reader = invite_member(s["c"], s["admin"], "ar_reader", ["invoice.read:sales", "payment.read"],
                           email="ar@kowloon.example", employee="AR")
    read = _aging(s, who={"X-API-Key": reader["X-API-Key"]}, orders="true")
    assert read["orders"] is False
    assert "sales orders settled directly (needs order.read_all)" in read["omitted"]
    assert read["currencies"][0]["totals"]["net"] == 400.0

    # the receivables desk (invoice.manage) reads every order, so it may state them; a reader of
    # statements who cannot read orders gets the frozen statement but not the book behind it
    stated = s["ok"](s["call"]("POST", "customer-statements", {
        "customer_id": s["member"], "currency": "HKD", "period_start": "2026-06-01", "period_end": "2026-06-30",
        "include_orders": True}))
    who = {"X-API-Key": reader["X-API-Key"]}
    assert s["call"]("GET", f"customer-statements/{stated['id']}", who=who).status_code == 200
    refused = s["call"]("GET", f"customer-statements/{stated['id']}/drift", who=who)
    assert refused.status_code == 403 and "order.read_all" in refused.text
    listed = s["ok"](s["call"]("GET", "customer-statements", who=who, with_drift="true"), 200)
    assert [row["has_drift"] for row in listed] == [None]


def test_a_statement_with_orders_states_them_and_agrees_with_aging(shop) -> None:
    s = shop
    period = {"customer_id": s["member"], "currency": "HKD", "period_start": "2026-06-01",
              "period_end": "2026-06-30"}
    # without orders it is phase 2's statement: the money carried onto the order is a charge
    plain = s["ok"](s["call"]("POST", "customer-statements", period))
    assert (plain["includes_orders"], plain["closing_balance"]) == (False, 400.0)
    assert "sales_order" not in {item["entity_type"] for item in plain["items"]}
    s["ok"](s["call"]("DELETE", f"customer-statements/{plain['id']}"), 204)

    stated = s["ok"](s["call"]("POST", "customer-statements", {**period, "include_orders": True}))
    assert (stated["includes_orders"], stated["opening_balance"], stated["closing_balance"]) == (True, 0.0, 470.0)
    lines = [(i["entity_type"], i["charge"], i["credit"]) for i in stated["items"]]
    assert ("sales_order", 300.0, 0.0) in lines            # the order on account
    assert ("sales_order", 0.0, 80.0) in lines             # the return not refunded
    assert ("payment_application", 0.0, 50.0) in lines     # the anonymous till receipt
    assert ("invoice", 400.0, 0.0) in lines
    # the member's own receipt settling the order on this statement is not a line
    assert not any(t == "payment_application" and charge for t, charge, _credit in lines)
    assert stated["items"][-1]["balance_after"] == 470.0

    # an order confirmed into the period afterwards is drift; the statement stays as it was
    s["order"](60, "2026-06-20")
    drift = s["ok"](s["call"]("GET", f"customer-statements/{stated['id']}/drift"), 200)
    assert drift["has_drift"] is True and drift["difference"]["closing"] == 60.0
    assert [(a["entity_type"], a["charge"], a["recorded_after_generation"]) for a in drift["added"]] == [
        ("sales_order", 60.0, True)]

    # supersede keeps the workspace's call
    s["ok"](s["call"]("POST", f"customer-statements/{stated['id']}/send", {"sent_via": "WhatsApp to the member"}), 200)
    new = s["ok"](s["call"]("POST", f"customer-statements/{stated['id']}/supersede", {}))
    assert (new["includes_orders"], new["closing_balance"]) == (True, 530.0)


def test_an_order_counts_until_its_invoice_does_and_then_through_it(shop) -> None:
    """FIN-01 (review 2026-12-08): a later invoice must not hide the order on
    the days before it. The 400 order of June 2 is invoiced June 3."""
    s = shop

    def net(day: str) -> float:
        return _aging(s, orders="true", as_of=day)["currencies"][0]["totals"]["net"]

    assert net("2026-06-01") == 300.0
    assert net("2026-06-02") == 700.0          # the order is its own claim until the invoice counts
    june3 = _aging(s, orders="true", as_of="2026-06-03")
    documents = {(d["type"], d["billed"]) for d in june3["currencies"][0]["parties"][0]["documents"]}
    assert ("invoice", 400.0) in documents and ("sales_order", 400.0) not in documents
    assert june3["currencies"][0]["totals"]["net"] == 700.0    # replaced, neither gone nor doubled

    # a statement starting on the handover day opens at aging's June 2 and shows the handover
    stated = s["ok"](s["call"]("POST", "customer-statements", {
        "customer_id": s["member"], "currency": "HKD", "period_start": "2026-06-03",
        "period_end": "2026-06-30", "include_orders": True}))
    assert (stated["opening_balance"], stated["closing_balance"]) == (700.0, 470.0)
    lines = [(i["occurred_on"], i["entity_type"], i["charge"], i["credit"]) for i in stated["items"]]
    assert ("2026-06-03", "invoice", 400.0, 0.0) in lines
    assert ("2026-06-03", "order_invoiced", 0.0, 400.0) in lines

    # a draft invoice hands nothing over
    later = s["order"](200, "2026-06-15")
    clerk = s["ok"](s["call"]("POST", "employees", {"name": "Second clerk"}))["id"]
    s["ok"](s["call"]("POST", "invoices", {
        "direction": "sales", "employee_id": clerk, "customer_id": s["member"], "sales_order_id": later["id"],
        "title": "not issued yet", "invoice_date": "2026-06-16", "status": "draft", "currency": "HKD",
        "total_amount": 200}))
    assert net("2026-06-30") == 670.0


def test_a_renamed_return_approval_counts_by_its_role_and_never_wider(shop) -> None:
    """FIN-05 (review 2026-12-08): a return machine that renames `approved`
    must say where the role went; pending and rejected returns never count."""
    s = shop
    machine = {
        "initial": "draft",
        "states": ["draft", "submitted", "accepted", "rejected", "refunded", "cancelled"],
        "transitions": {"draft": ["submitted", "cancelled"], "submitted": ["accepted", "rejected", "cancelled"],
                        "accepted": ["refunded", "cancelled"], "rejected": [], "refunded": [], "cancelled": []},
        "editable_states": ["draft"],
    }
    existing = s["ok"](s["call"]("GET", "object-type-definitions", entity_kind="builtin",
                                 object_type="sales_return"), 200)

    def save(state_machine: dict):
        if existing:
            return s["call"]("PATCH", f"object-type-definitions/{existing[0]['id']}",
                             {"state_machine": state_machine})
        return s["call"]("POST", "object-type-definitions", {
            "entity_kind": "builtin", "object_type": "sales_return", "json_schema": {},
            "state_machine": state_machine})

    refused = save(machine)
    assert refused.status_code == 422 and "'approved' role" in refused.text
    assert save({**machine, "roles": {"approved": "accepted"}}).status_code in (200, 201)

    before = _aging(s, orders="true")["currencies"][0]["totals"]["net"]
    s["order"](30, "2026-06-20", status="submitted", kind="return")
    s["order"](20, "2026-06-20", status="rejected", kind="return")
    assert _aging(s, orders="true")["currencies"][0]["totals"]["net"] == before
    s["order"](10, "2026-06-20", status="accepted", kind="return")
    assert _aging(s, orders="true")["currencies"][0]["totals"]["net"] == before - 10


def test_an_invoice_billing_money_already_paid_on_its_order_is_reported(shop) -> None:
    """Left over from the 2026-12-08 review: an order paid 100 directly and
    then invoiced for its whole 500 bills 100 twice. Aging reports the
    overlap whether or not orders are counted, and changes no figure."""
    s = shop
    clerk = s["ok"](s["call"]("POST", "employees", {"name": "Billing clerk"}))["id"]
    deposit = s["order"](500, "2026-06-14")
    s["apply"](s["payment"]("inbound", 100, "2026-06-14", customer_id=s["member"])["id"], deposit["id"], 100)
    invoice = s["ok"](s["call"]("POST", "invoices", {
        "direction": "sales", "employee_id": clerk, "customer_id": s["member"], "sales_order_id": deposit["id"],
        "title": "the whole order", "invoice_date": "2026-06-15", "due_date": "2026-07-15", "status": "issued",
        "currency": "HKD", "total_amount": 500}))

    for orders in ("false", "true"):
        read = _aging(s, orders=orders)
        [overlap] = read["order_overlaps"]
        assert (overlap["order_id"], overlap["order_total"], overlap["settled_directly"], overlap["invoiced"],
                overlap["overlap"]) == (deposit["id"], 500.0, 100.0, 500.0, 100.0)
        assert overlap["invoices"] == [{"id": invoice["id"], "number": invoice["invoice_no"]}]
        documents = read["currencies"][0]["parties"][0]["documents"]
        billed = next(d for d in documents if d["id"] == invoice["id"])
        assert (billed["outstanding"], billed["order_overlap"]["overlap"]) == (500.0, 100.0)

    # the fixture's order invoiced for exactly what it was is not an overlap; before the invoice, nothing
    assert _aging(s, as_of="2026-06-14")["order_overlaps"] == []
