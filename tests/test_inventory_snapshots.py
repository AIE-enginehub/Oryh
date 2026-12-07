"""Historical inventory snapshots: daily & month-end, product & SKU granularity,
expected_in/expected_out, and strict separation of zero, negative, and missing."""

from __future__ import annotations

import pytest

from conftest import make_client, provision_tenant


@pytest.fixture()
def catalog():
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Apparel Snap Co", email="ops@snap.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        product = client.post(
            "/api/v1/products",
            json={"name": "Trench Coat", "product_code": "TC-100"},
            headers=admin,
        ).json()["data"]["id"]
        sku_m = client.post(
            "/api/v1/product-skus",
            json={"product_id": product, "sku_code": "TC-100-KHK-M", "variant_attrs": {"color": "Khaki", "size": "M"}},
            headers=admin,
        ).json()["data"]["id"]
        sku_l = client.post(
            "/api/v1/product-skus",
            json={"product_id": product, "sku_code": "TC-100-KHK-L", "variant_attrs": {"color": "Khaki", "size": "L"}},
            headers=admin,
        ).json()["data"]["id"]
        yield {"client": client, "admin": admin, "product": product, "sku_m": sku_m, "sku_l": sku_l}


def test_daily_and_month_end_distinguish_zero_negative_and_missing(catalog) -> None:
    client, admin = catalog["client"], catalog["admin"]

    # Validation refuses inconsistent observation_status / quantity_on_hand pairs
    assert client.post("/api/v1/inventory-snapshots", headers=admin, json={
        "snapshot_type": "daily",
        "snapshot_date": "2026-10-15",
        "product_id": catalog["product"],
        "facility": "Store A",
        "observation_status": "observed",
    }).status_code == 422

    assert client.post("/api/v1/inventory-snapshots", headers=admin, json={
        "snapshot_type": "daily",
        "snapshot_date": "2026-10-15",
        "product_id": catalog["product"],
        "facility": "Store A",
        "observation_status": "missing",
        "quantity_on_hand": 0,
    }).status_code == 422

    # Dry-run batch import writes nothing
    batch_rows = [
        # Product-level real zero with incoming expected_in
        {
            "snapshot_type": "daily",
            "snapshot_date": "2026-10-15",
            "product_code": "TC-100",
            "facility": "Store A",
            "quantity_on_hand": 0,
            "available_to_promise": 0,
            "expected_in": 12.0,
            "expected_out": 0.0,
            "source": "bojun",
        },
        # SKU M negative stock (oversell) with expected_out
        {
            "snapshot_type": "daily",
            "snapshot_date": "2026-10-15",
            "sku_code": "TC-100-KHK-M",
            "facility": "Store A",
            "quantity_on_hand": -2.5,
            "available_to_promise": -3.5,
            "expected_in": 5.0,
            "expected_out": 1.0,
            "source": "bojun",
        },
        # SKU L explicit missing snapshot
        {
            "snapshot_type": "daily",
            "snapshot_date": "2026-10-15",
            "sku_code": "TC-100-KHK-L",
            "facility": "Store A",
            "observation_status": "missing",
            "source": "bojun",
        },
        # SKU M positive stock in Central Warehouse
        {
            "snapshot_type": "daily",
            "snapshot_date": "2026-10-15",
            "sku_code": "TC-100-KHK-M",
            "facility": "Central Warehouse",
            "quantity_on_hand": 40.0,
            "expected_in": 0.0,
            "expected_out": 5.0,
            "source": "bojun",
        },
        # Month-end close snapshot (auto period_key '2026-10')
        {
            "snapshot_type": "month_end",
            "snapshot_date": "2026-10-31",
            "sku_code": "TC-100-KHK-M",
            "facility": "Central Warehouse",
            "quantity_on_hand": 35.0,
            "unit_cost": 180.0,
            "stock_value": 6300.0,
            "source": "bojun",
        },
    ]

    dry = client.post("/api/v1/inventory-snapshots/import", headers=admin, json={
        "dry_run": True,
        "rows": batch_rows,
    })
    assert dry.status_code == 200, dry.text
    assert dry.json()["data"] == {"dry_run": True, "applied": False, "created": 5, "updated": 0, "total": 5}
    assert client.get("/api/v1/inventory-snapshots", headers=admin).json()["data"] == []

    # Real import
    applied = client.post("/api/v1/inventory-snapshots/import", headers=admin, json={
        "dry_run": False,
        "rows": batch_rows,
    })
    assert applied.status_code == 200, applied.text
    assert applied.json()["data"]["created"] == 5

    # Re-importing the same batch updates idempotently (0 created, 5 updated)
    reimport = client.post("/api/v1/inventory-snapshots/import", headers=admin, json={
        "dry_run": False,
        "rows": batch_rows,
    })
    assert reimport.status_code == 200, reimport.text
    assert reimport.json()["data"]["created"] == 0
    assert reimport.json()["data"]["updated"] == 5

    # Query by stock_state separates zero, negative, positive, and missing
    zeros = client.get("/api/v1/inventory-snapshots", params={"stock_state": "zero"}, headers=admin).json()["data"]
    assert len(zeros) == 1
    assert zeros[0]["granularity"] == "product"
    assert zeros[0]["quantity_on_hand"] == 0.0
    assert zeros[0]["expected_in"] == 12.0

    negatives = client.get("/api/v1/inventory-snapshots", params={"stock_state": "negative"}, headers=admin).json()["data"]
    assert len(negatives) == 1
    assert negatives[0]["granularity"] == "sku"
    assert negatives[0]["quantity_on_hand"] == -2.5

    missing = client.get("/api/v1/inventory-snapshots", params={"stock_state": "missing"}, headers=admin).json()["data"]
    assert len(missing) == 1
    assert missing[0]["quantity_on_hand"] is None
    assert missing[0]["observation_status"] == "missing"

    # Month-end query by auto-derived period_key
    me = client.get(
        "/api/v1/inventory-snapshots",
        params={"snapshot_type": "month_end", "period_key": "2026-10"},
        headers=admin,
    ).json()["data"]
    assert len(me) == 1
    assert me[0]["stock_value"] == 6300.0

    # Coverage endpoint reports exact breakdown for daily snapshots
    cov = client.get(
        "/api/v1/inventory-snapshots/coverage",
        params={"snapshot_type": "daily", "date_from": "2026-10-15", "date_thru": "2026-10-15"},
        headers=admin,
    ).json()["data"]
    assert cov["total_rows"] == 4
    assert cov["observed_positive"] == 1
    assert cov["observed_zero"] == 1
    assert cov["observed_negative"] == 1
    assert cov["explicit_missing"] == 1
    assert cov["total_quantity_on_hand"] == 37.5
    assert cov["total_expected_in"] == 17.0
    assert cov["total_expected_out"] == 6.0


