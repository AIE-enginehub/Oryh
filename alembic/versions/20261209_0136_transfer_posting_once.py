"""A stock transfer line moves stock once at each end

Revision ID: 20261209_0136
Revises: 20261209_0135
Create Date: 2026-12-09 18:00:00

Review docs/project-review-2026-12-09.md, finding 1. Two concurrent postings
of one transfer both read "not yet posted" and both moved the stock. The
endpoints now lock the transfer row; this index is the ledger's own last
defence, as `inventory_item_details_source_effect_uq` is for shipments. The
direction (the sign of the movement) is part of the key so a reversed
outbound — one row back into the same source position — fits beside it
(finding 3, revision 20261209_0137).

The index cannot be built over rows that already break it. Those are real
double postings whose correction is a business decision (a counter-entry the
data owner approves), so the migration refuses and names them rather than
deleting anything.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261209_0136"
down_revision = "20261209_0135"
branch_labels = None
depends_on = None


def upgrade() -> None:
    s = '"' + settings.database_schema.replace('"', '""') + '"'
    op.execute("set local row_security = off")
    op.execute(f"""
        do $guard$
        declare
            found integer;
        begin
            select count(*) into found from (
                select 1 from {s}.inventory_item_details
                where entity_type = 'stock_transfer_item'
                group by tenant_id, entity_id, inventory_item_id, (quantity_on_hand_diff > 0)
                having count(*) > 1
            ) dup;
            if found > 0 then
                raise exception '% stock transfer line(s) were posted more than once at one position in one direction', found
                    using hint = 'Review them with the data owner and record counter-entries; this migration deletes nothing.';
            end if;
        end
        $guard$
    """)
    op.execute(
        f"create unique index inventory_item_details_transfer_effect_uq "
        f"on {s}.inventory_item_details (tenant_id, entity_id, inventory_item_id, (quantity_on_hand_diff > 0)) "
        f"where entity_type = 'stock_transfer_item'"
    )


def downgrade() -> None:
    s = '"' + settings.database_schema.replace('"', '""') + '"'
    op.execute(f"drop index if exists {s}.inventory_item_details_transfer_effect_uq")
