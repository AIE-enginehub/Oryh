"""Store daily operating reports (Item 7): business date vs collection date,
foot traffic, weather, daily/monthly targets, reported sales, customer profile,
and summary analytics. Review 2026-12-09 findings 6 and 7: writing needs
`store_report.record`, every correction is a revision with its changes in the
audit row, a report is keyed to a store id, and the summary never adds two
currencies."""

from __future__ import annotations

import pytest

from conftest import audit_checks, invite_member, make_client, provision_tenant, run_checks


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

    # Re-importing the same figures writes nothing
    reimp = client.post("/api/v1/store-daily-reports/import", headers=admin, json={"rows": rows})
    assert reimp.status_code == 200, reimp.text
    assert reimp.json()["data"] | {} == {
        "dry_run": False, "applied": True, "created": 0, "revised": 0, "unchanged": 2, "total": 2}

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
    assert summary["by_currency"] == [{
        "currency": "CNY", "report_count": 2,
        "reports_with_sales": 2, "total_reported_sales_amount": 36000.0,
        "reports_with_daily_target": 2, "total_daily_target_amount": 40000.0,
        "comparable_report_count": 2, "comparable_sales_amount": 36000.0, "comparable_target_amount": 40000.0,
    }]
    assert "overall_target_achievement" not in summary
    assert summary["weather_days"] == {"sunny": 1, "rainy": 1}


def test_store_daily_report_revisions_and_a_store_is_required(store_ctx) -> None:
    client, admin = store_ctx["client"], store_ctx["admin"]
    store_id = store_ctx["store"]["id"]

    # 1. A name is not a key: a report must name its store
    unmatched = client.post("/api/v1/store-daily-reports", headers=admin, json={
        "store_name_snapshot": "Pop-up Kiosk West",
        "business_date": "2026-11-10",
        "reported_sales_amount": 3200.0,
    })
    assert unmatched.status_code == 422 and "store_id or store_code" in unmatched.text, unmatched.text

    # 2. A second report for the day is a revision; the first is kept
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
        "source": "wechat_group",
        "source_ref": "msg-102",
    })
    assert v2.status_code == 201, v2.text
    assert v2.json()["data"]["revision_no"] == 2 and v2.json()["data"]["is_latest"] is True

    # restating revision 2 exactly writes nothing
    again = client.post("/api/v1/store-daily-reports", headers=admin, json={
        "store_id": store_id,
        "business_date": "2026-11-11",
        "foot_traffic": 120,
        "reported_sales_amount": 6400.0,
        "source": "wechat_group",
        "source_ref": "msg-102",
    })
    assert again.status_code == 201 and again.json()["data"]["id"] == v2.json()["data"]["id"]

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
    assert all_revs[1]["reported_sales_amount"] == 5000.0

    trail = client.get("/api/v1/audit-logs", headers=admin,
                       params={"entity_type": "store_daily_report", "entity_id": v2.json()["data"]["id"]}).json()["data"]
    assert [row["action"] for row in trail] == ["store_daily_report.revised"]
    detail = trail[0]["detail"]
    assert detail["previous_report_id"] == v1.json()["data"]["id"] and detail["revision_no"] == 2
    assert detail["changed"] == {
        "foot_traffic": {"from": 100, "to": 120},
        "reported_sales_amount": {"from": 5000.0, "to": 6400.0},
        "source_ref": {"from": "msg-101", "to": "msg-102"},
    }
    created = client.get("/api/v1/audit-logs", headers=admin,
                         params={"entity_type": "store_daily_report", "entity_id": v1.json()["data"]["id"]}).json()["data"]
    by_action = {row["action"]: row["detail"] for row in created}
    # the earlier revision is only marked superseded; its figures are untouched
    assert by_action["store_daily_report.updated"]["changes"] == {"is_latest": {"before": True, "after": False}}
    assert by_action["store_daily_report.created"]["stated"] == [
        "currency", "foot_traffic", "reported_sales_amount", "source", "source_ref", "store_name_snapshot"]

    summary = client.get(
        "/api/v1/store-daily-reports/summary",
        params={"store_id": store_id, "date_from": "2026-11-11", "date_thru": "2026-11-11"},
        headers=admin,
    ).json()["data"]
    assert summary["report_count"] == 1
    assert summary["by_currency"][0]["total_reported_sales_amount"] == 6400.0


def test_a_seller_cannot_restate_a_store_target(store_ctx) -> None:
    """Finding 6: `order.submit_own` reached the store's target. Recording
    reports is now `store_report.record`, and the recorder reads them too."""
    client, admin = store_ctx["client"], store_ctx["admin"]
    store_id = store_ctx["store"]["id"]
    original = {"store_id": store_id, "business_date": "2026-11-01", "currency": "HKD",
                "daily_target_amount": 10000.0, "reported_sales_amount": 9000.0, "foot_traffic": 300}
    assert client.post("/api/v1/store-daily-reports", headers=admin, json=original).status_code == 201

    seller = invite_member(client, admin, "seller", ["order.submit_own"], email="s@retailops.example", employee="Seller")
    seller = {"X-API-Key": seller["X-API-Key"]}
    attempt = {"store_id": store_id, "business_date": "2026-11-01", "daily_target_amount": 1}
    refused = client.post("/api/v1/store-daily-reports", headers=seller, json=attempt)
    assert refused.status_code == 403 and "store_report.record" in refused.text
    refused = client.post("/api/v1/store-daily-reports/import", headers=seller, json={"rows": [attempt]})
    assert refused.status_code == 403
    listed = client.get("/api/v1/store-daily-reports", headers=admin, params={"latest_only": False}).json()["data"]
    assert [(r["revision_no"], r["daily_target_amount"]) for r in listed] == [(1, 10000.0)]

    recorder = invite_member(client, admin, "recorder", ["store_report.record"], email="r@retailops.example",
                             employee="Recorder")
    recorder = {"X-API-Key": recorder["X-API-Key"]}
    revised = client.post("/api/v1/store-daily-reports", headers=recorder,
                          json={**original, "reported_sales_amount": 9100.0})
    assert revised.status_code == 201 and revised.json()["data"]["revision_no"] == 2
    read = client.get("/api/v1/store-daily-reports", headers=recorder, params={"latest_only": False})
    assert read.status_code == 200 and [r["reported_sales_amount"] for r in read.json()["data"]] == [9100.0, 9000.0]
    assert client.get("/api/v1/store-daily-reports/summary", headers=recorder).status_code == 200


