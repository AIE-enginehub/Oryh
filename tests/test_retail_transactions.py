"""Retail transactions & settlements: anonymous payments, nullable employee_id,
direct sales-order settlement, and 4-decimal weighing precision."""

from __future__ import annotations

import pytest

from conftest import audit_checks, invite_member, make_client, provision_tenant, run_checks


@pytest.fixture()
def retail():
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Apparel Co", email="admin@apparel.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        emp = client.post(
            "/api/v1/employees", json={"name": "Store Clerk"}, headers=admin
        ).json()["data"]["id"]
        cust = client.post(
            "/api/v1/customers", json={"name": "Member A"}, headers=admin
        ).json()["data"]["id"]
        vendor = client.post(
            "/api/v1/vendors", json={"name": "Fabric Mill"}, headers=admin
        ).json()["data"]["id"]
        product = client.post(
            "/api/v1/products",
            json={"name": "Cashmere Fabric", "product_code": "CF-01", "unit": "kg"},
            headers=admin,
        ).json()["data"]["id"]
        yield {
            "client": client,
            "admin": admin,
            "employee": emp,
            "customer": cust,
            "vendor": vendor,
            "product": product,
        }


def test_anonymous_payments_and_nullable_employee_id(retail) -> None:
    client, admin = retail["client"], retail["admin"]

    # SalesOrder, PurchaseOrder, and Payment can omit employee_id
    so = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "POS walk-in receipt",
        "status": "confirmed",
        "items": [{"line_no": 1, "product_id": retail["product"], "quantity": 1, "unit_price": 199.0}],
    })
    assert so.status_code == 201, so.text
    assert so.json()["data"]["employee_id"] is None

    po = client.post("/api/v1/purchase-orders", headers=admin, json={
        "vendor_id": retail["vendor"],
        "title": "Imported historical PO",
        "items": [{"line_no": 1, "product_id": retail["product"], "quantity": 10, "unit_price": 50.0}],
    })
    assert po.status_code == 201, po.text
    assert po.json()["data"]["employee_id"] is None

    # Anonymous inbound payment (0 counterparties, no employee_id)
    pay = client.post("/api/v1/payments", headers=admin, json={
        "direction": "inbound",
        "amount": 199.0,
        "status": "paid",
        "remarks": "POS cash walk-in",
    })
    assert pay.status_code == 201, pay.text
    pay_data = pay.json()["data"]
    assert pay_data["employee_id"] is None
    assert pay_data["customer_id"] is None
    assert pay_data["vendor_id"] is None
    assert pay_data["payee_employee_id"] is None

    # Naming two counterparties is still rejected
    bad_pay = client.post("/api/v1/payments", headers=admin, json={
        "direction": "inbound",
        "amount": 10.0,
        "customer_id": retail["customer"],
        "vendor_id": retail["vendor"],
    })
    assert bad_pay.status_code == 422, bad_pay.text


