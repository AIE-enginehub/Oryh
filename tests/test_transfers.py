"""Transfer requests vs actual stock transfers, two-stage stock posting,
in-transit variance preservation, and external document links."""

from __future__ import annotations

import pytest

from conftest import audit_checks, invite_member, make_client, provision_tenant, run_checks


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

    # A draft transfer sends nothing: the request has had nothing fulfilled yet
    req_after = client.get(f"/api/v1/transfer-requests/{req['id']}", headers=admin).json()["data"]
    assert req_after["items"][0]["fulfilled_quantity"] == 0.0

    # 3. Post outbound: deducts 6 from Central Warehouse. The status is the
    # caller's word, so posting leaves it alone; `in_transit` reads the ledger.
    out_resp = client.post(f"/api/v1/stock-transfers/{tr['id']}/post-outbound", headers=admin)
    assert out_resp.status_code == 200, out_resp.text
    assert out_resp.json()["data"]["status"] == "draft"
    assert out_resp.json()["data"]["in_transit"] is True
    assert out_resp.json()["data"]["shipped_at"] is None
    assert out_resp.json()["data"]["outbound_posted_at"] is not None
    assert out_resp.json()["data"]["inbound_posted_at"] is None
    req_after = client.get(f"/api/v1/transfer-requests/{req['id']}", headers=admin).json()["data"]
    assert req_after["items"][0]["fulfilled_quantity"] == 6.0
    assert req_after["items"][0]["received_quantity"] == 0.0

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
    assert in_data["status"] == "draft" and in_data["in_transit"] is False
    assert in_data["inbound_posted_at"] is not None
    assert in_data["items"][0]["quantity"] == 6.0
    assert in_data["items"][0]["received_quantity"] == 5.0

    # Idempotence: second inbound post is refused
    assert client.post(f"/api/v1/stock-transfers/{tr['id']}/post-inbound", headers=admin).status_code == 409

    req_after = client.get(f"/api/v1/transfer-requests/{req['id']}", headers=admin).json()["data"]
    assert req_after["items"][0]["fulfilled_quantity"] == 6.0
    assert req_after["items"][0]["received_quantity"] == 5.0
    assert req_after["items"][0]["over_fulfilled_by"] == 0.0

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
    for step, body in (("post-outbound", None), ("post-inbound", {"received_in_full": True})):
        moved = client.post(f"/api/v1/stock-transfers/{transfer['id']}/{step}", headers=admin, json=body)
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



def test_inbound_waits_for_outbound(warehouse) -> None:
    """Receiving what was never sent would create stock from nothing
    (review 2026-12-09, finding 2)."""
    client, admin = warehouse["client"], warehouse["admin"]
    tr = client.post("/api/v1/stock-transfers", headers=admin, json={
        "from_facility": "Central Warehouse",
        "to_facility": "Shanghai Store A",
        "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "quantity": 6}],
    }).json()["data"]

    early = client.post(f"/api/v1/stock-transfers/{tr['id']}/post-inbound", headers=admin)
    assert early.status_code == 409, early.text
    assert "post-outbound first" in early.json()["detail"]
    inv = client.get("/api/v1/inventory-items", headers=admin).json()["data"]
    assert {row["facility"]: row["quantity_on_hand"] for row in inv} == {"Central Warehouse": 20.0}
    after = client.get(f"/api/v1/stock-transfers/{tr['id']}", headers=admin).json()["data"]
    assert after["inbound_posted_at"] is None and after["items"][0]["received_quantity"] is None

    assert client.post(f"/api/v1/stock-transfers/{tr['id']}/post-outbound", headers=admin).status_code == 200
    assert client.post(f"/api/v1/stock-transfers/{tr['id']}/post-inbound", headers=admin,
                       json={"received_in_full": True}).status_code == 200
    inv = client.get("/api/v1/inventory-items", headers=admin).json()["data"]
    assert {row["facility"]: row["quantity_on_hand"] for row in inv} == {
        "Central Warehouse": 14.0, "Shanghai Store A": 6.0,
    }


def _positions(client, admin) -> dict:
    inv = client.get("/api/v1/inventory-items", headers=admin).json()["data"]
    return {row["facility"]: row["quantity_on_hand"] for row in inv}


