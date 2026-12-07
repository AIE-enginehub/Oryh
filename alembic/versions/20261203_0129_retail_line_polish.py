"""Sales order line return linkage (`original_order_item_id`)

Revision ID: 20261203_0129
Revises: 20261203_0128
Create Date: 2026-12-03 11:48:00

Adds `sales_order_items.original_order_item_id` so return lines (both on
standalone returns and mixed sale+return receipts) can point directly to the
original sales order line they reverse.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261203_0129"
down_revision = "20261203_0128"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(
        f"alter table {s}.sales_order_items add column if not exists original_order_item_id uuid "
        f"references {s}.sales_order_items(id)"
    )
    op.execute(
        f"create index if not exists sales_order_items_original_item_idx "
        f"on {s}.sales_order_items (original_order_item_id)"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"drop index if exists {s}.sales_order_items_original_item_idx")
    op.execute(f"alter table {s}.sales_order_items drop column if exists original_order_item_id")
