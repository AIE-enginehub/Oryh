"""Historical inventory snapshots (daily, month-end, product/SKU, expected in/out)

Revision ID: 20261203_0125
Revises: 20261202_0124
Create Date: 2026-12-01 15:10:00

Adds `inventory_snapshots` to store historical daily and month-end inventory
at product or SKU granularity, with explicit `expected_in` / `expected_out`
metrics and a strict distinction between observed zero (`0`), negative stock
(`< 0`), and missing observations (`observation_status='missing'`, `NULL`).
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261203_0125"
down_revision = "20261202_0124"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    op.execute(
        f"""
        create table if not exists {s}.inventory_snapshots (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            snapshot_type varchar(20) not null,
            snapshot_date date not null,
            period_key varchar(16),
            product_id uuid not null references {s}.products(id),
            sku_id uuid references {s}.product_skus(id),
            facility varchar(100) not null default '',
            facility_id uuid references {s}.facilities(id),
            lot_id varchar(64) not null default '',
            observation_status varchar(20) not null default 'observed',
            quantity_on_hand numeric(14, 4),
            available_to_promise numeric(14, 4),
            expected_in numeric(14, 4),
            expected_out numeric(14, 4),
            unit_cost numeric(12, 2),
            stock_value numeric(14, 2),
            currency varchar(3) not null default 'CNY',
            source varchar(50),
            collected_at timestamptz,
            remarks text,
            metadata_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            constraint inventory_snapshots_snapshot_type_chk
                check (snapshot_type in ('daily', 'month_end')),
            constraint inventory_snapshots_observation_status_chk
                check (observation_status in ('missing', 'observed')),
            constraint inventory_snapshots_observation_chk
                check (
                    (observation_status = 'observed' and quantity_on_hand is not null)
                    or (observation_status = 'missing' and quantity_on_hand is null)
                ),
            constraint inventory_snapshots_expected_in_chk
                check (expected_in is null or expected_in >= 0),
            constraint inventory_snapshots_expected_out_chk
                check (expected_out is null or expected_out >= 0)
        )
        """
    )
    op.execute(
        f"create unique index if not exists inventory_snapshots_product_uk "
        f"on {s}.inventory_snapshots (tenant_id, snapshot_type, snapshot_date, facility, lot_id, product_id) "
        f"where sku_id is null"
    )
    op.execute(
        f"create unique index if not exists inventory_snapshots_sku_uk "
        f"on {s}.inventory_snapshots (tenant_id, snapshot_type, snapshot_date, facility, lot_id, sku_id) "
        f"where sku_id is not null"
    )
    op.execute(
        f"create index if not exists inventory_snapshots_tenant_type_date_idx "
        f"on {s}.inventory_snapshots (tenant_id, snapshot_type, snapshot_date)"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"drop table if exists {s}.inventory_snapshots")
