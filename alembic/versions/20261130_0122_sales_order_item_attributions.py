"""Sales order item multi-staff attributions

Revision ID: 20261130_0122
Revises: 20261130_0121
Create Date: 2026-11-30 16:45:00

Adds `sales_order_item_attributions` so a single sales order line can be split
across multiple employees with explicit share ratios, optional explicit share
amounts, unattributed status, and ranking eligibility.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261130_0122"
down_revision = "20261130_0121"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    op.execute(
        f"""
        create table if not exists {s}.sales_order_item_attributions (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            order_item_id uuid not null references {s}.sales_order_items(id),
            employee_id uuid references {s}.employees(id),
            attribution_status varchar(20) not null default 'attributed',
            share_ratio numeric(7, 6) not null,
            share_amount numeric(12, 2),
            eligible_for_ranking boolean not null default true,
            role varchar(50),
            notes text,
            metadata_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            deleted_at timestamptz,
            constraint sales_order_item_attributions_attribution_status_chk
                check (attribution_status in ('attributed', 'unattributed')),
            constraint sales_order_item_attributions_ratio_chk
                check (share_ratio > 0 and share_ratio <= 1),
            constraint sales_order_item_attributions_status_employee_chk
                check (
                    (attribution_status = 'attributed' and employee_id is not null)
                    or (attribution_status = 'unattributed' and employee_id is null)
                )
        )
        """
    )
    op.execute(
        f"create index if not exists sales_order_item_attributions_tenant_idx "
        f"on {s}.sales_order_item_attributions (tenant_id)"
    )
    op.execute(
        f"create index if not exists sales_order_item_attributions_order_item_idx "
        f"on {s}.sales_order_item_attributions (order_item_id)"
    )
    op.execute(
        f"create index if not exists sales_order_item_attributions_employee_idx "
        f"on {s}.sales_order_item_attributions (employee_id)"
    )
    op.execute(
        f"create unique index if not exists sales_order_item_attributions_employee_uk "
        f"on {s}.sales_order_item_attributions (tenant_id, order_item_id, employee_id) "
        f"where deleted_at is null and employee_id is not null"
    )
    op.execute(
        f"create unique index if not exists sales_order_item_attributions_unattributed_uk "
        f"on {s}.sales_order_item_attributions (tenant_id, order_item_id) "
        f"where deleted_at is null and attribution_status = 'unattributed'"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"drop table if exists {s}.sales_order_item_attributions")
