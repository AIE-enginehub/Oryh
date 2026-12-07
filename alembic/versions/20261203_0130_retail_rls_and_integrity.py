"""Enable RLS on retail tables and tighten retail fact integrity constraints

Revision ID: 20261203_0130
Revises: 20261203_0129
Create Date: 2026-12-03 15:30:00

Closes concrete database integrity findings from the 2026-12-03 schema audit:
1. Enable RLS + standard `tenant_isolation` policy on all 11 retail tables.
2. Add same-tenant composite foreign keys on key retail parent-child pairs.
3. Include `coalesce(source, '')` in `inventory_snapshots` unique indexes so
   multi-source observations on the same date/facility/product do not collide.
4. Enforce undirected active uniqueness (`LEAST`/`GREATEST`) on
   `customer_identity_links` to prevent duplicate A->B / B->A active edges.
5. Widen `external_product_maps.quantity` to `numeric(14, 4)` for weighing units.
6. Allow nullable `store_id` (with `store_name_snapshot`) and lightweight
   revisions (`revision_no`, `is_latest`, `source_ref`) on `store_daily_reports`.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261203_0130"
down_revision = "20261203_0129"
branch_labels = None
depends_on = None

TENANT_MATCH = "tenant_id::text = current_setting('app.tenant_id', true)"
PLATFORM_ON = "current_setting('app.is_platform_admin', true) = 'on'"

RETAIL_TABLES = (
    "customer_identities",
    "customer_identity_links",
    "inventory_snapshots",
    "product_classifications",
    "sales_order_item_attributions",
    "stock_transfers",
    "stock_transfer_items",
    "store_daily_reports",
    "store_group_members",
    "transfer_requests",
    "transfer_request_items",
)


def _isolate(s: str, table: str) -> None:
    op.execute(f"alter table {s}.{table} enable row level security")
    op.execute(f"drop policy if exists tenant_isolation on {s}.{table}")
    op.execute(
        f"""
        create policy tenant_isolation on {s}.{table}
          using ({TENANT_MATCH} or {PLATFORM_ON})
          with check ({TENANT_MATCH})
        """
    )


def _add_constraint_if_missing(s: str, table: str, name: str, clause: str) -> None:
    op.execute(
        f"""
        do $$
        begin
            alter table {s}.{table} add constraint {name} {clause};
        exception when duplicate_object then null;
        end $$;
        """
    )


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    # 1. Enable RLS + tenant_isolation policy on all 11 retail tables
    for table in RETAIL_TABLES:
        _isolate(s, table)

    # 2. Same-tenant composite foreign keys on key retail parent-child pairs
    for parent in (
        "transfer_requests",
        "stock_transfers",
        "customer_identities",
        "sales_order_items",
    ):
        _add_constraint_if_missing(s, parent, f"{parent}_tenant_id_id_uk", "unique (tenant_id, id)")

    _add_constraint_if_missing(
        s,
        "transfer_request_items",
        "transfer_request_items_same_tenant_fk",
        f"foreign key (tenant_id, request_id) references {s}.transfer_requests (tenant_id, id)",
    )
    _add_constraint_if_missing(
        s,
        "stock_transfer_items",
        "stock_transfer_items_same_tenant_fk",
        f"foreign key (tenant_id, transfer_id) references {s}.stock_transfers (tenant_id, id)",
    )
    _add_constraint_if_missing(
        s,
        "customer_identity_links",
        "customer_identity_links_left_same_tenant_fk",
        f"foreign key (tenant_id, left_identity_id) references {s}.customer_identities (tenant_id, id)",
    )
    _add_constraint_if_missing(
        s,
        "customer_identity_links",
        "customer_identity_links_right_same_tenant_fk",
        f"foreign key (tenant_id, right_identity_id) references {s}.customer_identities (tenant_id, id)",
    )
    _add_constraint_if_missing(
        s,
        "sales_order_item_attributions",
        "sales_order_item_attributions_same_tenant_fk",
        f"foreign key (tenant_id, order_item_id) references {s}.sales_order_items (tenant_id, id)",
    )

    # 3. Include source in inventory_snapshots unique indexes
    op.execute(f"drop index if exists {s}.inventory_snapshots_product_uk")
    op.execute(f"drop index if exists {s}.inventory_snapshots_sku_uk")
    op.execute(
        f"create unique index if not exists inventory_snapshots_product_uk "
        f"on {s}.inventory_snapshots "
        f"(tenant_id, snapshot_type, snapshot_date, facility, lot_id, coalesce(source, ''), product_id) "
        f"where sku_id is null"
    )
    op.execute(
        f"create unique index if not exists inventory_snapshots_sku_uk "
        f"on {s}.inventory_snapshots "
        f"(tenant_id, snapshot_type, snapshot_date, facility, lot_id, coalesce(source, ''), sku_id) "
        f"where sku_id is not null"
    )

    # 4. Undirected active uniqueness on customer_identity_links
    op.execute(f"drop index if exists {s}.customer_identity_links_active_pair_uk")
    op.execute(
        f"create unique index if not exists customer_identity_links_active_pair_uk "
        f"on {s}.customer_identity_links "
        f"(tenant_id, least(left_identity_id::text, right_identity_id::text), "
        f"greatest(left_identity_id::text, right_identity_id::text), link_type) "
        f"where status = 'active'"
    )

    # 5. Widen external_product_maps.quantity to numeric(14, 4)
    op.execute(
        f"alter table {s}.external_product_maps alter column quantity type numeric(14, 4)"
    )

    # 6. Store daily reports: nullable store_id + lightweight revision tracking
    op.execute(f"alter table {s}.store_daily_reports alter column store_id drop not null")
    op.execute(
        f"alter table {s}.store_daily_reports "
        f"add column if not exists store_name_snapshot varchar(200), "
        f"add column if not exists revision_no integer not null default 1, "
        f"add column if not exists is_latest boolean not null default true, "
        f"add column if not exists source_ref varchar(200)"
    )
    op.execute(
        f"alter table {s}.store_daily_reports "
        f"drop constraint if exists store_daily_reports_store_date_uk"
    )
    _add_constraint_if_missing(
        s,
        "store_daily_reports",
        "store_daily_reports_revision_no_chk",
        "check (revision_no >= 1)",
    )
    _add_constraint_if_missing(
        s,
        "store_daily_reports",
        "store_daily_reports_store_or_snapshot_chk",
        "check (store_id is not null or store_name_snapshot is not null)",
    )
    op.execute(
        f"create unique index if not exists store_daily_reports_latest_store_date_uk "
        f"on {s}.store_daily_reports (tenant_id, store_id, business_date) "
        f"where is_latest and store_id is not null"
    )
    op.execute(
        f"create unique index if not exists store_daily_reports_store_date_rev_uk "
        f"on {s}.store_daily_reports (tenant_id, store_id, business_date, revision_no) "
        f"where store_id is not null"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    op.execute(f"drop index if exists {s}.store_daily_reports_store_date_rev_uk")
    op.execute(f"drop index if exists {s}.store_daily_reports_latest_store_date_uk")
    op.execute(f"alter table {s}.store_daily_reports drop constraint if exists store_daily_reports_store_or_snapshot_chk")
    op.execute(f"alter table {s}.store_daily_reports drop constraint if exists store_daily_reports_revision_no_chk")
    op.execute(
        f"alter table {s}.store_daily_reports "
        f"drop column if exists source_ref, "
        f"drop column if exists is_latest, "
        f"drop column if exists revision_no, "
        f"drop column if exists store_name_snapshot"
    )
    op.execute(f"alter table {s}.external_product_maps alter column quantity type numeric(12, 2)")

    op.execute(f"drop index if exists {s}.customer_identity_links_active_pair_uk")
    op.execute(
        f"create unique index if not exists customer_identity_links_active_pair_uk "
        f"on {s}.customer_identity_links (tenant_id, left_identity_id, right_identity_id, link_type) "
        f"where status = 'active'"
    )

    op.execute(f"drop index if exists {s}.inventory_snapshots_product_uk")
    op.execute(f"drop index if exists {s}.inventory_snapshots_sku_uk")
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

    for table, fk in (
        ("sales_order_item_attributions", "sales_order_item_attributions_same_tenant_fk"),
        ("customer_identity_links", "customer_identity_links_right_same_tenant_fk"),
        ("customer_identity_links", "customer_identity_links_left_same_tenant_fk"),
        ("stock_transfer_items", "stock_transfer_items_same_tenant_fk"),
        ("transfer_request_items", "transfer_request_items_same_tenant_fk"),
    ):
        op.execute(f"alter table {s}.{table} drop constraint if exists {fk}")

    for parent in (
        "transfer_requests",
        "stock_transfers",
        "customer_identities",
        "sales_order_items",
    ):
        op.execute(f"alter table {s}.{parent} drop constraint if exists {parent}_tenant_id_id_uk")

    for table in RETAIL_TABLES:
        op.execute(f"drop policy if exists tenant_isolation on {s}.{table}")
        op.execute(f"alter table {s}.{table} disable row level security")
