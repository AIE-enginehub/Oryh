"""Concurrent retail imports must agree on a single source document."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from app.models import Tenant
from tests.postgres.conftest import needs_postgres

pytestmark = [needs_postgres, pytest.mark.usefixtures("clean_tables")]


@pytest.mark.parametrize("family", ["order", "payment"])
def test_concurrent_source_number_claims_reuse_one_document(pg_sessionmaker, family):
    from app.schemas import BulkPaymentRow, BulkSalesOrderRow
    from app.services.document_import import bulk_import_documents

    with pg_sessionmaker.begin() as db:
        tenant = Tenant(name="Retail", slug="retail", email_domain="retail.example")
        db.add(tenant)
        db.flush()
        tenant_id = tenant.id
    sync = Barrier(2)

    def send(_):
        with pg_sessionmaker.begin() as db:
            row = (BulkPaymentRow(payment_no="POS-1", direction="inbound", amount=19.125, status="paid")
                   if family == "payment" else BulkSalesOrderRow(order_no="POS-1", title="POS sale",
                   items=[{"line_no": 1, "quantity": 1, "unit_price": 19}]))
            sync.wait(timeout=10)
            result = bulk_import_documents(db, tenant_id=tenant_id, family=family, rows=[row],
                                           machine_states={"draft", "paid"}, initial_state="draft",
                                           on_existing="skip")["results"][0]
            if family == "payment":
                assert str(result["payment"]["amount"]) == "19.13"
            return result

    with ThreadPoolExecutor(max_workers=2) as pool:
        a, b = pool.map(send, range(2))
    assert a["id"] == b["id"] and {a["outcome"], b["outcome"]} == {"created", "unchanged"}
