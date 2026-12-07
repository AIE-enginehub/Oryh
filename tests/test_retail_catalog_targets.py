"""Retail catalog & targets (Item 6): brand/series/season, multi-axis product
classifications, store channel groups, colorway product images, point-in-time
product prices, and store/channel/period budget sub-targets."""

from __future__ import annotations

import base64

import pytest

from conftest import make_client, provision_tenant


@pytest.fixture()
def brand():
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Atelier Co", email="admin@atelier.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        yield {"client": client, "admin": admin}


def test_catalog_brand_series_season_classifications_and_color_images(brand) -> None:
    client, admin = brand["client"], brand["admin"]

    prod = client.post("/api/v1/products", headers=admin, json={
        "product_code": "AT-26FW-001",
        "name": "Double-Faced Wool Coat",
        "brand": "Atelier Main",
        "series": "Heritage",
        "season": "2026FW",
        "list_price": 2980.0,
    })
    assert prod.status_code == 201, prod.text
    p = prod.json()["data"]
    assert p["brand"] == "Atelier Main"
    assert p["series"] == "Heritage"
    assert p["season"] == "2026FW"

    # Multi-axis classifications (wave, gender, fabric)
    for axis, val in (("wave", "W2"), ("gender", "women"), ("fabric", "100% wool")):
        r = client.post("/api/v1/product-classifications", headers=admin, json={
            "product_id": p["id"], "axis": axis, "value": val,
        })
        assert r.status_code == 201, r.text

    cls_list = client.get(
        "/api/v1/product-classifications", params={"product_id": p["id"]}, headers=admin
    ).json()["data"]
    assert {(c["axis"], c["value"]) for c in cls_list} == {
        ("wave", "W2"), ("gender", "women"), ("fabric", "100% wool")
    }

    # Upload 2 images and attach one primary per colorway (BLK & CAMEL) without clobbering each other
    att1 = client.post(
        "/api/v1/attachments",
        headers=admin,
        json={"filename": "black.png", "content_type": "image/png", "content_base64": base64.b64encode(b"\x89PNG\r\n\x1a\n111").decode()},
    ).json()["data"]["id"]
    att2 = client.post(
        "/api/v1/attachments",
        headers=admin,
        json={"filename": "camel.png", "content_type": "image/png", "content_base64": base64.b64encode(b"\x89PNG\r\n\x1a\n222").decode()},
    ).json()["data"]["id"]

    img_blk = client.post("/api/v1/product-images", headers=admin, json={
        "product_id": p["id"], "attachment_id": att1, "color_code": "BLK", "is_primary": True,
    })
    assert img_blk.status_code == 201, img_blk.text
    img_cml = client.post("/api/v1/product-images", headers=admin, json={
        "product_id": p["id"], "attachment_id": att2, "color_code": "CAMEL", "is_primary": True,
    })
    assert img_cml.status_code == 201, img_cml.text

    blk_imgs = client.get(
        "/api/v1/product-images", params={"product_id": p["id"], "color_code": "BLK"}, headers=admin
    ).json()["data"]
    assert len(blk_imgs) == 1 and blk_imgs[0]["is_primary"] is True

    cml_imgs = client.get(
        "/api/v1/product-images", params={"product_id": p["id"], "color_code": "CAMEL"}, headers=admin
    ).json()["data"]
    assert len(cml_imgs) == 1 and cml_imgs[0]["is_primary"] is True


def test_effective_dated_product_prices(brand) -> None:
    client, admin = brand["client"], brand["admin"]
    pid = client.post("/api/v1/products", headers=admin, json={"name": "Knit Top"}).json()["data"]["id"]

    # Historical closed price window [2026-01-01, 2026-06-01)
    p1 = client.post("/api/v1/product-prices", headers=admin, json={
        "product_id": pid,
        "price_type": "list",
        "price": 599.0,
        "effective_from": "2026-01-01",
        "effective_to": "2026-06-01",
    })
    assert p1.status_code == 201, p1.text

    # Current open price window [2026-06-01, ∞) coexists as active
    p2 = client.post("/api/v1/product-prices", headers=admin, json={
        "product_id": pid,
        "price_type": "list",
        "price": 699.0,
        "effective_from": "2026-06-01",
    })
    assert p2.status_code == 201, p2.text

    # Point-in-time lookup on 2026-03-15 -> 599; on 2026-06-01 -> 699
    early = client.get(
        "/api/v1/product-prices/effective",
        params={"product_id": pid, "price_type": "list", "as_of": "2026-03-15"},
        headers=admin,
    ).json()["data"]
    assert [row["price"] for row in early] == [599.0]

    later = client.get(
        "/api/v1/product-prices/effective",
        params={"product_id": pid, "price_type": "list", "as_of": "2026-06-01"},
        headers=admin,
    ).json()["data"]
    assert [row["price"] for row in later] == [699.0]


