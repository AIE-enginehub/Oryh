"""Retail catalog, store groups, color images, effective-dated prices, and target periods

Revision ID: 20261203_0127
Revises: 20261203_0126
Create Date: 2026-12-01 16:18:00

Extends master data and targets for apparel retail:
- `products`: adds `brand`, `series`, `season` + `product_classifications` for multi-axis classification.
- `stores`: adds `territory_id`, `channel_group`, `store_tier` + `store_group_members`.
- `product_images`: adds `sku_id` and `color_code` with per-product, per-color, and per-SKU primary indexes.
- `product_prices`: adds half-open `[effective_from, effective_to)` price periods.
- `budget_lines`: adds `store_id`, `sales_channel_id`, and optional `period_start`/`period_end`.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261203_0127"
down_revision = "20261203_0126"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'

    # 1. Products: brand, series, season + multi-axis classifications
    op.execute(f"alter table {s}.products add column if not exists brand varchar(100)")
    op.execute(f"alter table {s}.products add column if not exists series varchar(100)")
    op.execute(f"alter table {s}.products add column if not exists season varchar(50)")
    op.execute(f"create index if not exists products_brand_idx on {s}.products (brand)")
    op.execute(f"create index if not exists products_series_idx on {s}.products (series)")
    op.execute(f"create index if not exists products_season_idx on {s}.products (season)")

    op.execute(
        f"""
        create table if not exists {s}.product_classifications (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            product_id uuid not null references {s}.products(id),
            axis varchar(50) not null,
            value varchar(100) not null,
            category_id uuid references {s}.product_categories(id),
            metadata_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            constraint product_classifications_product_axis_val_uk
                unique (tenant_id, product_id, axis, value)
        )
        """
    )
    op.execute(
        f"create index if not exists product_classifications_tenant_axis_val_idx "
        f"on {s}.product_classifications (tenant_id, axis, value)"
    )

    # 2. Product images: color_code & sku_id
    op.execute(f"alter table {s}.product_images add column if not exists sku_id uuid references {s}.product_skus(id)")
    op.execute(f"alter table {s}.product_images add column if not exists color_code varchar(64)")
    op.execute(f"drop index if exists {s}.product_images_primary_uq")
    op.execute(
        f"create unique index if not exists product_images_primary_uq "
        f"on {s}.product_images (tenant_id, product_id) "
        f"where is_primary and color_code is null and sku_id is null"
    )
    op.execute(
        f"create unique index if not exists product_images_color_primary_uq "
        f"on {s}.product_images (tenant_id, product_id, color_code) "
        f"where is_primary and color_code is not null and sku_id is null"
    )
    op.execute(
        f"create unique index if not exists product_images_sku_primary_uq "
        f"on {s}.product_images (tenant_id, sku_id) "
        f"where is_primary and sku_id is not null"
    )

    # 3. Product prices: effective_from / effective_to
    op.execute(f"alter table {s}.product_prices add column if not exists effective_from date")
    op.execute(f"alter table {s}.product_prices add column if not exists effective_to date")
    op.execute(f"alter table {s}.product_prices drop constraint if exists product_prices_period_chk")
    op.execute(
        f"alter table {s}.product_prices add constraint product_prices_period_chk "
        f"check (effective_to is null or effective_from is null or effective_to >= effective_from)"
    )
    op.execute(f"drop index if exists {s}.product_prices_active_product_uq")
    op.execute(f"drop index if exists {s}.product_prices_active_sku_uq")
    op.execute(
        f"create unique index if not exists product_prices_active_product_uq "
        f"on {s}.product_prices (tenant_id, product_id, price_type, currency) "
        f"where status = 'active' and effective_to is null and sku_id is null"
    )
    op.execute(
        f"create unique index if not exists product_prices_active_sku_uq "
        f"on {s}.product_prices (tenant_id, sku_id, price_type, currency) "
        f"where status = 'active' and effective_to is null and sku_id is not null"
    )

    # 4. Stores: territory_id, channel_group, store_tier + store_group_members
    op.execute(f"alter table {s}.stores add column if not exists territory_id uuid references {s}.territories(id)")
    op.execute(f"alter table {s}.stores add column if not exists channel_group varchar(100)")
    op.execute(f"alter table {s}.stores add column if not exists store_tier varchar(50)")
    op.execute(
        f"""
        create table if not exists {s}.store_group_members (
            id uuid primary key,
            tenant_id uuid not null references {s}.tenants(id),
            store_id uuid not null references {s}.stores(id),
            group_axis varchar(50) not null default 'channel_group',
            group_name varchar(100) not null,
            metadata_jsonb jsonb not null default '{{}}'::jsonb,
            created_at timestamptz not null default now(),
            updated_at timestamptz not null default now(),
            constraint store_group_members_store_axis_name_uk
                unique (tenant_id, store_id, group_axis, group_name)
        )
        """
    )
    op.execute(
        f"create index if not exists store_group_members_tenant_axis_name_idx "
        f"on {s}.store_group_members (tenant_id, group_axis, group_name)"
    )

    # 5. Budget lines: store_id, sales_channel_id, period_start, period_end
    op.execute(f"alter table {s}.budget_lines add column if not exists store_id uuid references {s}.stores(id)")
    op.execute(f"alter table {s}.budget_lines add column if not exists sales_channel_id uuid references {s}.sales_channels(id)")
    op.execute(f"alter table {s}.budget_lines add column if not exists period_start date")
    op.execute(f"alter table {s}.budget_lines add column if not exists period_end date")
    op.execute(f"alter table {s}.budget_lines drop constraint if exists budget_lines_dimension_chk")
    op.execute(
        f"alter table {s}.budget_lines add constraint budget_lines_dimension_chk check ("
        f"((parent_line_id is null) and (employee_id is null) and (territory_id is null) "
        f"and (customer_id is null) and (product_category_id is null) and (store_id is null) and (sales_channel_id is null)) "
        f"or ((parent_line_id is not null) and ("
        f"(case when employee_id is null then 0 else 1 end) "
        f"+ (case when territory_id is null then 0 else 1 end) "
        f"+ (case when customer_id is null then 0 else 1 end) "
        f"+ (case when product_category_id is null then 0 else 1 end) "
        f"+ (case when store_id is null then 0 else 1 end) "
        f"+ (case when sales_channel_id is null then 0 else 1 end) = 1)))"
    )
    op.execute(f"alter table {s}.budget_lines drop constraint if exists budget_lines_period_chk")
    op.execute(
        f"alter table {s}.budget_lines add constraint budget_lines_period_chk "
        f"check (period_end is null or period_start is null or period_end >= period_start)"
    )
    op.execute(f"drop index if exists {s}.budget_lines_sub_target_uk")
    op.execute(
        f"create unique index if not exists budget_lines_sub_target_uk "
        f"on {s}.budget_lines (tenant_id, parent_line_id, "
        f"coalesce(employee_id, territory_id, customer_id, product_category_id, store_id, sales_channel_id), "
        f"coalesce(period_start, date '0001-01-01')) "
        f"where status = 'active' and parent_line_id is not null"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"drop table if exists {s}.store_group_members")
    op.execute(f"drop table if exists {s}.product_classifications")
    for table, col in (
        ("budget_lines", "period_end"),
        ("budget_lines", "period_start"),
        ("budget_lines", "sales_channel_id"),
        ("budget_lines", "store_id"),
        ("stores", "store_tier"),
        ("stores", "channel_group"),
        ("stores", "territory_id"),
        ("product_prices", "effective_to"),
        ("product_prices", "effective_from"),
        ("product_images", "color_code"),
        ("product_images", "sku_id"),
        ("products", "season"),
        ("products", "series"),
        ("products", "brand"),
    ):
        op.execute(f"alter table {s}.{table} drop column if exists {col}")
