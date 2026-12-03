"""Transfer requests vs actual stock transfers, two-stage stock posting,
in-transit variance preservation, and external document links."""

from __future__ import annotations

import pytest

from conftest import invite_member, make_client, provision_tenant


@pytest.fixture()
def warehouse():
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Fashion Brand", email="ops@fashion.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        product = client.post(
            "/api/v1/products",
            json={"name": "Down Jacket", "product_code": "DJ-01"},
            headers=admin,
        ).json()["data"]["id"]
        sku = client.post(
            "/api/v1/product-skus",
            json={"product_id": product, "sku_code": "DJ-01-BLK-M", "variant_attrs": {"color": "Black", "size": "M"}},
            headers=admin,
        ).json()["data"]["id"]
        # Seed 20 units in Central Warehouse
        seed = client.post(
            "/api/v1/inventory-items",
            json={
                "product_id": product,
                "sku_id": sku,
                "facility": "Central Warehouse",
                "initial_quantity": 20,
            },
            headers=admin,
        )
        assert seed.status_code == 201, seed.text
        yield {"client": client, "admin": admin, "product": product, "sku": sku}


def test_transfer_request_and_two_stage_actual_transfer_with_variance(warehouse) -> None:
    client, admin = warehouse["client"], warehouse["admin"]

    # Same-facility request is refused
    same = client.post("/api/v1/transfer-requests", headers=admin, json={
        "from_facility": "Central Warehouse",
        "to_facility": "Central Warehouse",
        "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "requested_quantity": 5}],
    })
    assert same.status_code == 422, same.text

    # 1. Create transfer request (demand/plan only, no stock movement)
    req_resp = client.post("/api/v1/transfer-requests", headers=admin, json={
        "from_facility": "Central Warehouse",
        "to_facility": "Shanghai Store A",
        "request_date": "2026-11-28",
        "expected_date": "2026-11-30",
        "status": "approved",
        "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "requested_quantity": 10}],
    })
    assert req_resp.status_code == 201, req_resp.text
    req = req_resp.json()["data"]
    assert req["request_no"].startswith("TR-")
    assert req["request_date"] == "2026-11-28"
    req_item_id = req["items"][0]["id"]

    # 2. First partial actual transfer (ship 6 of 10, receive 5 — 1 unit shortage preserved)
    tr_resp = client.post("/api/v1/stock-transfers", headers=admin, json={
        "transfer_request_id": req["id"],
        "transfer_date": "2026-11-29",
        "carrier": "SF Express",
        "tracking_no": "SF-TR-001",
        "items": [
            {
                "product_id": warehouse["product"],
                "sku_id": warehouse["sku"],
                "transfer_request_item_id": req_item_id,
                "quantity": 6,
            }
        ],
    })
    assert tr_resp.status_code == 201, tr_resp.text
    tr = tr_resp.json()["data"]
    assert tr["transfer_no"].startswith("ST-")
    assert tr["from_facility"] == "Central Warehouse"
    assert tr["to_facility"] == "Shanghai Store A"
    tr_item_id = tr["items"][0]["id"]

    # Request fulfilled_quantity updated to 6
    req_after = client.get(f"/api/v1/transfer-requests/{req['id']}", headers=admin).json()["data"]
    assert req_after["items"][0]["fulfilled_quantity"] == 6.0

    # 3. Post outbound: deducts 6 from Central Warehouse and marks in_transit
    out_resp = client.post(f"/api/v1/stock-transfers/{tr['id']}/post-outbound", headers=admin)
    assert out_resp.status_code == 200, out_resp.text
    assert out_resp.json()["data"]["status"] == "in_transit"
    assert out_resp.json()["data"]["outbound_posted_at"] is not None
    assert out_resp.json()["data"]["inbound_posted_at"] is None

    # Idempotence: second outbound post is refused
    assert client.post(f"/api/v1/stock-transfers/{tr['id']}/post-outbound", headers=admin).status_code == 409

    # Appears in in_transit_only query
    in_transit = client.get(
        "/api/v1/stock-transfers", params={"in_transit_only": True}, headers=admin
    ).json()["data"]
    assert [row["id"] for row in in_transit] == [tr["id"]]

    # 4. Post inbound with shortage (only 5 of 6 arrived)
    in_resp = client.post(f"/api/v1/stock-transfers/{tr['id']}/post-inbound", headers=admin, json={
        "lines": [{"transfer_item_id": tr_item_id, "received_quantity": 5}],
    })
    assert in_resp.status_code == 200, in_resp.text
    in_data = in_resp.json()["data"]
    assert in_data["status"] == "received"
    assert in_data["inbound_posted_at"] is not None
    assert in_data["items"][0]["quantity"] == 6.0
    assert in_data["items"][0]["received_quantity"] == 5.0

    # Idempotence: second inbound post is refused
    assert client.post(f"/api/v1/stock-transfers/{tr['id']}/post-inbound", headers=admin).status_code == 409

    # Verify inventory positions: Central Warehouse 20 - 6 = 14; Shanghai Store A = 5
    inv = client.get("/api/v1/inventory-items", headers=admin).json()["data"]
    by_fac = {row["facility"]: row["quantity_on_hand"] for row in inv}
    assert by_fac["Central Warehouse"] == 14.0
    assert by_fac["Shanghai Store A"] == 5.0

    # No longer in transit
    assert client.get(
        "/api/v1/stock-transfers", params={"in_transit_only": True}, headers=admin
    ).json()["data"] == []