def test_direct_sales_order_settlement_for_sales_returns_and_mixed_receipts(retail) -> None:
    client, admin = retail["client"], retail["admin"]

    # 1. Anonymous retail sale settled by split anonymous payments (cash + WeChat)
    so = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "POS split tender",
        "status": "confirmed",
        "items": [{"line_no": 1, "product_id": retail["product"], "quantity": 2, "unit_price": 100.0}],
    }).json()["data"]

    p1 = client.post("/api/v1/payments", headers=admin, json={
        "direction": "inbound", "amount": 120.0, "status": "paid",
    }).json()["data"]
    p2 = client.post("/api/v1/payments", headers=admin, json={
        "direction": "inbound", "amount": 100.0, "status": "paid",
    }).json()["data"]

    a1 = client.post(f"/api/v1/payments/{p1['id']}/apply", headers=admin, json={
        "lines": [{"applied_to_type": "sales_order", "applied_to_id": so["id"], "amount_applied": 120.0}],
    })
    assert a1.status_code == 200, a1.text
    assert a1.json()["data"]["targets"][0]["applied_amount"] == 120.0
    assert a1.json()["data"]["targets"][0]["outstanding_amount"] == 80.0

    # Over-applying beyond order total is refused
    over = client.post(f"/api/v1/payments/{p2['id']}/apply", headers=admin, json={
        "lines": [{"applied_to_type": "sales_order", "applied_to_id": so["id"], "amount_applied": 90.0}],
    })
    assert over.status_code == 409, over.text

    a2 = client.post(f"/api/v1/payments/{p2['id']}/apply", headers=admin, json={
        "lines": [{"applied_to_type": "sales_order", "applied_to_id": so["id"], "amount_applied": 80.0}],
    })
    assert a2.status_code == 200, a2.text
    assert a2.json()["data"]["targets"][0]["outstanding_amount"] == 0.0

    # 2. Sales return settled directly by an outbound refund payment
    ret = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "POS return",
        "order_kind": "return",
        "original_order_id": so["id"],
        "status": "approved",
        "items": [{"line_no": 1, "product_id": retail["product"], "quantity": -1, "unit_price": 100.0}],
    }).json()["data"]

    refund = client.post("/api/v1/payments", headers=admin, json={
        "direction": "outbound", "amount": 100.0, "status": "paid",
    }).json()["data"]

    ar = client.post(f"/api/v1/payments/{refund['id']}/apply", headers=admin, json={
        "lines": [{"applied_to_type": "sales_order", "applied_to_id": ret["id"], "amount_applied": 100.0}],
    })
    assert ar.status_code == 200, ar.text
    ret_after = client.get(f"/api/v1/sales-orders/{ret['id']}", headers=admin).json()["data"]
    assert ret_after["applied_amount"] == -100.0

    # Over-refunding a return is refused
    extra_refund = client.post("/api/v1/payments", headers=admin, json={
        "direction": "outbound", "amount": 10.0, "status": "paid",
    }).json()["data"]
    over_ref = client.post(f"/api/v1/payments/{extra_refund['id']}/apply", headers=admin, json={
        "lines": [{"applied_to_type": "sales_order", "applied_to_id": ret["id"], "amount_applied": 10.0}],
    })
    assert over_ref.status_code == 409, over_ref.text

    # 3. Order already billed by an invoice refuses direct order settlement
    billed_so = client.post("/api/v1/sales-orders", headers=admin, json={
        "customer_id": retail["customer"],
        "title": "B2B invoiced order",
        "status": "confirmed",
        "items": [{"line_no": 1, "product_id": retail["product"], "quantity": 1, "unit_price": 50.0}],
    }).json()["data"]
    inv = client.post("/api/v1/invoices", headers=admin, json={
        "direction": "sales",
        "employee_id": retail["employee"],
        "customer_id": retail["customer"],
        "sales_order_id": billed_so["id"],
        "title": "Invoice for B2B order",
        "total_amount": 50.0,
        "status": "issued",
    })
    assert inv.status_code == 201, inv.text
    p_b2b = client.post("/api/v1/payments", headers=admin, json={
        "direction": "inbound", "customer_id": retail["customer"], "amount": 50.0, "status": "paid",
    }).json()["data"]
    blocked = client.post(f"/api/v1/payments/{p_b2b['id']}/apply", headers=admin, json={
        "lines": [{"applied_to_type": "sales_order", "applied_to_id": billed_so["id"], "amount_applied": 50.0}],
    })
    assert blocked.status_code == 409, blocked.text
    assert "billed by" in blocked.json()["detail"]


def test_four_decimal_weighing_precision(retail) -> None:
    client, admin = retail["client"], retail["admin"]

    so = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Weighted fabric sale",
        "items": [
            {"line_no": 1, "product_id": retail["product"], "quantity": 1.235, "unit_price": 100.0},
            {"line_no": 2, "product_id": retail["product"], "quantity": -0.3755, "unit_price": 200.0},
        ],
    })
    assert so.status_code == 201, so.text
    items = so.json()["data"]["items"]
    assert items[0]["quantity"] == 1.235
    assert items[0]["amount"] == 123.5
    assert items[1]["quantity"] == -0.3755
    assert items[1]["amount"] == -75.1

    # >4 decimals on quantity or >2 decimals on unit_price are still refused
    too_fine_qty = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Too many decimals",
        "items": [{"line_no": 1, "product_id": retail["product"], "quantity": 1.23456, "unit_price": 10.0}],
    })
    assert too_fine_qty.status_code == 422, too_fine_qty.text

    too_fine_price = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Too many price decimals",
        "items": [{"line_no": 1, "product_id": retail["product"], "quantity": 1.0, "unit_price": 10.123}],
    })
    assert too_fine_price.status_code == 422, too_fine_price.text


