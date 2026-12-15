"""Dropping the fulfilment counter must never discard a figure a client stated.

Review 2026-12-09, finding 4: `transfer_request_items.fulfilled_quantity` was
a counter the server bumped at transfer creation. A value the linked transfer
lines do not account for was typed by a client, so it blocks the upgrade;
one the lines account for is recomputable and goes.
"""

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.exc import DBAPIError

from tests.postgres.conftest import needs_postgres

TENANT = "00000000-0000-4999-8000-000000000011"
PRODUCT = "00000000-0000-4999-8000-000000000012"
REQUEST = "00000000-0000-4999-8000-000000000013"
ITEM = "00000000-0000-4999-8000-000000000014"


@needs_postgres
def test_a_stated_counter_blocks_and_an_accounted_one_is_dropped(pg_sessionmaker):
    # Roll the entire experiment back before returning the shared test schema.
    with pg_sessionmaker().get_bind().connect() as conn:
        with conn.begin():
            cfg = Config("alembic.ini")
            cfg.attributes["connection"] = conn
            command.downgrade(cfg, "20261209_0136")
            sql = conn.exec_driver_sql
            sql(f"insert into oryh.tenants (id, name, slug, email_domain) values "
                f"('{TENANT}', 'Test', 'counter-test', 'counter.test')")
            sql(f"insert into oryh.products (id, tenant_id, name) values ('{PRODUCT}', '{TENANT}', 'Jacket')")
            sql(f"insert into oryh.transfer_requests (id, tenant_id, request_no, from_facility, to_facility) "
                f"values ('{REQUEST}', '{TENANT}', 'TR-1', 'Central', 'Store')")
            sql(f"insert into oryh.transfer_request_items "
                f"(id, tenant_id, request_id, product_id, requested_quantity, fulfilled_quantity) "
                f"values ('{ITEM}', '{TENANT}', '{REQUEST}', '{PRODUCT}', 5, 3)")

            with pytest.raises(DBAPIError, match="no transfer line accounts for"), conn.begin_nested():
                command.upgrade(cfg, "20261209_0137")
            assert sql("select version_num from oryh.alembic_version").scalar_one() == "20261209_0136"
            assert sql(f"select fulfilled_quantity from oryh.transfer_request_items where id='{ITEM}'"
                       ).scalar_one() == 3

            # Both linked lines must count. An unlinked line is not evidence.
            sql(f"insert into oryh.stock_transfers (id, tenant_id, transfer_no, from_facility, to_facility) "
                f"values ('00000000-0000-4999-8000-000000000015', '{TENANT}', 'ST-1', 'Central', 'Store')")
            sql(f"insert into oryh.stock_transfer_items "
                f"(id, tenant_id, transfer_id, product_id, quantity, transfer_request_item_id) values "
                f"(gen_random_uuid(), '{TENANT}', '00000000-0000-4999-8000-000000000015', '{PRODUCT}', 1, '{ITEM}'),"
                f"(gen_random_uuid(), '{TENANT}', '00000000-0000-4999-8000-000000000015', '{PRODUCT}', 2, '{ITEM}'),"
                f"(gen_random_uuid(), '{TENANT}', '00000000-0000-4999-8000-000000000015', '{PRODUCT}', 4, null)")
            command.upgrade(cfg, "20261209_0137")
            assert sql("select count(*) from information_schema.columns where table_schema='oryh' "
                       "and table_name='transfer_request_items' and column_name='fulfilled_quantity'"
                       ).scalar_one() == 0
            conn.rollback()