def test_store_groups_and_store_channel_period_targets(brand) -> None:
    client, admin = brand["client"], brand["admin"]

    ch = client.post("/api/v1/sales-channels", headers=admin, json={
        "channel_code": "offline_direct", "name": "Direct Retail", "channel_kind": "offline",
    }).json()["data"]

    store = client.post("/api/v1/stores", headers=admin, json={
        "store_code": "SH-FLAG-01",
        "name": "Shanghai Flagship",
        "channel": "offline",
        "sales_channel_id": ch["id"],
        "channel_group": "Direct Full-Price",
        "store_tier": "A",
    })
    assert store.status_code == 201, store.text
    s = store.json()["data"]
    assert s["channel_group"] == "Direct Full-Price"
    assert s["store_tier"] == "A"

    # Multi-dimensional store groups
    for axis, grp in (("cohort", "Flagship-2026"), ("region_cluster", "East-Core")):
        r = client.post("/api/v1/store-group-members", headers=admin, json={
            "store_id": s["id"], "group_axis": axis, "group_name": grp,
        })
        assert r.status_code == 201, r.text
    groups = client.get(
        "/api/v1/store-group-members", params={"store_id": s["id"]}, headers=admin
    ).json()["data"]
    assert {(g["group_axis"], g["group_name"]) for g in groups} == {
        ("cohort", "Flagship-2026"), ("region_cluster", "East-Core")
    }

    # Annual income budget with store & channel sub-targets split by period (Jan vs Feb)
    budget = client.post("/api/v1/budgets", headers=admin, json={
        "budget_no": "TGT-2026",
        "name": "2026 Retail Sales Target",
        "direction": "income",
        "period_start": "2026-01-01",
        "period_end": "2026-12-31",
        "lines": [{"line_code": "SALES", "name": "Total Sales", "category": "sales"}],
    })
    assert budget.status_code == 201, budget.text
    b = budget.json()["data"]
    sales_line_id = b["lines"][0]["id"]

    t_jan = client.post("/api/v1/budget-lines", headers=admin, json={
        "budget_id": b["id"],
        "parent_line_id": sales_line_id,
        "line_code": "SH-FLAG-2026-01",
        "name": "Shanghai Flagship Jan Target",
        "store_id": s["id"],
        "period_start": "2026-01-01",
        "period_end": "2026-01-31",
    })
    assert t_jan.status_code == 201, t_jan.text
    assert t_jan.json()["data"]["store_id"] == s["id"]
    assert t_jan.json()["data"]["period_start"] == "2026-01-01"

    t_feb = client.post("/api/v1/budget-lines", headers=admin, json={
        "budget_id": b["id"],
        "parent_line_id": sales_line_id,
        "line_code": "SH-FLAG-2026-02",
        "name": "Shanghai Flagship Feb Target",
        "store_id": s["id"],
        "period_start": "2026-02-01",
        "period_end": "2026-02-28",
    })
    assert t_feb.status_code == 201, t_feb.text

    t_ch = client.post("/api/v1/budget-lines", headers=admin, json={
        "budget_id": b["id"],
        "parent_line_id": sales_line_id,
        "line_code": "CH-DIRECT-Q1",
        "name": "Direct Channel Q1 Target",
        "sales_channel_id": ch["id"],
        "period_start": "2026-01-01",
        "period_end": "2026-03-31",
    })
    assert t_ch.status_code == 201, t_ch.text
    assert t_ch.json()["data"]["sales_channel_id"] == ch["id"]

    # Verify /budgets/{id}/execution computes live store, channel, and period-scoped actuals
    prod = client.post("/api/v1/products", headers=admin, json={"name": "Jacket"}).json()["data"]["id"]
    so_jan = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Jan store order",
        "store_id": s["id"],
        "order_date": "2026-01-15",
        "status": "confirmed",
        "items": [{"line_no": 1, "product_id": prod, "quantity": 1, "unit_price": 1000.0}],
    })
    assert so_jan.status_code == 201, so_jan.text
    so_feb = client.post("/api/v1/sales-orders", headers=admin, json={
        "title": "Feb store order",
        "store_id": s["id"],
        "order_date": "2026-02-10",
        "status": "confirmed",
        "items": [{"line_no": 1, "product_id": prod, "quantity": 1, "unit_price": 2500.0}],
    })
    assert so_feb.status_code == 201, so_feb.text

    prog = client.get(f"/api/v1/budgets/{b['id']}/execution", headers=admin)
    assert prog.status_code == 200, prog.text
    subs = {sub["line_code"]: sub for sub in prog.json()["data"]["lines"][0]["sub_targets"]}
    assert subs["SH-FLAG-2026-01"]["totals"]["ordered"] == 1000.0
    assert subs["SH-FLAG-2026-02"]["totals"]["ordered"] == 2500.0
    assert subs["CH-DIRECT-Q1"]["totals"]["ordered"] == 3500.0


