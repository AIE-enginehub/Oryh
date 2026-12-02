"""Retail transactions & settlements: anonymous payments, nullable employee_id,
direct sales-order settlement, and 4-decimal quantity precision

Revision ID: 20261130_0121
Revises: 20261130_0120
Create Date: 2026-11-30 16:10:00

Closes out retail transaction and payment settlement gaps:
- Allows anonymous retail payments (0 counterparties) while still forbidding >1.
- Allows nullable `employee_id` on `sales_orders`, `purchase_orders`, and `payments`.
- Adds `sales_orders.applied_amount` and `payment_applications.sales_order_id`
  so retail POS receipts and returns can be settled directly without a B2B invoice.
- Widens order, shipment, and inventory quantity columns from numeric(12, 2) to
  numeric(14, 4) to preserve weighing/measurement precision.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261130_0121"
down_revision = "20261130_0120"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    # 1. Nullable employee_id on sales_orders, purchase_orders, payments
    op.execute(f"alter table {s}.sales_orders alter column employee_id drop not null")
    op.execute(f"alter table {s}.purchase_orders alter column employee_id drop not null")
    op.execute(f"alter table {s}.payments alter column employee_id drop not null")

    # 2. Anonymous retail payments: relax counterparty count from = 1 to <= 1
    op.execute(f"alter table {s}.payments drop constraint if exists payments_single_counterparty_ck")
    op.execute(
        f"alter table {s}.payments add constraint payments_single_counterparty_ck check ("
        f"(case when customer_id is null then 0 else 1 end) "
        f"+ (case when vendor_id is null then 0 else 1 end) "
        f"+ (case when payee_employee_id is null then 0 else 1 end) <= 1)"
    )

    # 3. Direct settlement against sales_orders
    op.execute(
        f"alter table {s}.sales_orders add column if not exists applied_amount numeric(12, 2) default 0 not null"
    )
    op.execute(
        f"alter table {s}.payment_applications add column if not exists sales_order_id uuid "
        f"references {s}.sales_orders(id)"
    )
    op.execute(
        f"create index if not exists payment_applications_sales_order_id_idx "
        f"on {s}.payment_applications (sales_order_id)"
    )
    op.execute(f"alter table {s}.payment_applications drop constraint if exists payment_applications_single_target_ck")
    op.execute(
        f"alter table {s}.payment_applications add constraint payment_applications_single_target_ck check ("
        f"(case when invoice_id is null then 0 else 1 end) "
        f"+ (case when expense_claim_id is null then 0 else 1 end) "
        f"+ (case when billing_account_id is null then 0 else 1 end) "
        f"+ (case when to_payment_id is null then 0 else 1 end) "
        f"+ (case when sales_order_id is null then 0 else 1 end) = 1)"
    )

    # 4. 4-decimal quantity precision for weighing/measurement
    for table, column in (
        ("sales_order_items", "quantity"),
        ("purchase_order_items", "quantity"),
        ("purchase_order_items", "received_quantity"),
        ("shipment_items", "quantity"),
        ("inventory_items", "quantity_on_hand"),
        ("inventory_items", "available_to_promise"),
        ("inventory_item_details", "quantity_on_hand_diff"),
        ("inventory_item_details", "available_to_promise_diff"),
    ):
        op.execute(f"alter table {s}.{table} alter column {column} type numeric(14, 4)")


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    for table, column in (
        ("inventory_item_details", "available_to_promise_diff"),
        ("inventory_item_details", "quantity_on_hand_diff"),
        ("inventory_items", "available_to_promise"),
        ("inventory_items", "quantity_on_hand"),
        ("shipment_items", "quantity"),
        ("purchase_order_items", "received_quantity"),
        ("purchase_order_items", "quantity"),
        ("sales_order_items", "quantity"),
    ):
        op.execute(f"alter table {s}.{table} alter column {column} type numeric(12, 2)")

    op.execute(f"alter table {s}.payment_applications drop constraint if exists payment_applications_single_target_ck")
    op.execute(f"drop index if exists {s}.payment_applications_sales_order_id_idx")
    op.execute(f"alter table {s}.payment_applications drop column if exists sales_order_id")
    op.execute(
        f"alter table {s}.payment_applications add constraint payment_applications_single_target_ck check ("
        f"(case when invoice_id is null then 0 else 1 end) "
        f"+ (case when expense_claim_id is null then 0 else 1 end) "
        f"+ (case when billing_account_id is null then 0 else 1 end) "
        f"+ (case when to_payment_id is null then 0 else 1 end) = 1)"
    )
    op.execute(f"alter table {s}.sales_orders drop column if exists applied_amount")

    op.execute(f"alter table {s}.payments drop constraint if exists payments_single_counterparty_ck")
    op.execute(
        f"alter table {s}.payments add constraint payments_single_counterparty_ck check ("
        f"(case when customer_id is null then 0 else 1 end) "
        f"+ (case when vendor_id is null then 0 else 1 end) "
        f"+ (case when payee_employee_id is null then 0 else 1 end) = 1)"
    )
