"""Transfer requests and actual stock transfers

Revision ID: 20261130_0123
Revises: 20261130_0122
Create Date: 2026-11-30 16:58:00

Separates planned transfer requests (`transfer_requests` + `transfer_request_items`)
from actual stock transfers (`stock_transfers` + `stock_transfer_items`), with
two-stage idempotent inventory posting (`outbound_posted_at`, `inbound_posted_at`)
and explicit shipped vs received quantities.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261130_0123"
down_revision = "20261130_0122"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    op.execute(
        f"""
        create table if not exists {s}.transfer_requests (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            request_no varchar(64) not null,
            from_facility varchar(100) not null,
            from_facility_id uuid references {s}.facilities(id),
            to_facility varchar(100) not null,
            to_facility_id uuid references {s}.facilities(id),
            employee_id uuid references {s}.employees(id),
            title varchar(200),
            request_date date,
            expected_date date,
            status varchar(30) not null default 'draft',
            remarks text,
            custom_fields_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            deleted_at timestamptz,
            constraint transfer_requests_request_no_uk unique (tenant_id, request_no),
            constraint transfer_requests_distinct_facilities_chk check (from_facility <> to_facility)
        )
        """
    )
    op.execute(
        f"create index if not exists transfer_requests_tenant_status_idx "
        f"on {s}.transfer_requests (tenant_id, status, created_at desc)"
    )

    op.execute(
        f"""
        create table if not exists {s}.transfer_request_items (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            request_id uuid not null references {s}.transfer_requests(id),
            line_no integer,
            product_id uuid not null references {s}.products(id),
            sku_id uuid references {s}.product_skus(id),
            requested_quantity numeric(14, 4) not null,
            fulfilled_quantity numeric(14, 4) not null default 0,
            notes text,
            custom_fields_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            deleted_at timestamptz,
            constraint transfer_request_items_requested_qty_chk check (requested_quantity > 0),
            constraint transfer_request_items_fulfilled_qty_chk check (fulfilled_quantity >= 0)
        )
        """
    )
    op.execute(
        f"create index if not exists transfer_request_items_request_idx "
        f"on {s}.transfer_request_items (request_id)"
    )

    op.execute(
        f"""
        create table if not exists {s}.stock_transfers (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            transfer_no varchar(64) not null,
            transfer_request_id uuid references {s}.transfer_requests(id),
            from_facility varchar(100) not null,
            from_facility_id uuid references {s}.facilities(id),
            to_facility varchar(100) not null,
            to_facility_id uuid references {s}.facilities(id),
            employee_id uuid references {s}.employees(id),
            title varchar(200),
            transfer_date date,
            shipped_at timestamptz,
            received_at timestamptz,
            carrier varchar(100),
            tracking_no varchar(100),
            status varchar(30) not null default 'draft',
            outbound_posted_at timestamptz,
            inbound_posted_at timestamptz,
            remarks text,
            custom_fields_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            deleted_at timestamptz,
            constraint stock_transfers_transfer_no_uk unique (tenant_id, transfer_no),
            constraint stock_transfers_distinct_facilities_chk check (from_facility <> to_facility)
        )
        """
    )
    op.execute(
        f"create index if not exists stock_transfers_tenant_status_idx "
        f"on {s}.stock_transfers (tenant_id, status, created_at desc)"
    )
    op.execute(
        f"create index if not exists stock_transfers_request_idx "
        f"on {s}.stock_transfers (transfer_request_id)"
    )

    op.execute(
        f"""
        create table if not exists {s}.stock_transfer_items (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            transfer_id uuid not null references {s}.stock_transfers(id),
            line_no integer,
            product_id uuid not null references {s}.products(id),
            sku_id uuid references {s}.product_skus(id),
            lot_id varchar(64) not null default '',
            transfer_request_item_id uuid references {s}.transfer_request_items(id),
            quantity numeric(14, 4) not null,
            received_quantity numeric(14, 4),
            unit_cost numeric(12, 2),
            notes text,
            custom_fields_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            deleted_at timestamptz,
            constraint stock_transfer_items_quantity_chk check (quantity > 0),
            constraint stock_transfer_items_received_qty_chk
                check (received_quantity is null or received_quantity >= 0)
        )
        """
    )
    op.execute(
        f"create index if not exists stock_transfer_items_transfer_idx "
        f"on {s}.stock_transfer_items (transfer_id)"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    for table in ("stock_transfer_items", "stock_transfers", "transfer_request_items", "transfer_requests"):
        op.execute(f"drop table if exists {s}.{table}")