def _transfer(warehouse, quantity: float = 5, **extra) -> dict:
    client, admin = warehouse["client"], warehouse["admin"]
    created = client.post("/api/v1/stock-transfers", headers=admin, json={
        "from_facility": "Central Warehouse", "to_facility": "Shanghai Store A",
        "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "quantity": quantity,
                   **extra}],
    })
    assert created.status_code == 201, created.text
    return created.json()["data"]


def test_goods_in_transit_come_back_before_a_cancel(warehouse) -> None:
    """A cancelled transfer moves no stock, so a posted one is reversed
    first; nothing reversed is in transit (review 2026-12-09, finding 3)."""
    client, admin = warehouse["client"], warehouse["admin"]
    tr = _transfer(warehouse)
    base = f"/api/v1/stock-transfers/{tr['id']}"

    # nothing posted yet: nothing to reverse, and a draft may be cancelled freely
    assert client.post(f"{base}/reverse-outbound", headers=admin).status_code == 409

    assert client.post(f"{base}/post-outbound", headers=admin).status_code == 200
    refused = client.patch(base, headers=admin, json={"status": "cancelled"})
    assert refused.status_code == 409 and "reverse-outbound" in refused.json()["detail"], refused.text
    assert client.get(base, headers=admin).json()["data"]["status"] == "draft"

    back = client.post(f"{base}/reverse-outbound", headers=admin)
    assert back.status_code == 200, back.text
    data = back.json()["data"]
    assert data["outbound_reversed_at"] is not None and data["in_transit"] is False
    assert data["status"] == "draft", "reversing records the goods, the status stays the caller's"
    assert _positions(client, admin) == {"Central Warehouse": 20.0}
    assert client.post(f"{base}/reverse-outbound", headers=admin).status_code == 409
    assert client.post(f"{base}/post-inbound", headers=admin, json={"received_in_full": True}).status_code == 409
    assert client.post(f"{base}/post-outbound", headers=admin).status_code == 409

    cancelled = client.patch(base, headers=admin, json={"status": "cancelled"})
    assert cancelled.status_code == 200, cancelled.text
    assert client.get("/api/v1/stock-transfers", params={"in_transit_only": True}, headers=admin).json()["data"] == []
    trail = client.get("/api/v1/audit-logs", headers=admin,
                       params={"entity_type": "stock_transfer", "entity_id": tr["id"]}).json()["data"]
    assert "stock_transfer.outbound_reversed" in {row["action"] for row in trail}


def test_received_goods_are_not_reversed_and_a_cancelled_transfer_does_not_post(warehouse) -> None:
    client, admin = warehouse["client"], warehouse["admin"]
    tr = _transfer(warehouse)
    base = f"/api/v1/stock-transfers/{tr['id']}"
    assert client.post(f"{base}/post-outbound", headers=admin).status_code == 200
    assert client.post(f"{base}/post-inbound", headers=admin, json={"received_in_full": True}).status_code == 200
    assert client.post(f"{base}/reverse-outbound", headers=admin).status_code == 409
    refused = client.patch(base, headers=admin, json={"status": "cancelled"})
    assert refused.status_code == 409 and "transfer back" in refused.json()["detail"]

    cancelled = client.post("/api/v1/stock-transfers", headers=admin, json={
        "from_facility": "Central Warehouse", "to_facility": "Shanghai Store A", "status": "cancelled",
        "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "quantity": 1}],
    }).json()["data"]
    assert client.post(f"/api/v1/stock-transfers/{cancelled['id']}/post-outbound",
                       headers=admin).status_code == 409
    assert _positions(client, admin) == {"Central Warehouse": 15.0, "Shanghai Store A": 5.0}