def test_multi_staff_sales_order_item_attributions(retail) -> None:
    client, admin = retail["client"], retail["admin"]
    emp_a = retail["employee"]
    emp_b = client.post("/api/v1/employees", json={"name": "Assistant B"}, headers=admin).json()["data"]["id"]

    # Inline attributions on create: 50% emp_a (ranked), 30% emp_b (unranked trainee), 20% unattributed
    so = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Multi-clerk POS sale",
        "items": [
            {
                "line_no": 1,
                "product_id": retail["product"],
                "quantity": 1,
                "unit_price": 300.0,
                "attributions": [
                    {"employee_id": emp_a, "share_ratio": 0.5, "share_amount": 150.0, "role": "primary"},
                    {"employee_id": emp_b, "share_ratio": 0.3, "eligible_for_ranking": False, "role": "trainee"},
                    {"attribution_status": "unattributed", "share_ratio": 0.2},
                ],
            }
        ],
    })
    assert so.status_code == 201, so.text
    order = so.json()["data"]
    item_id = order["items"][0]["id"]

    # Detail read returns attributions with resolved employee names
    detail = client.get(f"/api/v1/sales-orders/{order['id']}/detail", headers=admin)
    assert detail.status_code == 200, detail.text
    attrs = detail.json()["data"]["items"][0]["attributions"]
    assert len(attrs) == 3
    by_emp = {a["employee_id"]: a for a in attrs}
    assert by_emp[emp_a]["employee_name"] == "Store Clerk"
    assert by_emp[emp_a]["eligible_for_ranking"] is True
    assert by_emp[emp_b]["employee_name"] == "Assistant B"
    assert by_emp[emp_b]["eligible_for_ranking"] is False
    assert by_emp[None]["attribution_status"] == "unattributed"
    assert by_emp[None]["eligible_for_ranking"] is False

    # Cross-order listing filters by ranking eligibility and status
    ranked = client.get(
        "/api/v1/sales-order-item-attributions",
        params={"order_id": order["id"], "eligible_for_ranking": True},
        headers=admin,
    ).json()["data"]
    assert len(ranked) == 1 and ranked[0]["employee_id"] == emp_a

    unattr = client.get(
        "/api/v1/sales-order-item-attributions",
        params={"order_id": order["id"], "attribution_status": "unattributed"},
        headers=admin,
    ).json()["data"]
    assert len(unattr) == 1 and unattr[0]["share_ratio"] == 0.2

    # Rejects total ratio > 1, duplicate employee, and mismatched status/employee
    assert client.put(f"/api/v1/sales-order-items/{item_id}/attributions", headers=admin, json={
        "attributions": [
            {"employee_id": emp_a, "share_ratio": 0.6},
            {"employee_id": emp_b, "share_ratio": 0.5},
        ],
    }).status_code == 422
    assert client.put(f"/api/v1/sales-order-items/{item_id}/attributions", headers=admin, json={
        "attributions": [
            {"employee_id": emp_a, "share_ratio": 0.4},
            {"employee_id": emp_a, "share_ratio": 0.4},
        ],
    }).status_code == 422
    assert client.put(f"/api/v1/sales-order-items/{item_id}/attributions", headers=admin, json={
        "attributions": [
            {"attribution_status": "attributed", "share_ratio": 0.5},
        ],
    }).status_code == 422

    # Atomic replace succeeds
    replaced = client.put(f"/api/v1/sales-order-items/{item_id}/attributions", headers=admin, json={
        "attributions": [
            {"employee_id": emp_a, "share_ratio": 0.6, "share_amount": 180.0},
            {"employee_id": emp_b, "share_ratio": 0.4, "share_amount": 120.0},
        ],
    })
    assert replaced.status_code == 200, replaced.text
    assert [r["share_ratio"] for r in replaced.json()["data"]] == [0.6, 0.4]


