"""Price rules: a workspace's promotions, quantity breaks and channel prices

Revision ID: 20261207_0132
Revises: 20261207_0131
Create Date: 2026-12-06 12:00:00

Plan docs/plans/price-rules-2026-12-06.md, phase A. A rule records terms the
business set: a fixed price, or a percentage or amount off a price-book
entry, for a scope (product, SKU or category; optionally a customer, customer
type, sales channel or store), a quantity floor and a window. There is no
priority: which applicable price to use is the workspace's policy, applied by
the agent over `GET /price-candidates`.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261207_0132"
down_revision = "20261207_0131"
branch_labels = None
depends_on = None

TENANT_MATCH = "tenant_id::text = current_setting('app.tenant_id', true)"
PLATFORM_ON = "current_setting('app.is_platform_admin', true) = 'on'"


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(
        f"""
        create table if not exists {s}.price_rules (
          id uuid primary key,
          tenant_id uuid not null,
          name varchar(200) not null,
          rule_type varchar(20) not null,
          value numeric(12,2) not null,
          currency varchar(3),
          base_price_type varchar(50),
          product_id uuid references {s}.products(id),
          sku_id uuid references {s}.product_skus(id),
          product_category_id uuid references {s}.product_categories(id),
          customer_id uuid references {s}.customers(id),
          customer_type varchar(50),
          sales_channel_id uuid references {s}.sales_channels(id),
          store_id uuid references {s}.stores(id),
          min_quantity numeric(14,4),
          effective_from date,
          effective_to date,
          status varchar(20) not null default 'active',
          note text,
          created_at timestamptz not null default now(),
          updated_at timestamptz not null default now(),
          constraint price_rules_rule_type_chk check (rule_type in ('amount_off', 'fixed_price', 'percent_off')),
          constraint price_rules_status_chk check (status in ('active', 'archived')),
          constraint price_rules_value_chk check (
            (rule_type = 'fixed_price' and value >= 0)
            or (rule_type = 'percent_off' and value > 0 and value <= 100)
            or (rule_type = 'amount_off' and value > 0)),
          constraint price_rules_currency_chk check (rule_type = 'percent_off' or currency is not null),
          constraint price_rules_base_chk check (
            (rule_type = 'fixed_price' and base_price_type is null)
            or (rule_type <> 'fixed_price' and base_price_type is not null)),
          constraint price_rules_goods_chk check (
            product_id is not null or sku_id is not null or product_category_id is not null),
          constraint price_rules_quantity_chk check (min_quantity is null or min_quantity > 0),
          constraint price_rules_window_chk check (
            effective_from is null or effective_to is null or effective_to > effective_from)
        )
        """
    )
    for column in ("tenant_id", "product_id", "sku_id", "product_category_id", "customer_id",
                   "sales_channel_id", "store_id"):
        op.execute(f"create index if not exists price_rules_{column}_idx on {s}.price_rules ({column})")
    op.execute(f"alter table {s}.price_rules enable row level security")
    op.execute(f"drop policy if exists tenant_isolation on {s}.price_rules")
    op.execute(
        f"""
        create policy tenant_isolation on {s}.price_rules
          using ({TENANT_MATCH} or {PLATFORM_ON})
          with check ({TENANT_MATCH})
        """
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    op.execute(f'drop table if exists "{schema}".price_rules')