def test_a_request_reads_what_was_sent_never_what_was_drafted(warehouse) -> None:
    """Fulfilment is derived from posted lines: drafts add nothing, a
    reversal takes its line back out, and more than requested is reported,
    not refused (review 2026-12-09, finding 4)."""
    client, admin = warehouse["client"], warehouse["admin"]
    req = client.post("/api/v1/transfer-requests", headers=admin, json={
        "from_facility": "Central Warehouse", "to_facility": "Shanghai Store A", "status": "approved",
        "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "requested_quantity": 5}],
    }).json()["data"]
    item = req["items"][0]["id"]

    def line(**extra):
        return client.post("/api/v1/stock-transfers", headers=admin, json={
            "transfer_request_id": req["id"],
            "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "quantity": 5,
                       "transfer_request_item_id": item, **extra}],
        })

    ids = [line().json()["data"]["id"] for _ in range(3)]

    def facts():
        return client.get(f"/api/v1/transfer-requests/{req['id']}", headers=admin).json()["data"]["items"][0]

    assert facts()["fulfilled_quantity"] == 0.0
    for transfer_id in ids[:2]:
        assert client.post(f"/api/v1/stock-transfers/{transfer_id}/post-outbound", headers=admin).status_code == 200
    assert (facts()["fulfilled_quantity"], facts()["over_fulfilled_by"]) == (10.0, 5.0)
    assert client.post(f"/api/v1/stock-transfers/{ids[1]}/reverse-outbound", headers=admin).status_code == 200
    assert (facts()["fulfilled_quantity"], facts()["over_fulfilled_by"]) == (5.0, 0.0)
    assert client.post(f"/api/v1/stock-transfers/{ids[0]}/post-inbound", headers=admin,
                       json={"lines": [{"transfer_item_id": client.get(
                           f"/api/v1/stock-transfers/{ids[0]}", headers=admin).json()["data"]["items"][0]["id"],
                           "received_quantity": 4}]}).status_code == 200
    assert facts()["received_quantity"] == 4.0

    # the counter is gone from the input; a stated figure is no longer accepted
    stated = client.post("/api/v1/transfer-requests", headers=admin, json={
        "from_facility": "Central Warehouse", "to_facility": "Shanghai Store A",
        "items": [{"product_id": warehouse["product"], "requested_quantity": 5, "fulfilled_quantity": 5}],
    })
    assert stated.status_code == 422, stated.text

    # a line linked to a request line for another product is refused
    other = client.post("/api/v1/products", json={"name": "Scarf", "product_code": "SC-01"},
                        headers=admin).json()["data"]["id"]
    wrong = client.post("/api/v1/stock-transfers", headers=admin, json={
        "transfer_request_id": req["id"],
        "items": [{"product_id": other, "quantity": 1, "transfer_request_item_id": item}],
    })
    assert wrong.status_code == 422 and "different product" in wrong.text


def test_inbound_records_only_what_was_stated(warehouse) -> None:
    """No assumed full receipt, and no status or date nobody stated
    (review 2026-12-09, finding 5)."""
    client, admin = warehouse["client"], warehouse["admin"]
    tr = _transfer(warehouse, quantity=4)
    base = f"/api/v1/stock-transfers/{tr['id']}"
    assert client.post(f"{base}/post-outbound", headers=admin).status_code == 200

    unstated = client.post(f"{base}/post-inbound", headers=admin)
    assert unstated.status_code == 422 and "received_in_full" in unstated.json()["detail"]
    assert client.get(base, headers=admin).json()["data"]["inbound_posted_at"] is None

    full = client.post(f"{base}/post-inbound", headers=admin, json={"received_in_full": True})
    assert full.status_code == 200, full.text
    data = full.json()["data"]
    assert data["items"][0]["received_quantity"] == 4.0
    assert data["status"] == "draft" and data["received_at"] is None and data["shipped_at"] is None
    assert _positions(client, admin) == {"Central Warehouse": 16.0, "Shanghai Store A": 4.0}

    # a quantity stored on the line when it was written counts as stated
    stored = _transfer(warehouse, quantity=3, received_quantity=2)
    assert client.post(f"/api/v1/stock-transfers/{stored['id']}/post-outbound", headers=admin).status_code == 200
    assert client.post(f"/api/v1/stock-transfers/{stored['id']}/post-inbound", headers=admin).status_code == 200
    assert _positions(client, admin) == {"Central Warehouse": 13.0, "Shanghai Store A": 6.0}

    # the caller states the status and dates themselves
    moved = client.patch(base, headers=admin, json={"status": "received", "received_at": "2026-12-09T10:00:00Z"})
    assert moved.status_code == 200 and moved.json()["data"]["status"] == "received"