def test_historical_transfer_import_and_external_links(warehouse) -> None:
    client, admin = warehouse["client"], warehouse["admin"]

    # Historical closed transfer without prior request and without posting live stock
    hist = client.post("/api/v1/stock-transfers", headers=admin, json={
        "transfer_no": "BJ-DB-20251001-01",
        "from_facility": "Central Warehouse",
        "to_facility": "Beijing Store B",
        "transfer_date": "2025-10-01",
        "status": "closed",
        "items": [
            {
                "product_id": warehouse["product"],
                "sku_id": warehouse["sku"],
                "quantity": 3.5,
                "received_quantity": 3.5,
            }
        ],
    })
    assert hist.status_code == 201, hist.text
    tr = hist.json()["data"]
    assert tr["status"] == "closed"
    assert tr["outbound_posted_at"] is None
    assert tr["inbound_posted_at"] is None

    # Live stock untouched (still 20)
    inv = client.get("/api/v1/inventory-items", headers=admin).json()["data"]
    assert [row["quantity_on_hand"] for row in inv if row["facility"] == "Central Warehouse"] == [20.0]

    # Link external ERP document number
    link = client.post("/api/v1/external-document-links", headers=admin, json={
        "source": "bojun",
        "external_kind": "stock_transfer",
        "external_no": "BJ-DB-20251001-01",
        "entity_type": "stock_transfer",
        "entity_id": tr["id"],
    })
    assert link.status_code == 201, link.text


def test_transfers_are_read_with_stock_and_every_write_is_audited(warehouse) -> None:
    client, admin = warehouse["client"], warehouse["admin"]
    created = client.post("/api/v1/stock-transfers", headers=admin, json={
        "from_facility": "Central Warehouse", "to_facility": "Shanghai Store A",
        "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "quantity": 2}]})
    assert created.status_code == 201, created.text
    transfer = created.json()["data"]
    for step in ("post-outbound", "post-inbound"):
        moved = client.post(f"/api/v1/stock-transfers/{transfer['id']}/{step}", headers=admin)
        assert moved.status_code == 200, moved.text
    assert client.patch(f"/api/v1/stock-transfers/{transfer['id']}", headers=admin,
                        json={"carrier": "SF Express"}).status_code == 200
    trail = client.get("/api/v1/audit-logs", headers=admin,
                       params={"entity_type": "stock_transfer", "entity_id": transfer["id"]}).json()["data"]
    assert {row["action"] for row in trail} >= {
        "stock_transfer.created", "stock_transfer.outbound_posted", "stock_transfer.inbound_posted",
        "stock_transfer.updated"}

    nobody = invite_member(client, admin, "nobody", [], email="n@fashion.example", employee="Nobody")
    for path in ("stock-transfers", f"stock-transfers/{transfer['id']}", "transfer-requests"):
        refused = client.get(f"/api/v1/{path}", headers={"X-API-Key": nobody["X-API-Key"]})
        assert refused.status_code == 403 and "inventory.read" in refused.text, path
    reader = invite_member(client, admin, "stock_reader", ["inventory.read"], email="r@fashion.example",
                           employee="Reader")
    listed = client.get("/api/v1/stock-transfers", headers={"X-API-Key": reader["X-API-Key"]})
    assert listed.status_code == 200 and len(listed.json()["data"]) == 1

