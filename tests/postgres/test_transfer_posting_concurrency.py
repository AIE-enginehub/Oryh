"""One stock transfer, two postings at once. Stock must move once.

Review 2026-12-09, finding 1: `post_stock_transfer_outbound` judged "already
posted" from `outbound_posted_at` read without a lock — review R02's shipment
bug again. Two callers both posted: 20 on hand, a 6-unit transfer, 8 left.
The posting now locks the transfer row before reading the stamp, and the
ledger's unique (line, position) index for transfer rows is the last defence.
Deterministic shape: a barrier after the first read; realistic shape: N
callers, no barrier. Inbound is checked the same way.

Each race ends with the integrity audit's transfer checks (finding 10),
so they run on PostgreSQL too.

Findings 3 to 5 added a reversal and a guarded cancel. Each takes the same
lock, so a reversal racing a reversal, a reversal racing a receipt, and a
cancel racing a dispatch each leave one consistent answer.
"""

from __future__ import annotations

import threading
import uuid

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.deps import Actor
from app.models import InventoryItem, InventoryItemDetail, Product, StockTransfer, StockTransferItem, Tenant
from tests.conftest import audit_checks, run_checks
from tests.postgres.conftest import needs_postgres

pytestmark = [needs_postgres, pytest.mark.usefixtures("clean_tables")]


def make_actor(tenant_id: str) -> Actor:
    return Actor(tenant_id=tenant_id, kind="service", role="service", credential_id=uuid.uuid4().hex)


@pytest.fixture()
def transfer(pg_sessionmaker):
    with pg_sessionmaker() as db:
        tenant = Tenant(name="Transfer PG", email_domain="transfer-pg.example", slug="transfer-pg")
        db.add(tenant)
        db.flush()
        product = Product(tenant_id=tenant.id, name="Jacket", product_code="DJ-1")
        db.add(product)
        db.flush()
        source = InventoryItem(tenant_id=tenant.id, product_id=product.id, facility="Central",
                               quantity_on_hand=20, available_to_promise=20)
        db.add(source)
        db.flush()
        row = StockTransfer(tenant_id=tenant.id, transfer_no="ST-PG-1", from_facility="Central",
                            to_facility="Store", status="draft")
        db.add(row)
        db.flush()
        line = StockTransferItem(tenant_id=tenant.id, transfer_id=row.id, product_id=product.id,
                                 quantity=6, lot_id="", line_no=1)
        db.add(line)
        db.commit()
        return {"tenant_id": tenant.id, "transfer_id": row.id, "line_id": line.id, "source_id": source.id}


def post_in_thread(pg_sessionmaker, transfer, outcomes, *, side="outbound", barrier=None):
    from app.api import transfers as transfers_api

    original = transfers_api._locked_transfer

    def gated(*args, **kwargs):
        # the barrier sits right before the lock: both callers are past every
        # unlocked read and reach for the row at the same moment
        if barrier is not None:
            try:
                barrier.wait(timeout=3)
            except threading.BrokenBarrierError:
                pass
        return original(*args, **kwargs)

    actor = make_actor(transfer["tenant_id"])
    calls = {
        "outbound": lambda db: transfers_api.post_stock_transfer_outbound(transfer["transfer_id"], actor, db),
        "inbound": lambda db: transfers_api.post_stock_transfer_inbound(
            transfer["transfer_id"], actor, db, transfers_api.PostInboundTransferRequest(received_in_full=True)),
        "reverse": lambda db: transfers_api.reverse_stock_transfer_outbound(transfer["transfer_id"], actor, db),
        "cancel": lambda db: transfers_api.update_stock_transfer(
            transfer["transfer_id"], transfers_api.UpdateStockTransferRequest(status="cancelled"), actor, db),
    }
    try:
        with pg_sessionmaker() as db:
            transfers_api._locked_transfer = gated
            try:
                calls[side](db)
            finally:
                transfers_api._locked_transfer = original
        outcomes.append(f"{side}:ok")
    except HTTPException as exc:
        outcomes.append(f"{side}:{exc.status_code}")
    except Exception as exc:  # noqa: BLE001
        outcomes.append(repr(exc))


def run(pg_sessionmaker, transfer, callers: int | list[str], *, side="outbound", barrier=None) -> list:
    outcomes: list = []
    sides = callers if isinstance(callers, list) else [side] * callers
    threads = [threading.Thread(target=post_in_thread, args=(pg_sessionmaker, transfer, outcomes),
                                kwargs={"side": one, "barrier": barrier})
               for one in sides]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    return outcomes


def ledger(pg_sessionmaker, transfer) -> dict[str, tuple[float, int]]:
    """Per facility: quantity on hand and the number of transfer rows."""
    with pg_sessionmaker() as db:
        positions = db.scalars(select(InventoryItem).where(InventoryItem.tenant_id == transfer["tenant_id"])).all()
        return {
            pos.facility: (
                float(pos.quantity_on_hand),
                int(db.scalar(select(func.count()).select_from(InventoryItemDetail).where(
                    InventoryItemDetail.inventory_item_id == pos.id,
                    InventoryItemDetail.entity_type == "stock_transfer_item"))),
            )
            for pos in positions
        }