def test_the_integrity_audit_reads_every_transfer_shape_and_catches_a_broken_one(warehouse) -> None:
    """Review 2026-12-09, finding 10: the audit had no transfer check."""
    from datetime import datetime, timezone

    from sqlalchemy import text

    client, admin = warehouse["client"], warehouse["admin"]
    checks = audit_checks("stock transfer")
    assert len(checks) == 6

    def transfer(quantity: float, *, received: float | None = None) -> str:
        tr = _transfer(warehouse, quantity=quantity)
        base = f"/api/v1/stock-transfers/{tr['id']}"
        assert client.post(f"{base}/post-outbound", headers=admin).status_code == 200
        if received is not None:
            line = tr["items"][0]["id"]
            body = {"lines": [{"transfer_item_id": line, "received_quantity": received}]}
            assert client.post(f"{base}/post-inbound", headers=admin, json=body).status_code == 200
        return tr["id"]

    in_full = transfer(3, received=3)
    nothing_arrived = transfer(2, received=0)     # received as 0: no destination row
    in_transit = transfer(1)
    reversed_one = transfer(2)
    assert client.post(f"/api/v1/stock-transfers/{reversed_one}/reverse-outbound", headers=admin).status_code == 200
    assert client.patch(f"/api/v1/stock-transfers/{reversed_one}", headers=admin,
                        json={"status": "cancelled"}).status_code == 200
    never_sent = _transfer(warehouse, quantity=1)["id"]
    clean = run_checks(client.session_factory, checks)
    assert set(clean.values()) == {0}, clean

    line_of = {tid: client.get(f"/api/v1/stock-transfers/{tid}", headers=admin).json()["data"]["items"][0]["id"]
               for tid in (in_full, nothing_arrived)}
    with client.session_factory() as db:
        def sql(statement: str, **params) -> None:
            # SQLite keeps these uuids as 32 hex digits
            db.execute(text(statement), {k: v.replace("-", "") if isinstance(v, str) else v
                                         for k, v in params.items()})
        # goods in transit labelled cancelled
        sql("update stock_transfers set status = 'cancelled' where id = :id", id=in_transit)
        # a receipt stamped on a transfer that never sent anything
        sql("update stock_transfers set inbound_posted_at = :now where id = :id",
            id=never_sent, now=datetime.now(timezone.utc))
        # an outbound posting whose ledger row is not the transfer's
        sql("update inventory_item_details set entity_type = 'adjustment' where entity_id = :id",
            id=line_of[nothing_arrived])
        # a destination row that disagrees with the quantity received
        sql("update inventory_item_details set quantity_on_hand_diff = 2 "
            "where entity_id = :id and quantity_on_hand_diff > 0", id=line_of[in_full])
        db.commit()
    found = run_checks(client.session_factory, checks)
    assert found == {
        "stock transfer lines move out, back and in at most once each": 0,
        "stock transfer ledger rows have the posting stamp they stand for": 0,
        "stamped stock transfer postings have a ledger row on every line": 1,
        "stock transfer ledger quantities match the line (out and back) and the receipt (in)": 1,
        "no stock transfer received without goods sent, or after they were brought back": 1,
        "no cancelled stock transfer with its goods still in transit": 1,
    }, found


def test_fractional_quantities_add_up_exactly(warehouse) -> None:
    """A request for 0.3 sent as 0.1 and 0.2, then 0.1 more: fulfilled reads
    0.4 and over-fulfilled 0.1, not 0.30000000000000004 rounded afterwards."""
    client, admin = warehouse["client"], warehouse["admin"]
    req = client.post("/api/v1/transfer-requests", headers=admin, json={
        "from_facility": "Central Warehouse", "to_facility": "Shanghai Store A",
        "items": [{"product_id": warehouse["product"], "sku_id": warehouse["sku"], "requested_quantity": 0.3}],
    }).json()["data"]
    request_line = req["items"][0]["id"]
    for amount in (0.1, 0.2, 0.1):
        tr = _transfer(warehouse, quantity=amount, transfer_request_item_id=request_line)
        assert client.post(f"/api/v1/stock-transfers/{tr['id']}/post-outbound", headers=admin).status_code == 200
    line = client.get(f"/api/v1/transfer-requests/{req['id']}", headers=admin).json()["data"]["items"][0]
    assert (line["fulfilled_quantity"], line["over_fulfilled_by"]) == (0.4, 0.1), line
    assert _positions(client, admin)["Central Warehouse"] == 19.6
