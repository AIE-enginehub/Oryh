"""Cross-currency settlement: the amount settled on the target and the rate

Revision ID: 20261129_0119
Revises: 20261127_0118
Create Date: 2026-11-29 20:00:00

Plan docs/plans/foreign-currency-2026-11-27.md, phase 3. A payment in one
currency may settle an invoice or expense claim in another when the writer
states the rate: `amount_applied` stays in the payment's currency,
`target_amount` is what it settles on the document, in the document's, and
`exchange_rate` is one unit of the payment's currency in the document's.
Null on both when the currencies agree, as every row before this one.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261129_0119"
down_revision = "20261127_0118"
branch_labels = None
depends_on = None


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"alter table {s}.payment_applications add column if not exists target_amount numeric(12, 2)")
    op.execute(f"alter table {s}.payment_applications add column if not exists exchange_rate numeric(18, 8)")
    op.execute(
        f"alter table {s}.payment_applications add column if not exists exchange_rate_id uuid "
        f"references {s}.exchange_rates(id)"
    )
    op.execute(
        f"create index if not exists payment_applications_exchange_rate_id_idx "
        f"on {s}.payment_applications (exchange_rate_id)"
    )
    op.execute(f"alter table {s}.payment_applications drop constraint if exists payment_applications_conversion_chk")
    op.execute(
        f"alter table {s}.payment_applications add constraint payment_applications_conversion_chk check ("
        f"((target_amount IS NULL) AND (exchange_rate IS NULL) AND (exchange_rate_id IS NULL)) "
        f"OR ((target_amount IS NOT NULL) AND (exchange_rate > 0) "
        f"AND (((target_amount > 0) AND (amount_applied > 0)) OR ((target_amount < 0) AND (amount_applied < 0)))))"
    )


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(f"alter table {s}.payment_applications drop constraint if exists payment_applications_conversion_chk")
    op.execute(f"drop index if exists {s}.payment_applications_exchange_rate_id_idx")
    for column in ("exchange_rate_id", "exchange_rate", "target_amount"):
        op.execute(f"alter table {s}.payment_applications drop column if exists {column}")