def assert_audit_clean(pg_sessionmaker) -> None:
    """The integrity audit's transfer checks (finding 10), run on PostgreSQL
    over whatever the race left: every outcome must be one the audit accepts."""
    found = run_checks(pg_sessionmaker, audit_checks("stock transfer"))
    assert len(found) == 6 and set(found.values()) == {0}, found


def test_two_outbound_postings_move_stock_once(pg_sessionmaker, transfer) -> None:
    outcomes = run(pg_sessionmaker, transfer, 2, barrier=threading.Barrier(2))
    assert sorted(outcomes) == ["outbound:409", "outbound:ok"], outcomes
    assert ledger(pg_sessionmaker, transfer) == {"Central": (14.0, 1)}, "one row, stock 20 → 14"
    assert_audit_clean(pg_sessionmaker)


def test_many_outbound_postings_move_stock_once(pg_sessionmaker, transfer) -> None:
    outcomes = run(pg_sessionmaker, transfer, 5)
    assert outcomes.count("outbound:ok") == 1 and outcomes.count("outbound:409") == 4, outcomes
    assert ledger(pg_sessionmaker, transfer) == {"Central": (14.0, 1)}
    assert_audit_clean(pg_sessionmaker)


def test_two_inbound_postings_receive_once(pg_sessionmaker, transfer) -> None:
    assert run(pg_sessionmaker, transfer, 1) == ["outbound:ok"]
    outcomes = run(pg_sessionmaker, transfer, 2, side="inbound", barrier=threading.Barrier(2))
    assert sorted(outcomes) == ["inbound:409", "inbound:ok"], outcomes
    assert ledger(pg_sessionmaker, transfer) == {"Central": (14.0, 1), "Store": (6.0, 1)}
    assert_audit_clean(pg_sessionmaker)


def test_the_ledger_refuses_a_second_row_for_one_line_at_one_position(pg_sessionmaker, transfer) -> None:
    """The index alone, with the endpoint's lock out of the way."""
    def row(db):
        return InventoryItemDetail(tenant_id=transfer["tenant_id"], inventory_item_id=transfer["source_id"],
                                   quantity_on_hand_diff=-6, available_to_promise_diff=-6, reason="transfer",
                                   entity_type="stock_transfer_item", entity_id=transfer["line_id"])

    with pg_sessionmaker() as db:
        db.add(row(db))
        db.commit()
        db.add(row(db))
        with pytest.raises(IntegrityError):
            db.commit()


def test_two_reversals_bring_the_goods_back_once(pg_sessionmaker, transfer) -> None:
    assert run(pg_sessionmaker, transfer, 1) == ["outbound:ok"]
    outcomes = run(pg_sessionmaker, transfer, 2, side="reverse", barrier=threading.Barrier(2))
    assert sorted(outcomes) == ["reverse:409", "reverse:ok"], outcomes
    assert ledger(pg_sessionmaker, transfer) == {"Central": (20.0, 2)}, "one row out, one row back"
    assert_audit_clean(pg_sessionmaker)


def test_a_reversal_racing_a_receipt_leaves_one_of_them(pg_sessionmaker, transfer) -> None:
    """Either the goods came back or they arrived — never both."""
    assert run(pg_sessionmaker, transfer, 1) == ["outbound:ok"]
    outcomes = run(pg_sessionmaker, transfer, ["reverse", "inbound"], barrier=threading.Barrier(2))
    assert sorted(o.split(":")[1] for o in outcomes) == ["409", "ok"], outcomes
    if "reverse:ok" in outcomes:
        assert ledger(pg_sessionmaker, transfer) == {"Central": (20.0, 2)}
    else:
        assert ledger(pg_sessionmaker, transfer) == {"Central": (14.0, 1), "Store": (6.0, 1)}
    assert_audit_clean(pg_sessionmaker)


def test_a_cancel_racing_a_dispatch_never_leaves_cancelled_goods_in_transit(pg_sessionmaker, transfer) -> None:
    outcomes = run(pg_sessionmaker, transfer, ["cancel", "outbound"], barrier=threading.Barrier(2))
    with pg_sessionmaker() as db:
        row = db.get(StockTransfer, transfer["transfer_id"])
        assert not (row.status == "cancelled" and row.outbound_posted_at is not None), outcomes
    if "cancel:ok" in outcomes:
        assert "outbound:409" in outcomes and ledger(pg_sessionmaker, transfer) == {"Central": (20.0, 0)}
    else:
        assert outcomes.count("outbound:ok") == 1 and ledger(pg_sessionmaker, transfer) == {"Central": (14.0, 1)}
    assert_audit_clean(pg_sessionmaker)


def test_the_ledger_takes_one_row_back_beside_one_row_out(pg_sessionmaker, transfer) -> None:
    """The direction is part of the index key: a reversal fits, a second fails."""
    def row(diff):
        return InventoryItemDetail(tenant_id=transfer["tenant_id"], inventory_item_id=transfer["source_id"],
                                   quantity_on_hand_diff=diff, available_to_promise_diff=diff, reason="transfer",
                                   entity_type="stock_transfer_item", entity_id=transfer["line_id"])

    with pg_sessionmaker() as db:
        db.add(row(-6))
        db.add(row(6))
        db.commit()
        db.add(row(6))
        with pytest.raises(IntegrityError):
            db.commit()
