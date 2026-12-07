"""Multi-source customer identities, evidenced revocable links, and order linkage

Revision ID: 20261203_0126
Revises: 20261203_0125
Create Date: 2026-12-01 15:30:00

Preserves independent source member identities (CRM, Weimob, Bojun, etc.) in
`customer_identities`, stores evidenced and revocable cross-source links in
`customer_identity_links`, and adds `sales_orders.customer_identity_id` so
orders retain their original source member identity independently of merges.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261203_0126"
down_revision = "20261203_0125"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    op.execute(
        f"""
        create table if not exists {s}.customer_identities (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            source varchar(50) not null,
            external_id varchar(128) not null,
            identity_kind varchar(50),
            customer_id uuid references {s}.customers(id),
            display_name varchar(200),
            phone varchar(50),
            union_id varchar(128),
            card_no varchar(64),
            registered_at timestamptz,
            status varchar(20) not null default 'active',
            metadata_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            constraint customer_identities_source_ext_uk unique (tenant_id, source, external_id),
            constraint customer_identities_status_chk check (status in ('active', 'archived'))
        )
        """
    )
    op.execute(f"create index if not exists customer_identities_tenant_phone_idx on {s}.customer_identities (tenant_id, phone)")
    op.execute(f"create index if not exists customer_identities_tenant_union_idx on {s}.customer_identities (tenant_id, union_id)")
    op.execute(f"create index if not exists customer_identities_tenant_card_idx on {s}.customer_identities (tenant_id, card_no)")
    op.execute(f"create index if not exists customer_identities_customer_idx on {s}.customer_identities (customer_id)")

    op.execute(
        f"""
        create table if not exists {s}.customer_identity_links (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            left_identity_id uuid not null references {s}.customer_identities(id),
            right_identity_id uuid not null references {s}.customer_identities(id),
            link_type varchar(50) not null default 'same_person',
            status varchar(20) not null default 'active',
            evidence_type varchar(50) not null,
            confidence numeric(4, 3),
            evidence_jsonb jsonb not null default '{{}}'::jsonb,
            effective_from timestamptz,
            effective_to timestamptz,
            asserted_by varchar(100),
            revoked_at timestamptz,
            revoked_by varchar(100),
            revoke_reason text,
            metadata_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            constraint customer_identity_links_status_chk check (status in ('active', 'expired', 'revoked')),
            constraint customer_identity_links_distinct_chk check (left_identity_id <> right_identity_id),
            constraint customer_identity_links_confidence_chk
                check (confidence is null or (confidence >= 0 and confidence <= 1)),
            constraint customer_identity_links_period_chk
                check (effective_to is null or effective_from is null or effective_to >= effective_from),
            constraint customer_identity_links_revoked_chk
                check (status <> 'revoked' or (revoked_at is not null and revoke_reason is not null))
        )
        """
    )
    op.execute(
        f"create unique index if not exists customer_identity_links_active_pair_uk "
        f"on {s}.customer_identity_links (tenant_id, left_identity_id, right_identity_id, link_type) "
        f"where status = 'active'"
    )

    op.execute(
        f"alter table {s}.sales_orders add column if not exists customer_identity_id uuid "
        f"references {s}.customer_identities(id)"
    )
    op.execute(
        f"create index if not exists sales_orders_customer_identity_idx "
        f"on {s}.sales_orders (customer_identity_id)"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"drop index if exists {s}.sales_orders_customer_identity_idx")
    op.execute(f"alter table {s}.sales_orders drop column if exists customer_identity_id")
    op.execute(f"drop table if exists {s}.customer_identity_links")
    op.execute(f"drop table if exists {s}.customer_identities")
