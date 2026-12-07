"""Customer statements — plan docs/plans/statements-and-aging-2026-11-30.md, phase 2.

A statement is frozen from the book's dated facts; its balances are aging's;
sending and answering are recorded steps, never an edit; a regenerated
statement keeps the one it replaces.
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

        def invoice(amount: float, day: str, due: str | None = None, currency: str = "HKD", **extra) -> dict:
            return ok(call("POST", "invoices", {
                "direction": "sales", "employee_id": clerk, "customer_id": pacific, "title": "goods",
                "invoice_date": day, "due_date": due, "status": "issued", "currency": currency,
                "items": [{"invoice_item_type": "goods", "product_name_snapshot": "goods", "amount": amount}],
                **extra}))

        def payment(direction: str, amount: float, day: str, currency: str = "HKD") -> dict:
            return ok(call("POST", "payments", {"direction": direction, "employee_id": clerk, "amount": amount,
                                                "currency": currency, "payment_date": day, "status": "paid",
                                                "customer_id": pacific}))

        def apply(payment_id: str, target: str, amount: float, **line):
            return ok(call("POST", f"payments/{payment_id}/apply", {"lines": [
                {"applied_to_type": "invoice", "applied_to_id": target, "amount_applied": amount, **line}]}), 200)

        def generate(start: str, end: str, currency: str = "HKD"):
            return call("POST", "customer-statements", {"customer_id": pacific, "currency": currency,
                                                        "period_start": start, "period_end": end})

        def net(day: str, currency: str = "HKD") -> float:
            read = ok(call("GET", "aging", side="receivable", as_of=day, party_id=pacific, currency=currency), 200)
            return read["currencies"][0]["totals"]["net"] if read["currencies"] else 0.0

        yield dict(c=c, admin=admin, call=call, ok=ok, clerk=clerk, pacific=pacific, invoice=invoice,
                   payment=payment, apply=apply, generate=generate, net=net)


def test_a_statement_adds_up_to_what_aging_says(desk) -> None:
    d = desk
    d["invoice"](1000, "2026-05-10", "2026-06-09")                       # before: brought forward
    receipt = d["payment"]("inbound", 600, "2026-05-20")
    june = d["invoice"](2500, "2026-06-05", "2026-07-05")
    d["apply"](receipt["id"], june["id"], 600)                           # applied in June, dated by June's invoice
    d["payment"]("inbound", 2000, "2026-06-25")                          # on account
    d["invoice"](700, "2026-07-02", "2026-08-01")                        # after: not on it

    statement = d["ok"](d["generate"]("2026-06-01", "2026-06-30"))
    assert statement["statement_no"].startswith("CS-") and statement["status"] == "draft"
    assert statement["opening_balance"] == d["net"]("2026-05-31") == 400.0
    assert statement["closing_balance"] == d["net"]("2026-06-30") == 900.0
    assert (statement["charged_total"], statement["credited_total"]) == (2500.0, 2000.0)
    lines = statement["items"]
    assert [(line["entity_type"], line["charge"], line["credit"], line["balance_after"]) for line in lines] == [
        ("invoice", 2500.0, 0.0, 2900.0), ("payment", 0.0, 2000.0, 900.0)], \
        "the receipt matched to a statement invoice moves nothing between them"
    assert lines[0]["due_date"] == "2026-07-05" and "Generated" in statement["basis"]

    clash = d["generate"]("2026-06-15", "2026-07-15")
    assert clash.status_code == 409 and statement["statement_no"] in clash.text
    nothing = d["generate"]("2025-01-01", "2025-01-31")
    assert nothing.status_code == 422 and "nothing to state" in nothing.text


def test_sending_and_answering_are_recorded_steps(desk) -> None:
    d = desk
    d["invoice"](1000, "2026-06-10", "2026-07-10")
    statement = d["ok"](d["generate"]("2026-06-01", "2026-06-30"))
    sid = statement["id"]
    early = d["call"]("POST", f"customer-statements/{sid}/answer", {"outcome": "confirmed", "answered_by": "Ms Lee"})
    assert early.status_code == 409 and "only a sent statement" in early.text
    sent = d["ok"](d["call"]("POST", f"customer-statements/{sid}/send", {"sent_via": "email to ap@pacific.example"}),
                   200)
    assert (sent["status"], sent["sent_via"]) == ("sent", "email to ap@pacific.example") and sent["sent_by"]
    again = d["call"]("POST", f"customer-statements/{sid}/send", {"sent_via": "post"})
    assert again.status_code == 409
    silent = d["call"]("POST", f"customer-statements/{sid}/answer", {"outcome": "disputed", "answered_by": "Ms Lee"})
    assert silent.status_code == 422 and "words" in silent.text
    disputed = d["ok"](d["call"]("POST", f"customer-statements/{sid}/answer", {
        "outcome": "disputed", "answered_by": "Ms Lee, AP", "answer": "We returned 200 of it in June"}), 200)
    assert (disputed["status"], disputed["answer"]) == ("disputed", "We returned 200 of it in June")
    refused = d["call"]("DELETE", f"customer-statements/{sid}")
    assert refused.status_code == 409 and "supersede" in refused.text

    trail = d["ok"](d["call"]("GET", "audit-logs", entity_type="customer_statement", entity_id=sid), 200)
    assert {row["action"] for row in trail} >= {"customer_statement.generated", "customer_statement.sent",
                                                 "customer_statement.disputed"}


def test_supersede_keeps_the_old_answer_and_the_lines_never_change(desk) -> None:
    d = desk
    original = d["invoice"](1000, "2026-06-10", "2026-07-10")
    first = d["ok"](d["generate"]("2026-06-01", "2026-06-30"))
    d["ok"](d["call"]("POST", f"customer-statements/{first['id']}/send", {"sent_via": "email"}), 200)
    d["ok"](d["call"]("POST", f"customer-statements/{first['id']}/answer", {
        "outcome": "disputed", "answered_by": "Ms Lee", "answer": "200 was returned"}), 200)
    # the correction: a credit note dated in the period
    d["ok"](d["call"]("POST", "invoices", {
        "direction": "sales", "employee_id": d["clerk"], "customer_id": d["pacific"], "title": "Return",
        "invoice_kind": "credit_note", "original_invoice_id": original["id"], "invoice_date": "2026-06-20",
        "status": "issued", "currency": "HKD",
        "items": [{"invoice_item_type": "goods", "product_name_snapshot": "return", "amount": -200,
                   "original_invoice_item_id": original["items"][0]["id"]}]}))
    kept = d["ok"](d["call"]("GET", f"customer-statements/{first['id']}"), 200)
    assert kept["closing_balance"] == 1000.0 and len(kept["items"]) == 1, "frozen: the credit note is not on it"

    second = d["ok"](d["call"]("POST", f"customer-statements/{first['id']}/supersede", {}))
    assert (second["supersedes_id"], second["status"], second["closing_balance"]) == (first["id"], "draft", 800.0)
    assert [line["credit"] for line in second["items"]] == [0.0, 200.0]
    old = d["ok"](d["call"]("GET", f"customer-statements/{first['id']}"), 200)
    assert (old["status"], old["answer"], old["superseded_by_id"]) == ("superseded", "200 was returned", second["id"])
    listed = d["ok"](d["call"]("GET", "customer-statements", customer_id=d["pacific"], status="draft"), 200)
    assert [row["id"] for row in listed] == [second["id"]] and "items" not in listed[0]

    assert d["call"]("DELETE", f"customer-statements/{second['id']}").status_code == 204
    assert d["call"]("GET", f"customer-statements/{second['id']}").status_code == 404


def test_a_receipt_in_one_currency_settling_another_appears_on_both(desk) -> None:
    d = desk
    usd = d["invoice"](1000, "2026-08-03", "2026-09-02", currency="USD")
    receipt = d["payment"]("inbound", 8000, "2026-08-20")
    d["apply"](receipt["id"], usd["id"], 7790, target_amount=1000, exchange_rate=0.1283697)

    in_usd = d["ok"](d["generate"]("2026-08-01", "2026-08-31", currency="USD"))
    assert in_usd["closing_balance"] == 0.0
    settled = in_usd["items"][1]
    assert (settled["entity_type"], settled["credit"]) == ("payment_application", 1000.0)
    assert "HKD 7,790.00 settled" in settled["description"] and "USD 1,000.00" in settled["description"]

    in_hkd = d["ok"](d["generate"]("2026-08-01", "2026-08-31"))
    assert [(line["entity_type"], line["charge"], line["credit"]) for line in in_hkd["items"]] == [
        ("payment", 0.0, 8000.0), ("payment_application", 7790.0, 0.0)]
    assert in_hkd["closing_balance"] == d["net"]("2026-08-31") == -210.0


def test_who_may_generate_and_read(desk) -> None:
    d = desk
    d["invoice"](100, "2026-06-10")
    reader = invite_member(d["c"], d["admin"], "ar_reader", ["invoice.read:sales", "payment.read"],
                           email="r@harbour.example", employee="Reader")
    who = {"X-API-Key": reader["X-API-Key"]}
    refused = d["call"]("POST", "customer-statements", {"customer_id": d["pacific"], "currency": "HKD",
                                                        "period_start": "2026-06-01", "period_end": "2026-06-30"},
                        who=who)
    assert refused.status_code == 403
    clerk = invite_member(d["c"], d["admin"], "ar_clerk", ["invoice.manage:sales", "payment.read"],
                          email="c@harbour.example", employee="AR clerk")
    made = d["ok"](d["call"]("POST", "customer-statements", {"customer_id": d["pacific"], "currency": "HKD",
                                                             "period_start": "2026-06-01",
                                                             "period_end": "2026-06-30"},
                             who={"X-API-Key": clerk["X-API-Key"]}))
    assert d["call"]("GET", f"customer-statements/{made['id']}", who=who).status_code == 200
    sales_only = invite_member(d["c"], d["admin"], "sales_only", ["invoice.read:sales"], email="s@harbour.example",
                               employee="Sales")
    blocked = d["call"]("GET", "customer-statements", who={"X-API-Key": sales_only["X-API-Key"]})
    assert blocked.status_code == 403 and "payment.read" in blocked.text


def test_no_write_path_changes_what_was_stated(desk) -> None:
    from fastapi import HTTPException

    from app.models import CustomerStatement, CustomerStatementItem

    d = desk
    d["invoice"](1000, "2026-06-10")
    made = d["ok"](d["generate"]("2026-06-01", "2026-06-30"))
    for change in (
        lambda db: setattr(db.get(CustomerStatementItem, _item_id(db, made["id"])), "charge", 1),
        lambda db: db.delete(db.get(CustomerStatementItem, _item_id(db, made["id"]))),
        lambda db: setattr(db.get(CustomerStatement, made["id"]), "closing_balance", 0),
    ):
        with d["c"].session_factory() as db:
            change(db)
            with pytest.raises(HTTPException) as refused:
                db.flush()
            assert refused.value.status_code == 409


def _item_id(db, statement_id: str) -> str:
    from sqlalchemy import select

    from app.models import CustomerStatementItem

    return db.scalar(select(CustomerStatementItem.id).where(CustomerStatementItem.statement_id == statement_id))


def test_drift_reports_what_changed_in_the_book_since_it_was_frozen(desk) -> None:
    d = desk
    first = d["invoice"](1000, "2026-06-10", "2026-07-10")
    d["invoice"](300, "2026-06-12", "2026-07-12")
    statement = d["ok"](d["generate"]("2026-06-01", "2026-06-30"))
    sid = statement["id"]
    clean = d["ok"](d["call"]("GET", f"customer-statements/{sid}/drift"), 200)
    assert clean["has_drift"] is False and (clean["added"], clean["removed"], clean["changed"]) == ([], [], [])

    d["ok"](d["call"]("POST", f"customer-statements/{sid}/send", {"sent_via": "email"}), 200)
    d["ok"](d["call"]("POST", f"customer-statements/{sid}/answer",
                      {"outcome": "confirmed", "answered_by": "Ms Lee", "answer": "Agreed"}), 200)
    late = d["invoice"](450, "2026-06-28", "2026-07-28")           # issued into the confirmed period
    d["ok"](d["call"]("PATCH", f"invoices/{first['id']}", {"status": "void"}), 200)
    d["invoice"](999, "2026-07-03")                                 # after the period: not drift

    drift = d["ok"](d["call"]("GET", f"customer-statements/{sid}/drift"), 200)
    assert (drift["status"], drift["has_drift"]) == ("confirmed", True)
    (added,) = drift["added"]
    assert (added["entity_id"], added["charge"], added["recorded_after_generation"]) == (late["id"], 450.0, True)
    (removed,) = drift["removed"]
    assert (removed["entity_id"], removed["charge"]) == (first["id"], 1000.0)
    assert removed["state_now"] == {"exists": True, "status": "void", "deleted": False}
    assert drift["frozen"]["closing_balance"] == 1300.0 and drift["now"]["closing_balance"] == 750.0
    assert drift["difference"] == {"opening": 0.0, "closing": -550.0}
    assert drift["now"]["closing_balance"] == d["net"]("2026-06-30"), "now is aging's"
    assert "not decided here" in drift["basis"]

    listed = d["ok"](d["call"]("GET", "customer-statements", with_drift="true"), 200)
    assert [row["has_drift"] for row in listed] == [True]
    assert "has_drift" not in d["ok"](d["call"]("GET", "customer-statements"), 200)[0]
