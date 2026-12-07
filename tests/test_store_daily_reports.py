"""Store daily operating reports (Item 7): business date vs collection date,
foot traffic, weather, daily/monthly targets, reported sales, customer profile,
and summary analytics."""

from __future__ import annotations

import pytest

from conftest import make_client, provision_tenant


@pytest.fixture()
def store_ctx():
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Retail Ops Co", email="ops@retailops.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        store = client.post("/api/v1/stores", headers=admin, json={
            "store_code": "SH-01", "name": "Shanghai Westgate", "channel": "offline",
        }).json()["data"]
        yield {"client": client, "admin": admin, "store": store}


def test_store_daily_reports_upsert_import_and_summary(store_ctx) -> None:
    client, admin, store = store_ctx["client"], store_ctx["admin"], store_ctx["store"]

    # Rejects inverted temperature range
    bad_temp = client.post("/api/v1/store-daily-reports", headers=admin, json={
        "store_id": store["id"],
        "business_date": "2026-11-28",
        "temp_min_c": 22.0,
        "temp_max_c": 15.0,
    })
    assert bad_temp.status_code == 422, bad_temp.text

    # Batch import with business_date != collected_date, traffic, weather, targets, sales, customer_profile
    rows = [
        {
            "store_code": "SH-01",
            "business_date": "2026-11-28",
            "collected_date": "2026-11-29",
            "foot_traffic": 200,
            "entering_traffic": 180,
            "transaction_count": 40,
            "weather_condition": "sunny",
            "temp_min_c": 10.0,
            "temp_max_c": 18.0,
            "daily_target_amount": 20000.0,
            "monthly_target_amount": 600000.0,
            "mtd_target_amount": 560000.0,
            "reported_sales_amount": 24000.0,
            "reported_units_sold": 55,
            "reported_return_amount": -1200.0,
            "customer_profile": {
                "vip_ratio": 0.45,
                "age_groups": {"25-34": 0.5, "35-44": 0.35, "45+": 0.15},
                "top_request": "down coats",
            },
            "source": "store_app",
        },
        {
            "store_code": "SH-01",
            "business_date": "2026-11-29",
            "collected_date": "2026-11-30",
            "foot_traffic": 100,
            "transaction_count": 20,
            "weather_condition": "rainy",
            "temp_min_c": 8.0,
            "temp_max_c": 12.0,
            "daily_target_amount": 20000.0,
            "monthly_target_amount": 600000.0,
            "reported_sales_amount": 12000.0,
            "customer_profile": {"vip_ratio": 0.6},
            "source": "store_app",
        },
    ]

    imp = client.post("/api/v1/store-daily-reports/import", headers=admin, json={"rows": rows})
    assert imp.status_code == 200, imp.text
    assert imp.json()["data"]["created"] == 2

    # Idempotent re-import updates existing rows
    reimp = client.post("/api/v1/store-daily-reports/import", headers=admin, json={"rows": rows})
    assert reimp.status_code == 200, reimp.text
    assert reimp.json()["data"]["updated"] == 2

    # List returns derived conversion_rate and daily_target_achievement + customer_profile
    listed = client.get(
        "/api/v1/store-daily-reports",
        params={"store_id": store["id"], "business_date": "2026-11-28"},
        headers=admin,
    ).json()["data"]
    assert len(listed) == 1
    r0 = listed[0]
    assert r0["store_name"] == "Shanghai Westgate"
    assert r0["collected_date"] == "2026-11-29"
    assert r0["conversion_rate"] == 0.2
    assert r0["daily_target_achievement"] == 1.2
    assert r0["customer_profile"]["vip_ratio"] == 0.45

    # Summary aggregates across the 2 days
    summary = client.get(
        "/api/v1/store-daily-reports/summary",
        params={"store_id": store["id"], "date_from": "2026-11-28", "date_thru": "2026-11-29"},
        headers=admin,
    ).json()["data"]
    assert summary["report_count"] == 2
    assert summary["total_foot_traffic"] == 300
    assert summary["total_transaction_count"] == 60
    assert summary["overall_conversion_rate"] == 0.2
    assert summary["total_daily_target_amount"] == 40000.0
    assert summary["total_reported_sales_amount"] == 36000.0
    assert summary["overall_target_achievement"] == 0.9
    assert summary["weather_days"] == {"sunny": 1, "rainy": 1}


def test_store_daily_report_revisions_and_unmatched_store(store_ctx) -> None:
    client, admin = store_ctx["client"], store_ctx["admin"]
    store_id = store_ctx["store"]["id"]

    # 1. Unmatched store accepted via store_name_snapshot
    unmatched = client.post("/api/v1/store-daily-reports", headers=admin, json={
        "store_name_snapshot": "Pop-up Kiosk West",
        "business_date": "2026-11-10",
        "reported_sales_amount": 3200.0,
        "source": "wechat_group",
        "source_ref": "msg-001",
    })
    assert unmatched.status_code == 201, unmatched.text
    assert unmatched.json()["data"]["store_id"] is None
    assert unmatched.json()["data"]["store_name"] == "Pop-up Kiosk West"

    # 2. Revision preserves prior row and summary only counts latest revision
    v1 = client.post("/api/v1/store-daily-reports", headers=admin, json={
        "store_id": store_id,
        "business_date": "2026-11-11",
        "foot_traffic": 100,
        "reported_sales_amount": 5000.0,
        "source": "wechat_group",
        "source_ref": "msg-101",
    })
    assert v1.status_code == 201, v1.text
    assert v1.json()["data"]["revision_no"] == 1 and v1.json()["data"]["is_latest"] is True

    v2 = client.post("/api/v1/store-daily-reports", headers=admin, json={
        "store_id": store_id,
        "business_date": "2026-11-11",
        "foot_traffic": 120,
        "reported_sales_amount": 6400.0,
        "create_revision": True,
        "source": "wechat_group",
        "source_ref": "msg-102",
    })
    assert v2.status_code == 201, v2.text
    assert v2.json()["data"]["revision_no"] == 2 and v2.json()["data"]["is_latest"] is True

    latest = client.get(
        "/api/v1/store-daily-reports",
        params={"store_id": store_id, "business_date": "2026-11-11"},
        headers=admin,
    ).json()["data"]
    assert len(latest) == 1 and latest[0]["revision_no"] == 2

    all_revs = client.get(
        "/api/v1/store-daily-reports",
        params={"store_id": store_id, "business_date": "2026-11-11", "latest_only": False},
        headers=admin,
    ).json()["data"]
    assert [r["revision_no"] for r in all_revs] == [2, 1]
    assert [r["is_latest"] for r in all_revs] == [True, False]

    summary = client.get(
        "/api/v1/store-daily-reports/summary",
        params={"store_id": store_id, "date_from": "2026-11-11", "date_thru": "2026-11-11"},
        headers=admin,
    ).json()["data"]
    assert summary["report_count"] == 1
    assert summary["total_reported_sales_amount"] == 6400.0