def test_multi_source_snapshots_coexist_on_same_date_and_facility(catalog) -> None:
    client, admin = catalog["client"], catalog["admin"]
    r1 = client.post("/api/v1/inventory-snapshots", headers=admin, json={
        "snapshot_type": "daily",
        "snapshot_date": "2026-11-15",
        "product_id": catalog["product"],
        "facility": "WH-MAIN",
        "quantity_on_hand": 100.0,
        "source": "bojun",
    })
    assert r1.status_code == 201, r1.text

    r2 = client.post("/api/v1/inventory-snapshots", headers=admin, json={
        "snapshot_type": "daily",
        "snapshot_date": "2026-11-15",
        "product_id": catalog["product"],
        "facility": "WH-MAIN",
        "quantity_on_hand": 98.0,
        "source": "weimob",
    })
    assert r2.status_code == 201, r2.text
    assert r2.json()["data"]["id"] != r1.json()["data"]["id"]

    # Re-posting the same source updates in place rather than duplicating
    r3 = client.post("/api/v1/inventory-snapshots", headers=admin, json={
        "snapshot_type": "daily",
        "snapshot_date": "2026-11-15",
        "product_id": catalog["product"],
        "facility": "WH-MAIN",
        "quantity_on_hand": 99.0,
        "source": "bojun",
    })
    assert r3.status_code == 201, r3.text
    assert r3.json()["data"]["id"] == r1.json()["data"]["id"]

    rows = client.get(
        "/api/v1/inventory-snapshots",
        params={"snapshot_date": "2026-11-15", "product_id": catalog["product"]},
        headers=admin,
    ).json()["data"]
    assert {r["source"]: r["quantity_on_hand"] for r in rows} == {"bojun": 99.0, "weimob": 98.0}
