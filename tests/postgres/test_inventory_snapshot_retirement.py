"""Retirement must never discard legacy evidence or invent movements."""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import DBAPIError

from tests.postgres.conftest import needs_postgres


@needs_postgres
def test_nonempty_blocks_and_empty_retires_without_posting(pg_sessionmaker):
    # Roll the entire experiment back before returning the shared test schema.
    with pg_sessionmaker().get_bind().connect() as conn:
        with conn.begin():
            cfg = Config("alembic.ini")
            cfg.attributes["connection"] = conn
            command.downgrade(cfg, "20261208_0134")
            sql = conn.exec_driver_sql
            assert sql("select relrowsecurity from pg_class where oid='oryh.inventory_snapshots'::regclass").scalar_one()
            sql("insert into oryh.tenants (id, name, slug, email_domain) values "
                "('00000000-0000-4999-8000-000000000001', 'Test', 'retirement-test', 'retirement.test')")
            sql("insert into oryh.products (id, tenant_id, name) select "
                "'00000000-0000-4999-8000-000000000002', id, 'Test product' from oryh.tenants where slug='retirement-test'")
            sql("insert into oryh.inventory_snapshots "
                "(id, tenant_id, product_id, snapshot_type, snapshot_date, quantity_on_hand, source) "
                "select gen_random_uuid(), tenant_id, id, 'daily', date '2026-12-08', 0, 'manual count' "
                "from oryh.products where id='00000000-0000-4999-8000-000000000002'")
            before = sql("select count(*) from oryh.inventory_item_details").scalar_one()
            with pytest.raises(DBAPIError, match="retirement refused"), conn.begin_nested():
                command.upgrade(cfg, "20261209_0135")
            assert sql("select quantity_on_hand from oryh.inventory_snapshots").scalar_one() == 0
            assert sql("select version_num from oryh.alembic_version").scalar_one() == "20261208_0134"
            # Only the test fixture is cleared here, never by the migration.
            sql("delete from oryh.inventory_snapshots")
            command.upgrade(cfg, "20261209_0135")
            assert sql("select to_regclass('oryh.inventory_snapshots')").scalar_one() is None
            assert sql("select count(*) from oryh.inventory_item_details").scalar_one() == before
            conn.rollback()
