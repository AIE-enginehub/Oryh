"""Signed order quantities and negative return totals

Revision ID: 20261130_0120
Revises: 20261129_0119
Create Date: 2026-11-30 14:10:00

Order lines may carry negative quantities (mixed sale+return receipts on
`order_kind='order'`) and return documents (`order_kind='return'`) carry
negative line quantities and non-positive amounts/totals on both sales and
purchase orders. Existing return rows with positive quantities or totals are
flipped to negative so net sums stay consistent across orders and returns.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261130_0120"
down_revision = "20261129_0119"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    op.execute(f"alter table {s}.sales_order_items drop constraint if exists sales_order_items_amount_chk")
    op.execute(f"alter table {s}.sales_order_items drop constraint if exists sales_order_items_quantity_chk")
    op.execute(f"alter table {s}.sales_orders drop constraint if exists sales_orders_total_amount_chk")
    op.execute(f"alter table {s}.purchase_order_items drop constraint if exists purchase_order_items_quantity_chk")
    op.execute(f"alter table {s}.purchase_orders drop constraint if exists purchase_orders_total_amount_chk")

    # Normalize pre-existing return rows whose quantities/amounts were recorded positive.
    op.execute(
        f"update {s}.sales_order_items i "
        f"set quantity = -abs(i.quantity), "
        f"    amount = case when i.amount is null then null else -abs(i.amount) end "
        f"from {s}.sales_orders o "
        f"where i.order_id = o.id and o.order_kind = 'return' "
        f"  and (i.quantity > 0 or i.amount > 0)"
    )
    op.execute(
        f"update {s}.sales_orders "
        f"set total_amount = -abs(total_amount) "
        f"where order_kind = 'return' and total_amount > 0"
    )
    op.execute(
        f"update {s}.purchase_order_items i "
        f"set quantity = -abs(i.quantity), "
        f"    amount = case when i.amount is null then null else -abs(i.amount) end "
        f"from {s}.purchase_orders o "
        f"where i.po_id = o.id and o.order_kind = 'return' "
        f"  and (i.quantity > 0 or i.amount > 0)"
    )
    op.execute(
        f"update {s}.purchase_orders "
        f"set total_amount = -abs(total_amount) "
        f"where order_kind = 'return' and total_amount > 0"
    )

    op.execute(
        f"alter table {s}.sales_order_items "
        f"add constraint sales_order_items_quantity_chk check (quantity <> 0)"
    )
    op.execute(
        f"alter table {s}.sales_orders "
        f"add constraint sales_orders_total_amount_chk check ("
        f"(order_kind <> 'return') or (total_amount is null) or (total_amount <= 0))"
    )
    op.execute(
        f"alter table {s}.purchase_order_items "
        f"add constraint purchase_order_items_quantity_chk check (quantity <> 0)"
    )
    op.execute(
        f"alter table {s}.purchase_orders "
        f"add constraint purchase_orders_total_amount_chk check ("
        f"(order_kind <> 'return') or (total_amount is null) or (total_amount <= 0))"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    op.execute(f"alter table {s}.purchase_orders drop constraint if exists purchase_orders_total_amount_chk")
    op.execute(f"alter table {s}.purchase_order_items drop constraint if exists purchase_order_items_quantity_chk")
    op.execute(f"alter table {s}.sales_orders drop constraint if exists sales_orders_total_amount_chk")
    op.execute(f"alter table {s}.sales_order_items drop constraint if exists sales_order_items_quantity_chk")

    op.execute(
        f"alter table {s}.sales_order_items "
        f"add constraint sales_order_items_quantity_chk check (quantity > 0)"
    )
    op.execute(
        f"alter table {s}.sales_order_items "
        f"add constraint sales_order_items_amount_chk check ((amount is null) or (amount >= 0))"
    )
    op.execute(
        f"alter table {s}.sales_orders "
        f"add constraint sales_orders_total_amount_chk check ((total_amount is null) or (total_amount >= 0))"
    )
