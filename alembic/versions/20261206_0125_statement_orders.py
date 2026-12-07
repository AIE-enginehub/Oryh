"""Customer statements may include sales orders settled directly

Revision ID: 20261206_0125
Revises: 20261202_0124
Create Date: 2026-12-06 09:00:00

Plan docs/plans/statements-and-aging-2026-11-30.md, §11 (phase 4). Whether a
workspace's uninvoiced orders are claims on the customer is the agent's call;
a statement freezes that call as `includes_orders`, and such a statement may
carry an order or return as a `sales_order` line.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261206_0125"
down_revision = "20261202_0124"
branch_labels = None
depends_on = None

ENTITY_TYPES = ("invoice", "invoice_offset", "payment", "payment_application")


def _entity_check(s: str, values: tuple[str, ...]) -> None:
    listed = ", ".join(f"'{value}'" for value in values)
    op.execute(f"alter table {s}.customer_statement_items "
               f"drop constraint if exists customer_statement_items_entity_type_chk")
    op.execute(f"alter table {s}.customer_statement_items add constraint customer_statement_items_entity_type_chk "
               f"check (entity_type in ({listed}))")


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"alter table {s}.customer_statements "
               f"add column if not exists includes_orders boolean not null default false")
    _entity_check(s, (*ENTITY_TYPES, "sales_order"))


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    # a frozen statement is never rewritten, not even by a downgrade
    op.execute(f"""
        do $$ begin
          if exists (select 1 from {s}.customer_statement_items where entity_type = 'sales_order') then
            raise exception 'customer statements carry sales_order lines; they cannot be downgraded';
          end if;
        end $$
        """)
    _entity_check(s, ENTITY_TYPES)
    op.execute(f"alter table {s}.customer_statements drop column if exists includes_orders")
