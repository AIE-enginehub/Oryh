"""Retire the duplicate inventory balance surface, never its unreviewed evidence.

No historical snapshots become movements. See
docs/development/retire-inventory-snapshots.md before upgrading a populated DB.
"""

from alembic import op
from alembic.script import ScriptDirectory

from app.core.config import settings

revision = "20261209_0135"
down_revision = "20261208_0134"
branch_labels = None
depends_on = None


def _schema():
    return '"' + settings.database_schema.replace('"', '""') + '"'


def upgrade() -> None:
    table = f"{_schema()}.inventory_snapshots"
    # Block concurrent inserts between the global emptiness check and DROP.
    # A role subject to RLS must error, never mistake hidden rows for none.
    op.execute(f"lock table {table} in access exclusive mode")
    op.execute("set local row_security = off")
    op.execute(f"""
        do $guard$
        begin
            -- The check must see commits made while waiting for the lock,
            -- not a repeatable-read snapshot taken earlier in the migration.
            if current_setting('transaction_isolation') not in ('read committed', 'read uncommitted') then
                raise exception 'inventory snapshot retirement requires a read committed transaction';
            end if;
            if exists (select 1 from {table}) then
                raise exception 'inventory_snapshots still contains evidence; retirement refused'
                    using hint = 'Review and preserve all source evidence before emptying the table. No snapshots are posted as movements.';
            end if;
        end
        $guard$
    """)
    op.execute(f"drop table {table}")


def downgrade() -> None:
    # An empty-only drop is reversible. Recreate the frozen table and its
    # final (source-aware) indexes and RLS policy, not an ORM approximation.
    s = _schema()
    versions = ScriptDirectory.from_config(op.get_context().config)
    versions.get_revision("20261203_0125").module.upgrade()
    for level, predicate in (("product", "is null"), ("sku", "is not null")):
        index = f"inventory_snapshots_{level}_uk"
        op.execute(f"drop index {s}.{index}")
        op.execute(f"create unique index {index} on {s}.inventory_snapshots "
                   f"(tenant_id, snapshot_type, snapshot_date, facility, lot_id, coalesce(source, ''), {level}_id) "
                   f"where sku_id {predicate}")
    versions.get_revision("20261203_0130").module._isolate(s, "inventory_snapshots")
