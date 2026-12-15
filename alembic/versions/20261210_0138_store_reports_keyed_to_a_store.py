"""Store daily reports are keyed to a store

Revision ID: 20261210_0138
Revises: 20261209_0137
Create Date: 2026-12-10 10:00:00

Review docs/project-review-2026-12-09.md, finding 7.

A report identified only by `store_name_snapshot` was never matched when the
same day was posted again, and both unique indexes skipped `store_id IS NULL`,
so one store and day could hold any number of "latest" reports and the
summary counted each. Every report now names a store by id.

Existing name-only reports are mapped to a store only where the mapping is
not a guess: the trimmed snapshot equals the name or the code of exactly one
store in the tenant, no report for that store and day already exists, and no
other name-only report maps to the same store and day. A mapped row keeps
its snapshot and gains `metadata_jsonb.store_id_mapped_by` naming this
revision. Any other name-only report blocks the upgrade, named by count;
the migration deletes nothing.

Preflight (rows that block the upgrade):

    select r.id, r.tenant_id, r.store_name_snapshot, r.business_date
    from store_daily_reports r
    where r.store_id is null;

Create the missing store (or correct its name or code), or set `store_id`
on the report by hand, then upgrade.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261210_0138"
down_revision = "20261209_0137"
branch_labels = None
depends_on = None


def _schema() -> str:
    return '"' + settings.database_schema.replace('"', '""') + '"'


def upgrade() -> None:
    s = _schema()
    op.execute("set local row_security = off")
    op.execute(f"""
        do $guard$
        declare
            unmatched integer;
            ambiguous integer;
            colliding integer;
        begin
            create temporary table store_report_name_map on commit drop as
            select r.id as report_id,
                   r.tenant_id,
                   r.business_date,
                   (select array_agg(st.id order by st.id)
                    from {s}.stores st
                    where st.tenant_id = r.tenant_id
                      and (st.name = btrim(r.store_name_snapshot)
                           or st.store_code = btrim(r.store_name_snapshot))) as candidates
            from {s}.store_daily_reports r
            where r.store_id is null;

            select count(*) into unmatched from store_report_name_map where candidates is null;
            select count(*) into ambiguous from store_report_name_map where cardinality(candidates) > 1;
            select count(*) into colliding
            from store_report_name_map m
            where cardinality(m.candidates) = 1
              and (exists (
                       select 1 from {s}.store_daily_reports r
                       where r.tenant_id = m.tenant_id
                         and r.store_id = m.candidates[1]
                         and r.business_date = m.business_date)
                   or exists (
                       select 1 from store_report_name_map o
                       where o.report_id <> m.report_id
                         and o.tenant_id = m.tenant_id
                         and o.business_date = m.business_date
                         and cardinality(o.candidates) = 1
                         and o.candidates[1] = m.candidates[1]));

            if unmatched + ambiguous + colliding > 0 then
                raise exception '% store report(s) name no store, % name more than one, % would duplicate a report for the same store and day', unmatched, ambiguous, colliding
                    using hint = 'Create the store or set store_id on each report by hand (see this migration''s preflight query); this migration deletes nothing and does not choose between reports.';
            end if;

            update {s}.store_daily_reports r
            set store_id = m.candidates[1],
                metadata_jsonb = coalesce(r.metadata_jsonb, '{{}}'::jsonb)
                    || jsonb_build_object('store_id_mapped_by', '20261210_0138')
            from store_report_name_map m
            where r.id = m.report_id;
        end
        $guard$
    """)
    op.execute(f"alter table {s}.store_daily_reports alter column store_id set not null")
    op.execute(
        f"alter table {s}.store_daily_reports drop constraint if exists store_daily_reports_store_or_snapshot_chk"
    )
    op.execute(f"drop index if exists {s}.store_daily_reports_latest_store_date_uk")
    op.execute(f"drop index if exists {s}.store_daily_reports_store_date_rev_uk")
    op.execute(
        f"create unique index store_daily_reports_latest_store_date_uk "
        f"on {s}.store_daily_reports (tenant_id, store_id, business_date) where is_latest"
    )
    op.execute(
        f"create unique index store_daily_reports_store_date_rev_uk "
        f"on {s}.store_daily_reports (tenant_id, store_id, business_date, revision_no)"
    )


def downgrade() -> None:
    s = _schema()
    op.execute(f"drop index if exists {s}.store_daily_reports_store_date_rev_uk")
    op.execute(f"drop index if exists {s}.store_daily_reports_latest_store_date_uk")
    op.execute(
        f"create unique index store_daily_reports_latest_store_date_uk "
        f"on {s}.store_daily_reports (tenant_id, store_id, business_date) "
        f"where is_latest and store_id is not null"
    )
    op.execute(
        f"create unique index store_daily_reports_store_date_rev_uk "
        f"on {s}.store_daily_reports (tenant_id, store_id, business_date, revision_no) "
        f"where store_id is not null"
    )
    op.execute(
        f"alter table {s}.store_daily_reports add constraint store_daily_reports_store_or_snapshot_chk "
        "check (store_id is not null or store_name_snapshot is not null)"
    )
    op.execute(f"alter table {s}.store_daily_reports alter column store_id drop not null")
