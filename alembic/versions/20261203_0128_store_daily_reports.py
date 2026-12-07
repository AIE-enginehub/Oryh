"""Store daily operating reports

Revision ID: 20261203_0128
Revises: 20261203_0127
Create Date: 2026-12-01 16:35:00

Adds `store_daily_reports` keyed on `(tenant_id, store_id, business_date)` to
capture business date vs collection date, foot traffic, weather, daily/monthly
targets, manually reported sales, and customer profile snapshots.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261203_0128"
down_revision = "20261203_0127"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    op.execute(
        f"""
        create table if not exists {s}.store_daily_reports (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            store_id uuid not null references {s}.stores(id),
            business_date date not null,
            collected_date date,
            collected_at timestamptz,
            employee_id uuid references {s}.employees(id),
            foot_traffic integer,
            entering_traffic integer,
            transaction_count integer,
            weather_condition varchar(50),
            temp_min_c numeric(5, 2),
            temp_max_c numeric(5, 2),
            weather_notes varchar(200),
            daily_target_amount numeric(14, 2),
            monthly_target_amount numeric(14, 2),
            mtd_target_amount numeric(14, 2),
            reported_sales_amount numeric(14, 2),
            reported_units_sold numeric(14, 4),
            reported_return_amount numeric(14, 2),
            currency varchar(3) not null default 'CNY',
            customer_profile_jsonb jsonb not null default '{{}}'::jsonb,
            source varchar(50),
            remarks text,
            metadata_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            constraint store_daily_reports_store_date_uk
                unique (tenant_id, store_id, business_date),
            constraint store_daily_reports_foot_traffic_chk
                check (foot_traffic is null or foot_traffic >= 0),
            constraint store_daily_reports_tx_count_chk
                check (transaction_count is null or transaction_count >= 0),
            constraint store_daily_reports_temp_order_chk
                check (temp_max_c is null or temp_min_c is null or temp_max_c >= temp_min_c),
            constraint store_daily_reports_daily_target_chk
                check (daily_target_amount is null or daily_target_amount >= 0),
            constraint store_daily_reports_monthly_target_chk
                check (monthly_target_amount is null or monthly_target_amount >= 0)
        )
        """
    )
    op.execute(
        f"create index if not exists store_daily_reports_tenant_date_idx "
        f"on {s}.store_daily_reports (tenant_id, business_date)"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"drop table if exists {s}.store_daily_reports")