def test_line_return_link_variance_preservation_and_bulk_import_attributions(retail) -> None:
    client, admin = retail["client"], retail["admin"]
    emp_a = retail["employee"]
    emp_b = client.post(
        "/api/v1/employees", json={"name": "Clerk B", "employee_code": "EMP-B"}, headers=admin
    ).json()["data"]["id"]

    # 1. preserve_amount_variance keeps original ERP line rounding/proration gap
    sale = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "POS order with proration gap",
        "items": [
            {
                "line_no": 1,
                "product_id": retail["product"],
                "quantity": 3,
                "unit_price": 33.33,
                "amount": 100.0,
                "preserve_amount_variance": True,
            }
        ],
    })
    assert sale.status_code == 201, sale.text
    orig_item_id = sale.json()["data"]["items"][0]["id"]
    assert sale.json()["data"]["items"][0]["amount"] == 100.0

    # 2. Return line links directly to original_order_item_id
    ret = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Line-level return",
        "order_kind": "return",
        "original_order_id": sale.json()["data"]["id"],
        "items": [
            {
                "line_no": 1,
                "product_id": retail["product"],
                "original_order_item_id": orig_item_id,
                "quantity": -1,
                "unit_price": 33.33,
                "amount": -33.34,
                "preserve_amount_variance": True,
            }
        ],
    })
    assert ret.status_code == 201, ret.text
    assert ret.json()["data"]["items"][0]["original_order_item_id"] == orig_item_id
    assert ret.json()["data"]["items"][0]["amount"] == -33.34

    # 3. Bulk sales-order import supports line attributions (by employee_id & employee_code) + variance
    imp = client.post("/api/v1/sales-orders/bulk", headers=admin, json={
        "rows": [
            {
                "order_no": "POS-IMP-001",
                "title": "Imported POS receipt",
                "status": "signed",
                "items": [
                    {
                        "line_no": 1,
                        "product_code": "CF-01",
                        "quantity": 1,
                        "unit_price": 200.0,
                        "amount": 198.5,
                        "preserve_amount_variance": True,
                        "attributions": [
                            {"employee_id": emp_a, "share_ratio": 0.5, "share_amount": 99.25},
                            {"employee_code": "EMP-B", "share_ratio": 0.5, "share_amount": 99.25, "eligible_for_ranking": False},
                        ],
                    }
                ],
            }
        ],
    })
    assert imp.status_code == 200, imp.text
    assert imp.json()["data"]["summary"]["created"] == 1, imp.json()["data"]
    imported_id = imp.json()["data"]["results"][0]["id"]
    attrs = client.get(
        "/api/v1/sales-order-item-attributions",
        params={"order_id": imported_id},
        headers=admin,
    ).json()["data"]
    assert len(attrs) == 2
    by_emp = {a["employee_id"]: a for a in attrs}
    assert by_emp[emp_a]["share_amount"] == 99.25
    assert by_emp[emp_b]["eligible_for_ranking"] is False


def test_attributions_are_read_with_their_order_and_a_replace_is_audited(retail) -> None:
    client, admin = retail["client"], retail["admin"]
    so = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Counter sale", "items": [{"line_no": 1, "product_id": retail["product"], "quantity": 1,
                                            "unit_price": 100.0, "attributions": [
                                                {"employee_id": retail["employee"], "share_ratio": 1}]}]})
    assert so.status_code == 201, so.text
    order = so.json()["data"]
    item_id = order["items"][0]["id"]
    seen = client.get("/api/v1/sales-order-item-attributions", params={"order_id": order["id"]}, headers=admin)
    assert len(seen.json()["data"]) == 1

    stranger = invite_member(client, admin, "nobody", [], email="n@apparel.example", employee="Nobody")
    hidden = client.get("/api/v1/sales-order-item-attributions", params={"order_id": order["id"]},
                        headers={"X-API-Key": stranger["X-API-Key"]})
    assert hidden.status_code == 200 and hidden.json()["data"] == [], "an order they may not read shows nothing"

    replaced = client.put(f"/api/v1/sales-order-items/{item_id}/attributions", headers=admin, json={
        "attributions": [{"employee_id": retail["employee"], "share_ratio": 0.5},
                         {"attribution_status": "unattributed", "share_ratio": 0.5}]})
    assert replaced.status_code == 200, replaced.text
    trail = client.get("/api/v1/audit-logs", headers=admin,
                       params={"entity_type": "sales_order_item", "entity_id": item_id}).json()["data"]
    entry = next(row for row in trail if row["action"] == "sales_order_item.attributions_replaced")
    assert [float(a["share_ratio"]) for a in entry["detail"]["attributions"]] == [0.5, 0.5]



