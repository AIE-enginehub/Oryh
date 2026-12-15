"""Keying store reports to a store must never guess and never delete.

Review 2026-12-09, finding 7: a report could name its store only by
`store_name_snapshot`, and such reports duplicated freely. Migration
20261210_0138 maps a name-only report to a store only when the name or code
matches exactly one store and no report for that store and day exists;
anything else blocks the upgrade and stays as it was.
"""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import DBAPIError

from tests.postgres.conftest import needs_postgres

TENANT = "00000000-0000-4999-8000-000000000021"
STORE = "00000000-0000-4999-8000-000000000022"
KIOSK = "00000000-0000-4999-8000-000000000023"
MAPPED = "00000000-0000-4999-8000-000000000024"
TWIN = "00000000-0000-4999-8000-000000000025"


@needs_postgres
def test_name_only_reports_map_exactly_or_block(pg_sessionmaker):
    with pg_sessionmaker().get_bind().connect() as conn:
        with conn.begin():
            cfg = Config("alembic.ini")
            cfg.attributes["connection"] = conn
            command.downgrade(cfg, "20261209_0137")
            sql = conn.exec_driver_sql
            sql(f"insert into oryh.tenants (id, name, slug, email_domain) values "
                f"('{TENANT}', 'Test', 'store-key-test', 'store-key.test')")
            sql(f"insert into oryh.stores (id, tenant_id, store_code, name, channel) "
                f"values ('{STORE}', '{TENANT}', 'HK-01', 'Causeway Bay', 'offline')")

            def report(report_id, *, store_id=None, name=None, day="2026-11-01"):
                sid = f"'{store_id}'" if store_id else "null"
                nm = f"'{name}'" if name else "null"
                sql(f"insert into oryh.store_daily_reports (id, tenant_id, store_id, store_name_snapshot, "
                    f"business_date, reported_sales_amount) values ('{report_id}', '{TENANT}', {sid}, {nm}, "
                    f"'{day}', 100)")

            def blocked(match):
                with pytest.raises(DBAPIError, match=match), conn.begin_nested():
                    command.upgrade(cfg, "20261210_0138")
                assert sql("select version_num from oryh.alembic_version").scalar_one() == "20261209_0137"

            # a name no store carries
            report(KIOSK, name="Pop-up Kiosk West")
            blocked("1 store report\\(s\\) name no store")
            sql(f"update oryh.store_daily_reports set store_name_snapshot = ' HK-01 ' where id = '{KIOSK}'")

            # the store's own report for the day already exists: mapping would duplicate it
            report(TWIN, store_id=STORE)
            blocked("1 would duplicate")
            sql(f"update oryh.store_daily_reports set business_date = '2026-11-02' where id = '{TWIN}'")

            # two name-only reports for one store and day
            report(MAPPED, name="Causeway Bay")
            blocked("2 would duplicate")
            sql(f"update oryh.store_daily_reports set business_date = '2026-11-03' where id = '{MAPPED}'")

            assert sql("select count(*) from oryh.store_daily_reports").scalar_one() == 3, "nothing deleted"
            command.upgrade(cfg, "20261210_0138")
            rows = sql("select id::text, store_id::text, store_name_snapshot, "
                       "metadata_jsonb->>'store_id_mapped_by' from oryh.store_daily_reports order by id").all()
            assert rows == [
                (KIOSK, STORE, " HK-01 ", "20261210_0138"),
                (MAPPED, STORE, "Causeway Bay", "20261210_0138"),
                (TWIN, STORE, None, None),
            ]
            assert sql("select is_nullable from information_schema.columns where table_schema='oryh' "
                       "and table_name='store_daily_reports' and column_name='store_id'").scalar_one() == "NO"
            conn.rollback()