def test_the_summary_never_adds_two_currencies(store_ctx) -> None:
    """Finding 7: two CNY days of 1,000 and one HKD day of 500 once summed to
    2,500, and the HKD day with no target still raised the achievement."""
    client, admin = store_ctx["client"], store_ctx["admin"]
    hk = client.post("/api/v1/stores", headers=admin, json={
        "store_code": "HK-01", "name": "Causeway Bay", "channel": "offline"}).json()["data"]
    rows = [
        {"store_code": "SH-01", "business_date": "2026-11-01", "currency": "CNY",
         "reported_sales_amount": 1000.0, "daily_target_amount": 800.0},
        {"store_code": "SH-01", "business_date": "2026-11-02", "currency": "CNY",
         "reported_sales_amount": 1000.0},
        {"store_id": hk["id"], "business_date": "2026-11-01", "currency": "hkd",
         "reported_sales_amount": 500.0},
    ]
    assert client.post("/api/v1/store-daily-reports/import", headers=admin, json={"rows": rows}).status_code == 200
    summary = client.get("/api/v1/store-daily-reports/summary", headers=admin).json()["data"]
    assert summary["report_count"] == 3
    assert summary["by_currency"] == [
        {"currency": "CNY", "report_count": 2, "reports_with_sales": 2, "total_reported_sales_amount": 2000.0,
         "reports_with_daily_target": 1, "total_daily_target_amount": 800.0,
         "comparable_report_count": 1, "comparable_sales_amount": 1000.0, "comparable_target_amount": 800.0},
        {"currency": "HKD", "report_count": 1, "reports_with_sales": 1, "total_reported_sales_amount": 500.0,
         "reports_with_daily_target": 0, "total_daily_target_amount": 0.0,
         "comparable_report_count": 0, "comparable_sales_amount": 0.0, "comparable_target_amount": 0.0},
    ]


def test_the_integrity_audit_finds_a_day_with_two_latest_reports(store_ctx) -> None:
    """Review 2026-12-09, finding 10: one store and day has exactly one latest
    report, and its revisions count up from 1."""
    from sqlalchemy import text

    client, admin, store_id = store_ctx["client"], store_ctx["admin"], store_ctx["store"]["id"]
    checks = audit_checks("store report")
    assert len(checks) == 2
    for sales in (100.0, 120.0, 130.0):
        assert client.post("/api/v1/store-daily-reports", headers=admin, json={
            "store_id": store_id, "business_date": "2026-11-05", "reported_sales_amount": sales}).status_code == 201
    assert set(run_checks(client.session_factory, checks).values()) == {0}

    with client.session_factory() as db:
        # the unique index holds this today; the audit is for a database written before it
        db.execute(text("drop index store_daily_reports_latest_store_date_uk"))
        db.execute(text("update store_daily_reports set is_latest = 1 where revision_no = 1"))
        db.execute(text("update store_daily_reports set revision_no = 7 where revision_no = 2"))
        db.commit()
    assert run_checks(client.session_factory, checks) == {
        "store reports have exactly one latest revision per store and day": 1,
        "store report revisions are numbered 1 to n without gaps": 1,
    }


def test_summary_sums_cents_without_drift(store_ctx) -> None:
    """Ten days of 0.10 and a target of 0.30 three times: a float sum gives
    0.9999999999999999 and 0.8999999999999999; the summary gives 1.0 and 0.9."""
    client, admin = store_ctx["client"], store_ctx["admin"]
    rows = [{"store_code": "SH-01", "business_date": f"2026-10-{day:02d}", "currency": "CNY",
             "reported_sales_amount": 0.1, **({"daily_target_amount": 0.3} if day <= 3 else {})}
            for day in range(1, 11)]
    assert client.post("/api/v1/store-daily-reports/import", headers=admin, json={"rows": rows}).status_code == 200
    totals = client.get("/api/v1/store-daily-reports/summary", headers=admin,
                        params={"date_from": "2026-10-01", "date_thru": "2026-10-10"}).json()["data"]["by_currency"][0]
    assert totals["total_reported_sales_amount"] == 1.0
    assert totals["total_daily_target_amount"] == 0.9
    assert (totals["comparable_sales_amount"], totals["comparable_target_amount"]) == (0.3, 0.9)
    one = client.get("/api/v1/store-daily-reports", headers=admin,
                     params={"business_date": "2026-10-01"}).json()["data"][0]
    assert one["daily_target_achievement"] == 0.3333