def test_a_return_line_reverses_a_line_of_the_order_it_returns(retail) -> None:
    """Review 2026-12-09, finding 8: the header rule (a return reverses an
    ORDER) was not applied to lines. A return on order A accepted a line
    naming an item of order B, and an ordinary order accepted the link too."""
    client, admin, product = retail["client"], retail["admin"], retail["product"]

    def order(title: str) -> dict:
        made = client.post("/api/v1/sales-orders", headers=admin, json={
            "title": title, "items": [{"product_id": product, "quantity": 2, "unit_price": 10}]})
        assert made.status_code == 201, made.text
        return made.json()["data"]

    a, b = order("Order A"), order("Order B")
    a_line, b_line = a["items"][0]["id"], b["items"][0]["id"]

    def return_line(original_item: str, **header) -> dict:
        return {"title": "Return", "order_kind": "return", **header,
                "items": [{"product_id": product, "quantity": -1, "unit_price": 10,
                           "original_order_item_id": original_item}]}

    wrong = client.post("/api/v1/sales-orders", headers=admin,
                        json=return_line(b_line, original_order_id=a["id"]))
    assert wrong.status_code == 422 and "not of" in wrong.text, wrong.text
    headless = client.post("/api/v1/sales-orders", headers=admin, json=return_line(a_line))
    assert headless.status_code == 422 and "names no original order" in headless.text, headless.text
    on_order = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Not a return", "items": [{"product_id": product, "quantity": 1, "unit_price": 10,
                                            "original_order_item_id": a_line}]})
    assert on_order.status_code == 422 and "belongs on a return" in on_order.text, on_order.text

    ret = client.post("/api/v1/sales-orders", headers=admin,
                      json=return_line(a_line, original_order_id=a["id"]))
    assert ret.status_code == 201, ret.text
    ret_id, ret_line = ret.json()["data"]["id"], ret.json()["data"]["items"][0]["id"]

    # the standalone line writes hold the same rule
    added = client.post("/api/v1/sales-order-items", headers=admin, json={
        "order_id": ret_id, "product_id": product, "quantity": -1, "unit_price": 10,
        "original_order_item_id": b_line})
    assert added.status_code == 422, added.text
    moved = client.patch(f"/api/v1/sales-order-items/{ret_line}", headers=admin,
                         json={"original_order_item_id": b_line})
    assert moved.status_code == 422, moved.text
    plain = client.patch(f"/api/v1/sales-order-items/{a_line}", headers=admin,
                         json={"original_order_item_id": b_line})
    assert plain.status_code == 422 and "belongs on a return" in plain.text, plain.text

    # the header cannot move to another order while its lines name A's lines
    repointed = client.patch(f"/api/v1/sales-orders/{ret_id}", headers=admin,
                             json={"original_order_id": b["id"]})
    assert repointed.status_code == 422 and "clear their original_order_item_id" in repointed.text
    assert client.patch(f"/api/v1/sales-order-items/{ret_line}", headers=admin,
                        json={"original_order_item_id": None}).status_code == 200
    assert client.patch(f"/api/v1/sales-orders/{ret_id}", headers=admin,
                        json={"original_order_id": b["id"]}).status_code == 200

    # rows written before the rule are the audit's to report, not the API's to rewrite
    from sqlalchemy import text

    checks = audit_checks("return lines")
    assert run_checks(client.session_factory, checks) == {
        "return lines name a line of the order their return reverses": 0}
    with client.session_factory() as db:
        db.execute(text("update sales_order_items set original_order_item_id = :b where id = :a"),
                   {"a": a_line.replace("-", ""), "b": b_line.replace("-", "")})
        db.commit()
    assert run_checks(client.session_factory, checks) == {
        "return lines name a line of the order their return reverses": 1}
