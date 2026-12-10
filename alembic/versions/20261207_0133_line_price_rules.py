"""Which price rule a quotation or order line used

Revision ID: 20261207_0133
Revises: 20261207_0132
Create Date: 2026-12-07 12:00:00

Plan docs/plans/price-rules-2026-12-06.md, phase B. A line may name the
rule its price came from. The server checks only that the rule applied to
the line on its document's day; the price itself stays the agent's. With the
rule named, `GET /price-rules/{id}/usage` can say which lines used it.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261207_0133"
down_revision = "20261207_0132"
branch_labels = None
depends_on = None

TABLES = ("sales_quotation_items", "sales_order_items")


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    for table in TABLES:
        op.execute(f"alter table {s}.{table} add column if not exists price_rule_id uuid")
        op.execute(f"alter table {s}.{table} add constraint {table}_price_rule_id_fkey "
                   f"foreign key (price_rule_id) references {s}.price_rules(id)")
        op.execute(f"create index if not exists ix_{table}_price_rule_id on {s}.{table} (price_rule_id)")


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    # which rule a line used is a recorded fact; a downgrade does not erase it
    for table in TABLES:
        op.execute(f"""
            do $$ begin
              if exists (select 1 from {s}.{table} where price_rule_id is not null) then
                raise exception '{table} name the price rules they used; they cannot be downgraded';
              end if;
            end $$
            """)
    for table in TABLES:
        op.execute(f"drop index if exists {s}.ix_{table}_price_rule_id")
        op.execute(f"alter table {s}.{table} drop column if exists price_rule_id")
