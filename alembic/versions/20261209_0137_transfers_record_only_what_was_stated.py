"""Stock transfers record only what was stated

Revision ID: 20261209_0137
Revises: 20261209_0136
Create Date: 2026-12-09 20:00:00

Review docs/project-review-2026-12-09.md, findings 3 and 4.

- `stock_transfers.outbound_reversed_at`: goods that left the source and
  never arrived come back by a reversing posting, stamped here. A transfer
  may be reversed only after its outbound posting and before any inbound
  posting; the CHECK holds that order.
- `transfer_request_items.fulfilled_quantity` is dropped. It was a counter
  the server bumped when a transfer was created (before anything moved),
  never reduced, and open to lost updates. What a request has had sent and
  received is now derived from posted transfer lines on every read.

The counter is not evidence except where a client stated a figure at
creation, which shows as a value different from the sum of the linked
transfer lines the server would have added. Those rows block the upgrade,
named by count; the migration deletes nothing it cannot recompute.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261209_0137"
down_revision = "20261209_0136"
branch_labels = None
depends_on = None


def _schema() -> str:
    return '"' + settings.database_schema.replace('"', '""') + '"'


def upgrade() -> None:
    s = _schema()
    op.execute(f"alter table {s}.stock_transfers add column outbound_reversed_at timestamp with time zone")
    op.execute(
        f"alter table {s}.stock_transfers add constraint stock_transfers_reversal_chk check ("
        "(outbound_reversed_at is null) or "
        "((outbound_posted_at is not null) and (inbound_posted_at is null)))"
    )

    op.execute("set local row_security = off")
    op.execute(f"""
        do $guard$
        declare
            found integer;
        begin
            select count(*) into found
            from {s}.transfer_request_items ri
            left join (
                select tenant_id, transfer_request_item_id, sum(quantity) as total
                from {s}.stock_transfer_items
                where transfer_request_item_id is not null
                group by tenant_id, transfer_request_item_id
            ) lines on lines.transfer_request_item_id = ri.id and lines.tenant_id = ri.tenant_id
            where ri.fulfilled_quantity <> coalesce(lines.total, 0);
            if found > 0 then
                raise exception '% transfer request line(s) carry a fulfilled_quantity no transfer line accounts for', found
                    using hint = 'A client stated these figures. Record the transfers they stand for, or preserve them with the data owner, before upgrading; this migration deletes nothing it cannot recompute.';
            end if;
        end
        $guard$
    """)
    op.execute(f"alter table {s}.transfer_request_items drop column fulfilled_quantity")


def downgrade() -> None:
    s = _schema()
    op.execute(
        f"alter table {s}.transfer_request_items add column fulfilled_quantity numeric(14, 4) not null default 0"
    )
    op.execute(
        f"alter table {s}.transfer_request_items add constraint transfer_request_items_fulfilled_qty_chk "
        "check (fulfilled_quantity >= 0)"
    )
    # the counter as the old code kept it: every linked line, posted or not
    op.execute(f"""
        update {s}.transfer_request_items ri
        set fulfilled_quantity = sub.total
        from (
            select transfer_request_item_id, sum(quantity) as total
            from {s}.stock_transfer_items
            where transfer_request_item_id is not null
            group by transfer_request_item_id
        ) sub
        where sub.transfer_request_item_id = ri.id
    """)
    op.execute(f"alter table {s}.stock_transfers drop constraint if exists stock_transfers_reversal_chk")
    op.execute(f"alter table {s}.stock_transfers drop column if exists outbound_reversed_at")
