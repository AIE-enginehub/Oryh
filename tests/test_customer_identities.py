"""Multi-source customer identities (CRM, Weimob, Bojun), evidenced revocable
cross-source links, and order-to-identity retention."""

from __future__ import annotations

import pytest

from conftest import make_client, provision_tenant


@pytest.fixture()
def members():
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Omnichannel Brand", email="crm@brand.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        cust = client.post(
            "/api/v1/customers",
            json={"name": "Alice Wang", "customer_kind": "person", "phone": "13800138000"},
            headers=admin,
        ).json()["data"]["id"]
        product = client.post(
            "/api/v1/products",
            json={"name": "Cashmere Sweater", "product_code": "CS-01"},
            headers=admin,
        ).json()["data"]["id"]
        yield {"client": client, "admin": admin, "customer": cust, "product": product}


def test_independent_source_identities_evidenced_links_revocation_and_orders(members) -> None:
    client, admin = members["client"], members["admin"]

    # 1. Import independent CRM, Weimob, and Bojun identities without overwriting each other
    imp = client.post("/api/v1/customer-identities/import", headers=admin, json={
        "rows": [
            {
                "source": "crm",
                "external_id": "CRM-1001",
                "identity_kind": "member_id",
                "customer_id": members["customer"],
                "display_name": "Alice CRM",
                "phone": "13800138000",
            },
            {
                "source": "weimob",
                "external_id": "WID-8899",
                "identity_kind": "openid",
                "display_name": "Alice Weimob",
                "phone": "13800138000",
                "union_id": "wx_union_alice",
            },
            {
                "source": "bojun",
                "external_id": "BJ-VIP-77",
                "identity_kind": "vip_card",
                "display_name": "Alice Store VIP",
                "phone": "13800138000",
                "card_no": "VIP20260077",
            },
        ],
    })
    assert imp.status_code == 200, imp.text
    assert imp.json()["data"]["created"] == 3

    listed = client.get("/api/v1/customer-identities", params={"phone": "13800138000"}, headers=admin).json()["data"]
    by_source = {row["source"]: row for row in listed}
    assert set(by_source) == {"crm", "weimob", "bojun"}
    crm_id = by_source["crm"]["id"]
    weimob_id = by_source["weimob"]["id"]
    bojun_id = by_source["bojun"]["id"]

    # 2. Record orders tagged to their original source identities
    so_weimob = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Weimob mini-program order",
        "customer_identity_id": weimob_id,
        "total_amount": 599.0,
        "items": [{"line_no": 1, "product_id": members["product"], "quantity": 1, "unit_price": 599.0}],
    })
    assert so_weimob.status_code == 201, so_weimob.text
    assert so_weimob.json()["data"]["customer_identity_id"] == weimob_id
    assert so_weimob.json()["data"]["customer_name_snapshot"] == "Alice Weimob"

    so_bojun = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Bojun POS store order",
        "customer_identity_id": bojun_id,
        "total_amount": 899.0,
        "items": [{"line_no": 1, "product_id": members["product"], "quantity": 1, "unit_price": 899.0}],
    })
    assert so_bojun.status_code == 201, so_bojun.text

    # 3. Create evidenced cross-source links: CRM <-> Weimob, Weimob <-> Bojun
    l1 = client.post("/api/v1/customer-identity-links", headers=admin, json={
        "left_identity_id": crm_id,
        "right_identity_id": weimob_id,
        "evidence_type": "phone_exact",
        "confidence": 0.9,
        "evidence": {"phone": "13800138000", "rule": "exact_phone_v1"},
    })
    assert l1.status_code == 201, l1.text

    l2 = client.post("/api/v1/customer-identity-links", headers=admin, json={
        "left_identity_id": weimob_id,
        "right_identity_id": bojun_id,
        "evidence_type": "phone_exact",
        "confidence": 0.85,
        "evidence": {"phone": "13800138000", "card_no": "VIP20260077"},
    })
    assert l2.status_code == 201, l2.text
    l2_id = l2.json()["data"]["id"]

    # Duplicate active link (even reversed order) is refused with 409
    dup = client.post("/api/v1/customer-identity-links", headers=admin, json={
        "left_identity_id": bojun_id,
        "right_identity_id": weimob_id,
        "evidence_type": "manual_verified",
    })
    assert dup.status_code == 409, dup.text

    # Self-link is refused with 422
    assert client.post("/api/v1/customer-identity-links", headers=admin, json={
        "left_identity_id": crm_id,
        "right_identity_id": crm_id,
        "evidence_type": "manual_verified",
    }).status_code == 422

    # 4. Graph resolution from CRM expands across Weimob + Bojun and gathers both orders
    graph = client.get(f"/api/v1/customer-identities/{crm_id}/resolved", headers=admin).json()["data"]
    assert {i["source"] for i in graph["identities"]} == {"crm", "weimob", "bojun"}
    assert len(graph["active_links"]) == 2
    assert {o["order_id"] for o in graph["orders"]} == {
        so_weimob.json()["data"]["id"],
        so_bojun.json()["data"]["id"],
    }

    # 5. Revoke Weimob <-> Bojun link with reason: Bojun detaches, orders keep their original identities
    rev = client.post(
        f"/api/v1/customer-identity-links/{l2_id}/revoke",
        headers=admin,
        json={"revoke_reason": "Phone number reassigned to another customer"},
    )
    assert rev.status_code == 200, rev.text
    assert rev.json()["data"]["status"] == "revoked"
    assert rev.json()["data"]["revoked_at"] is not None

    graph_after = client.get(f"/api/v1/customer-identities/{crm_id}/resolved", headers=admin).json()["data"]
    assert {i["source"] for i in graph_after["identities"]} == {"crm", "weimob"}
    assert {o["order_id"] for o in graph_after["orders"]} == {so_weimob.json()["data"]["id"]}

    bojun_graph = client.get(f"/api/v1/customer-identities/{bojun_id}/resolved", headers=admin).json()["data"]
    assert {i["source"] for i in bojun_graph["identities"]} == {"bojun"}
    assert {o["order_id"] for o in bojun_graph["orders"]} == {so_bojun.json()["data"]["id"]}
