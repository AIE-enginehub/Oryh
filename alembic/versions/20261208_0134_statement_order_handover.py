"""A customer statement may show an order passing to its invoice

Revision ID: 20261208_0134
Revises: 20261207_0133
Create Date: 2026-12-08 09:00:00

Review docs/finance-budget-review-2026-12-08.md, FIN-01. An order settled
directly is a claim on the customer until an invoice naming it counts; from
that day the invoice is. A statement spanning that day records the handover
as an `order_invoiced` line, so the order and its invoice never both count
and the order never drops out before its invoice is issued.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261208_0134"
down_revision = "20261207_0133"
branch_labels = None
depends_on = None

ENTITY_TYPES = ("invoice", "invoice_offset", "payment", "payment_application", "sales_order")


def _entity_check(s: str, values: tuple[str, ...]) -> None:
    listed = ", ".join(f"'{value}'" for value in values)
    op.execute(f"alter table {s}.customer_statement_items "
               f"drop constraint if exists customer_statement_items_entity_type_chk")
    op.execute(f"alter table {s}.customer_statement_items add constraint customer_statement_items_entity_type_chk "
               f"check (entity_type in ({listed}))")


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    _entity_check(f'"{schema}"', (*ENTITY_TYPES, "order_invoiced"))


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    # a frozen statement is never rewritten, not even by a downgrade
    op.execute(f"""
        do $$ begin
          if exists (select 1 from {s}.customer_statement_items where entity_type = 'order_invoiced') then
            raise exception 'customer statements carry order_invoiced lines; they cannot be downgraded';
          end if;
        end $$
        """)
    _entity_check(s, ENTITY_TYPES)