def test_product_price_overlap_rejected_and_retail_tables_have_rls(brand) -> None:
    client, admin = brand["client"], brand["admin"]
    prod = client.post("/api/v1/products", headers=admin, json={"name": "Wool Coat"}).json()["data"]["id"]
    sku = client.post(
        "/api/v1/product-skus", headers=admin, json={"product_id": prod, "sku_code": "WC-M"}
    ).json()["data"]["id"]

    p1 = client.post("/api/v1/product-prices", headers=admin, json={
        "product_id": prod, "price_type": "list", "price": 1000.0,
        "effective_from": "2026-01-01", "effective_to": "2026-06-01",
    })
    assert p1.status_code == 201, p1.text

    # Overlapping window is rejected with 409 Conflict
    overlap = client.post("/api/v1/product-prices", headers=admin, json={
        "product_id": prod, "price_type": "list", "price": 1100.0,
        "effective_from": "2026-04-01", "effective_to": "2026-09-01",
    })
    assert overlap.status_code == 409, overlap.text

    # Adjacent window [2026-06-01, 2026-12-01) is allowed
    adj = client.post("/api/v1/product-prices", headers=admin, json={
        "product_id": prod, "price_type": "list", "price": 1200.0,
        "effective_from": "2026-06-01", "effective_to": "2026-12-01",
    })
    assert adj.status_code == 201, adj.text

    # PATCH expanding effective_from into an earlier window is also rejected
    bad_patch = client.patch(
        f"/api/v1/product-prices/{adj.json()['data']['id']}",
        headers=admin,
        json={"effective_from": "2026-05-01"},
    )
    assert bad_patch.status_code == 409, bad_patch.text

    # SKU-specific price ranks ahead of product-level price in /product-prices/effective
    sku_p = client.post("/api/v1/product-prices", headers=admin, json={
        "product_id": prod, "sku_id": sku, "price_type": "list", "price": 1050.0,
        "effective_from": "2026-01-01", "effective_to": "2026-06-01",
    })
    assert sku_p.status_code == 201, sku_p.text
    eff = client.get(
        "/api/v1/product-prices/effective",
        params={"as_of": "2026-03-15", "product_id": prod, "price_type": "list"},
        headers=admin,
    ).json()["data"]
    assert eff[0]["sku_id"] == sku and eff[0]["price"] == 1050.0

    # Verify all 11 retail tables have RLS enabled in sql/schema.sql
    from pathlib import Path
    schema_sql = (Path(__file__).resolve().parents[1] / "sql" / "schema.sql").read_text(encoding="utf-8")
    for table in (
        "customer_identities", "customer_identity_links", "inventory_snapshots",
        "product_classifications", "sales_order_item_attributions",
        "stock_transfers", "stock_transfer_items", "store_daily_reports",
        "store_group_members", "transfer_requests", "transfer_request_items",
    ):
        assert f"ALTER TABLE oryh.{table} ENABLE ROW LEVEL SECURITY;" in schema_sql, table
