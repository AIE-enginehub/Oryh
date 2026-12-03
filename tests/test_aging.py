"""Receivables and payables aging — plan docs/plans/statements-and-aging-2026-11-30.md, phase 1.

Who owes what, and how late, on any day: worked out from dated facts, per
currency, never converted; nothing without a due date is overdue; whom to
chase is the agent's.
"""

from __future__ import annotations

import pytest

from conftest import invite_member, make_client, provision_tenant


@pytest.fixture()
def desk():
    with make_client([]) as c:
        t = provision_tenant(c, company_name="Harbour Trading", email="owner@harbour.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}

        def call(method: str, path: str, body: dict | None = None, who: dict | None = None, **params):
            return c.request(method, f"/api/v1/{path}", headers=who or admin, json=body, params=params or None)

        def ok(response, code=201):
            assert response.status_code == code, response.text
            return response.json()["data"] if response.content else None

        clerk = ok(call("POST", "employees", {"name": "Clerk"}))["id"]
        pacific = ok(call("POST", "customers", {"name": "Pacific Imports"}))["id"]
        lantau = ok(call("POST", "customers", {"name": "Lantau Retail"}))["id"]
        vendor = ok(call("POST", "vendors", {"name": "Shenzhen Parts"}))["id"]

        def invoice(customer: str, amount: float, day: str, due: str | None, currency: str = "HKD",
                    direction: str = "sales", **extra) -> dict:
            party = {"customer_id": customer} if direction == "sales" else {"vendor_id": customer}
            return ok(call("POST", "invoices", {
                "direction": direction, "employee_id": clerk, "title": "goods", "invoice_date": day,
                "due_date": due, "status": "issued", "currency": currency, **party,
                "items": [{"invoice_item_type": "goods", "product_name_snapshot": "goods", "amount": amount}],
                **extra}))

        def payment(direction: str, amount: float, day: str, currency: str = "HKD", **party) -> dict:
            return ok(call("POST", "payments", {"direction": direction, "employee_id": clerk, "amount": amount,
                                                "currency": currency, "payment_date": day, "status": "paid",
                                                **party}))

        def apply(payment_id: str, target: str, amount: float, kind: str = "invoice", **line):
            return ok(call("POST", f"payments/{payment_id}/apply", {"lines": [
                {"applied_to_type": kind, "applied_to_id": target, "amount_applied": amount, **line}]}), 200)

        def aging(who: dict | None = None, **params):
            return ok(call("GET", "aging", who=who, **params), 200)

        yield dict(c=c, admin=admin, call=call, ok=ok, clerk=clerk, pacific=pacific, lantau=lantau, vendor=vendor,
                   invoice=invoice, payment=payment, apply=apply, aging=aging)


def _party(result: dict, currency: str, party_id: str) -> dict:
    block = next(b for b in result["currencies"] if b["currency"] == currency)
    return next(p for p in block["parties"] if p["party_id"] == party_id)


def test_buckets_by_days_past_due_and_no_due_date_is_never_overdue(desk) -> None:
    d = desk
    d["invoice"](d["pacific"], 1000, "2026-05-01", "2026-07-15")   # not due on 06-30
    d["invoice"](d["pacific"], 200, "2026-05-01", "2026-06-30")    # due today: not due
    d["invoice"](d["pacific"], 300, "2026-04-01", "2026-06-10")    # 20 days
    d["invoice"](d["pacific"], 400, "2026-03-01", "2026-04-17")    # 74 days
    d["invoice"](d["pacific"], 500, "2026-01-01", "2026-02-01")    # 149 days
    d["invoice"](d["pacific"], 600, "2026-01-01", None)            # no agreed term
    d["invoice"](d["lantau"], 50, "2026-06-01", "2026-06-29")      # 1 day
    d["invoice"](d["lantau"], 70, "2026-07-01", "2026-07-02")      # dated after the day: not yet billed

    result = d["aging"](side="receivable", as_of="2026-06-30")
    assert result["buckets"] == ["not_due", "1-30", "31-60", "61-90", "over_90"]
    hkd = result["currencies"][0]
    assert hkd["totals"] == {"not_due": 1200.0, "1-30": 350.0, "31-60": 0.0, "61-90": 400.0, "over_90": 500.0,
                             "no_due_date": 600.0, "credits": 0.0, "net": 3050.0}
    pacific = _party(result, "HKD", d["pacific"])
    assert (pacific["name"], pacific["oldest_days_past_due"]) == ("Pacific Imports", 149)
    by_amount = {doc["billed"]: (doc["days_past_due"], doc["bucket"]) for doc in pacific["documents"]}
    assert by_amount[200.0] == (0, "not_due") and by_amount[600.0] == (None, "no_due_date")
    assert by_amount[400.0] == (74, "61-90")
    assert [p["party_id"] for p in hkd["parties"]] == [d["pacific"], d["lantau"]], "largest net first"

    written_off = d["invoice"](d["lantau"], 900, "2025-01-01", "2025-02-01")
    d["ok"](d["call"]("PATCH", f"invoices/{written_off['id']}", {"status": "written_off"}), 200)
    with_it = d["aging"](side="receivable", as_of="2026-06-30")
    assert with_it["currencies"][0]["totals"]["over_90"] == 1400.0, "a state from issue on counts by default"
    without = d["aging"](side="receivable", as_of="2026-06-30", exclude_status="written_off")
    assert (without["currencies"][0]["totals"]["over_90"], without["excluded_statuses"]) == (500.0, ["written_off"])

    custom = d["aging"](side="receivable", as_of="2026-06-30", buckets="15,45", detail="false")
    assert custom["buckets"] == ["not_due", "1-15", "16-45", "over_45"]
    assert custom["currencies"][0]["totals"]["16-45"] == 300.0
    assert "documents" not in custom["currencies"][0]["parties"][0]
    for bad in ("60,30", "0,30", "a", "1,2,3,4,5,6,7"):
        response = d["call"]("GET", "aging", side="receivable", buckets=bad)
        assert response.status_code == 422, bad


def test_a_past_day_reads_as_it_stood_and_today_agrees_with_the_running_totals(desk) -> None:
    d = desk
    invoice = d["invoice"](d["pacific"], 1000, "2026-03-01", "2026-03-31")
    receipt = d["payment"]("inbound", 1500, "2026-07-10", customer_id=d["pacific"])
    d["apply"](receipt["id"], invoice["id"], 1000)

    june = d["aging"](side="receivable", as_of="2026-06-30")
    assert june["currencies"][0]["totals"]["over_90"] == 1000.0, "a payment after the day does not count"
    assert june["currencies"][0]["totals"]["credits"] == 0.0, "nor does its unapplied rest"

    today = d["aging"](side="receivable")
    pacific = _party(today, "HKD", d["pacific"])
    assert pacific["totals"]["credits"] == -500.0 and pacific["totals"]["net"] == -500.0
    (doc,) = pacific["documents"]
    assert (doc["type"], doc["outstanding"], doc["bucket"]) == ("payment", -500.0, "credits")
    listed = d["ok"](d["call"]("GET", "invoices", direction="sales", outstanding="true"), 200)
    assert listed == [], "today's read agrees with the running totals"
    detail = d["ok"](d["call"]("GET", f"payments/{receipt['id']}"), 200)
    assert detail["applied_amount"] == 1000.0


def test_open_credit_notes_are_credits_and_offsets_reduce_the_invoice(desk) -> None:
    d = desk
    original = d["invoice"](d["pacific"], 1000, "2026-03-01", "2026-03-31")
    note = d["ok"](d["call"]("POST", "invoices", {
        "direction": "sales", "employee_id": d["clerk"], "customer_id": d["pacific"], "title": "Return",
        "invoice_kind": "credit_note", "original_invoice_id": original["id"], "invoice_date": "2026-04-02",
        "status": "issued", "currency": "HKD",
        "items": [{"invoice_item_type": "goods", "product_name_snapshot": "return", "amount": -300,
                   "original_invoice_item_id": original["items"][0]["id"]}]}))
    before = _party(d["aging"](side="receivable"), "HKD", d["pacific"])["totals"]
    assert (before["credits"], before["net"]) == (-300.0, 700.0)
    d["ok"](d["call"]("POST", f"invoices/{note['id']}/offsets", {"invoice_id": original["id"], "amount": 200}))
    after = _party(d["aging"](side="receivable"), "HKD", d["pacific"])["totals"]
    assert (after["credits"], after["net"]) == (-100.0, 700.0)
    assert after["over_90"] + after["61-90"] + after["31-60"] + after["1-30"] == 800.0


def test_currencies_never_mix_and_a_cross_currency_settlement_counts_at_its_target(desk) -> None:
    d = desk
    usd = d["invoice"](d["pacific"], 1000, "2026-08-03", "2026-09-02", currency="USD")
    d["invoice"](d["pacific"], 500, "2026-08-03", "2026-09-02")
    receipt = d["payment"]("inbound", 8000, "2026-08-20", customer_id=d["pacific"])
    d["apply"](receipt["id"], usd["id"], 3895, target_amount=500, exchange_rate=0.12836970)

    result = d["aging"](side="receivable", as_of="2026-08-31")
    assert [b["currency"] for b in result["currencies"]] == ["HKD", "USD"]
    usd_party = _party(result, "USD", d["pacific"])
    assert usd_party["totals"]["not_due"] == 500.0, "the invoice is reduced by target_amount, in USD"
    hkd_party = _party(result, "HKD", d["pacific"])
    assert (hkd_party["totals"]["not_due"], hkd_party["totals"]["credits"]) == (500.0, -4105.0), \
        "the receipt's rest stays in HKD"
    only_usd = d["aging"](side="receivable", as_of="2026-08-31", currency="usd")
    assert [b["currency"] for b in only_usd["currencies"]] == ["USD"]


def test_the_payable_side_reads_vendors_and_employees_never_payslips(desk) -> None:
    d = desk
    d["invoice"](d["vendor"], 2000, "2026-06-01", "2026-06-20", direction="purchase")
    prepaid = d["payment"]("outbound", 300, "2026-06-05", vendor_id=d["vendor"])
    staff = d["ok"](d["call"]("POST", "employees", {"name": "Staff"}))["id"]
    d["ok"](d["call"]("POST", "invoices", {
        "direction": "payroll", "employee_id": d["clerk"], "payee_employee_id": staff, "title": "June pay",
        "period_start": "2026-06-01", "period_end": "2026-06-30", "invoice_date": "2026-06-28",
        "status": "issued", "items": [
            {"invoice_item_type": "payroll_salary", "product_name_snapshot": "salary", "amount": 9000,
             "notes": "monthly salary 9000.00"}]}))
    claim = d["ok"](d["call"]("POST", "expense-claims", {"employee_id": staff, "title": "Taxi",
                                                         "claim_date": "2026-06-10", "currency": "HKD"}))
    d["ok"](d["call"]("POST", "expense-items", {"claim_id": claim["id"], "employee_id": staff,
                                                "expense_date": "2026-06-09", "amount": 120}))
    d["ok"](d["call"]("POST", f"expense-claims/{claim['id']}/submit", {}), 200)
    d["ok"](d["call"]("POST", "approval-records", {
        "entity_type": "expense_claim", "entity_id": claim["id"], "action": "approved", "approver_id": "mgr",
        "approver_role": "manager", "source": "ai", "sequence_no": 2}))
    d["ok"](d["call"]("PATCH", f"expense-claims/{claim['id']}", {"status": "approved"}), 200)

    result = d["aging"](side="payable", as_of="2026-06-30")
    vendor = _party(result, "HKD", d["vendor"])
    assert (vendor["totals"]["1-30"], vendor["totals"]["credits"], vendor["totals"]["net"]) == (2000.0, -300.0, 1700.0)
    assert any(doc["id"] == prepaid["id"] for doc in vendor["documents"])
    employee = _party(result, "HKD", staff)
    assert employee["party_type"] == "employee"
    assert [(doc["type"], doc["outstanding"], doc["bucket"]) for doc in employee["documents"]] == \
        [("expense_claim", 120.0, "no_due_date")], "the claim, never the payslip"


def test_who_may_read_and_what_is_left_out(desk) -> None:
    d = desk
    d["invoice"](d["pacific"], 100, "2026-06-01", "2026-06-20")
    d["payment"]("inbound", 40, "2026-06-05", customer_id=d["pacific"])

    sales = invite_member(d["c"], d["admin"], "ar_reader", ["invoice.read:sales"], email="ar@harbour.example",
                          employee="AR")
    who = {"X-API-Key": sales["X-API-Key"]}
    read = d["aging"](who=who, side="receivable", as_of="2026-06-30")
    assert read["credits_omitted"] is True and "unapplied payments (needs payment.read)" in read["omitted"]
    assert read["currencies"][0]["totals"]["credits"] == 0.0
    refused = d["call"]("GET", "aging", who=who, side="payable")
    assert refused.status_code == 403 and "invoice.read:purchase" in refused.text

    full = invite_member(d["c"], d["admin"], "ar_full", ["invoice.read:sales", "payment.read"],
                         email="ar2@harbour.example", employee="AR2")
    read = d["aging"](who={"X-API-Key": full["X-API-Key"]}, side="receivable", as_of="2026-06-30")
    assert read["credits_omitted"] is False and read["currencies"][0]["totals"]["net"] == 60.0

    stranger = invite_member(d["c"], d["admin"], "nobody", [], email="n@harbour.example", employee="Nobody")
    assert d["call"]("GET", "aging", who={"X-API-Key": stranger["X-API-Key"]}, side="receivable").status_code == 403


def test_a_prepayment_matched_later_stays_a_credit_until_the_invoice_is_billed(desk) -> None:
    d = desk
    prepaid = d["payment"]("inbound", 800, "2026-01-10", customer_id=d["lantau"])
    invoice = d["invoice"](d["lantau"], 800, "2026-03-01", "2026-03-31")
    d["apply"](prepaid["id"], invoice["id"], 800)
    february = _party(d["aging"](side="receivable", as_of="2026-02-15"), "HKD", d["lantau"])["totals"]
    assert (february["credits"], february["net"]) == (-800.0, -800.0), \
        "a settlement never counts before the invoice it settles — on either side"
    march = d["aging"](side="receivable", as_of="2026-03-15")
    assert march["currencies"] == [], "billed and settled on the same day: nothing open"
