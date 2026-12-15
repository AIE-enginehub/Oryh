"""One store, one day, two reports at once. One revision chain, one latest.

Review 2026-12-09, finding 6: a second report for a store and day overwrote
the first in place. Every change is now a new revision, built on the latest
row read under a lock; the two unique indexes (one latest per store and day,
one row per revision number) are the last defence. A barrier holds both
callers just before the locked read, so both see the same state.
"""

from __future__ import annotations

import threading
import uuid
from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.api.deps import Actor
from app.models import Store, StoreDailyReport, Tenant
from tests.conftest import audit_checks, run_checks
from tests.postgres.conftest import needs_postgres

pytestmark = [needs_postgres, pytest.mark.usefixtures("clean_tables")]

DAY = date(2026, 11, 1)


def make_actor(tenant_id: str) -> Actor:
    return Actor(tenant_id=tenant_id, kind="service", role="service", credential_id=uuid.uuid4().hex)


@pytest.fixture()
def store(pg_sessionmaker):
    with pg_sessionmaker() as db:
        tenant = Tenant(name="Store PG", email_domain="store-pg.example", slug="store-pg")
        db.add(tenant)
        db.flush()
        row = Store(tenant_id=tenant.id, store_code="HK-01", name="Causeway Bay", channel="offline")
        db.add(row)
        db.commit()
        return {"tenant_id": tenant.id, "store_id": row.id}


def report_in_thread(pg_sessionmaker, store, outcomes, sales, barrier):
    from app.api import store_daily_reports as api

    original = api._record_report

    def gated(*args, **kwargs):
        try:
            barrier.wait(timeout=3)
        except threading.BrokenBarrierError:
            pass
        return original(*args, **kwargs)

    payload = api.StoreDailyReportInput(
        store_id=store["store_id"], business_date=DAY, currency="HKD", reported_sales_amount=sales)
    try:
        with pg_sessionmaker() as db:
            api._record_report = gated
            try:
                api.upsert_store_daily_report(payload, make_actor(store["tenant_id"]), db)
            finally:
                api._record_report = original
        outcomes.append("ok")
    except HTTPException as exc:
        outcomes.append(exc.status_code)
    except Exception as exc:  # noqa: BLE001
        outcomes.append(repr(exc))


def run(pg_sessionmaker, store, figures: list[float]) -> list:
    outcomes: list = []
    barrier = threading.Barrier(len(figures))
    threads = [threading.Thread(target=report_in_thread, args=(pg_sessionmaker, store, outcomes, sales, barrier))
               for sales in figures]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    return outcomes


def assert_audit_clean(pg_sessionmaker) -> None:
    """The audit's store report and return line checks (review findings 8
    and 10) hold on what the race left, and parse on PostgreSQL."""
    found = run_checks(pg_sessionmaker, audit_checks("store report", "return lines"))
    assert len(found) == 3 and set(found.values()) == {0}, found


def revisions(pg_sessionmaker, store) -> list[tuple[int, bool, float]]:
    with pg_sessionmaker() as db:
        rows = db.scalars(select(StoreDailyReport).where(
            StoreDailyReport.tenant_id == store["tenant_id"]).order_by(StoreDailyReport.revision_no)).all()
        return [(r.revision_no, r.is_latest, float(r.reported_sales_amount)) for r in rows]


def test_two_first_reports_make_one_report(pg_sessionmaker, store) -> None:
    outcomes = run(pg_sessionmaker, store, [9000.0, 9100.0])
    assert sorted(map(str, outcomes)) == ["409", "ok"], outcomes
    rows = revisions(pg_sessionmaker, store)
    assert len(rows) == 1 and rows[0][:2] == (1, True), rows
    assert_audit_clean(pg_sessionmaker)


def test_two_corrections_at_once_build_one_revision(pg_sessionmaker, store) -> None:
    assert run(pg_sessionmaker, store, [9000.0]) == ["ok"]
    outcomes = run(pg_sessionmaker, store, [9100.0, 9200.0])
    assert sorted(map(str, outcomes)) == ["409", "ok"], outcomes
    rows = revisions(pg_sessionmaker, store)
    assert [r[:2] for r in rows] == [(1, False), (2, True)], rows
    assert rows[0][2] == 9000.0, "the first report keeps its figure"
    assert_audit_clean(pg_sessionmaker)


def test_many_corrections_leave_one_latest(pg_sessionmaker, store) -> None:
    assert run(pg_sessionmaker, store, [9000.0]) == ["ok"]
    outcomes = run(pg_sessionmaker, store, [9100.0 + i for i in range(5)])
    assert outcomes.count("ok") >= 1 and all(o in ("ok", 409) for o in outcomes), outcomes
    rows = revisions(pg_sessionmaker, store)
    assert sum(1 for r in rows if r[1]) == 1, rows
    assert [r[0] for r in rows] == list(range(1, len(rows) + 1)), "revision numbers have no gaps"
    assert len(rows) == 1 + outcomes.count("ok"), (rows, outcomes)
    assert_audit_clean(pg_sessionmaker)
