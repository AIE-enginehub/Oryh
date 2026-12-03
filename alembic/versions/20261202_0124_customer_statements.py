"""Customer statements: what was stated to a customer, frozen, sent and answered

Revision ID: 20261202_0124
Revises: 20261130_0123
Create Date: 2026-12-02 09:00:00

Plan docs/plans/statements-and-aging-2026-11-30.md, phase 2. A statement is
generated from the book's dated facts for one customer, currency and period,
and frozen: its lines never change, and opening + charged - credited =
closing is a database fact. Its life is recorded steps — sent (how, by whom),
confirmed or disputed (in the customer's words), superseded by a new one —
never an edit of what was stated.
"""

from __future__ import annotations

from alembic import op

from app.core.config import settings

revision = "20261202_0124"
down_revision = "20261130_0123"
branch_labels = None
depends_on = None

TENANT_MATCH = "tenant_id::text = current_setting('app.tenant_id', true)"
PLATFORM_ON = "current_setting('app.is_platform_admin', true) = 'on'"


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


def upgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    s = f'"{schema}"'
    op.execute(
        f"""
        create table if not exists {s}.customer_statements (
          id uuid primary key,
          tenant_id uuid not null,
          statement_no varchar(64) not null,
          customer_id uuid not null references {s}.customers(id),
          currency varchar(3) not null,
          period_start date not null,
          period_end date not null,
          opening_balance numeric(14,2) not null,
          charged_total numeric(14,2) not null,
          credited_total numeric(14,2) not null,
          closing_balance numeric(14,2) not null,
          status varchar(20) not null default 'draft',
          generated_at timestamptz not null default now(),
          generated_by varchar(200),
          sent_at timestamptz,
          sent_by varchar(200),
          sent_via varchar(500),
          answered_at timestamptz,
          answered_by varchar(200),
          answer text,
          evidence_attachment_id uuid references {s}.attachments(id),
          supersedes_id uuid references {s}.customer_statements(id),
          created_at timestamptz not null default now(),
          updated_at timestamptz not null default now(),
          constraint customer_statements_statement_no_uk unique (tenant_id, statement_no),
          constraint customer_statements_status_chk
            check (status in ('confirmed', 'disputed', 'draft', 'sent', 'superseded')),
          constraint customer_statements_period_chk check (period_end >= period_start),
          constraint customer_statements_totals_chk check (charged_total >= 0 and credited_total >= 0),
          constraint customer_statements_balance_chk
            check (closing_balance = opening_balance + charged_total - credited_total),
          constraint customer_statements_sent_chk check (
            (sent_at is null and sent_by is null and sent_via is null)
            or (sent_at is not null and length(trim(sent_via)) > 0)),
          constraint customer_statements_answer_chk check (
            (answered_at is null and answered_by is null and answer is null)
            or (answered_at is not null and length(trim(answered_by)) > 0 and sent_at is not null))
        )
        """
    )
    for column in ("tenant_id", "customer_id", "supersedes_id"):
        op.execute(
            f"create index if not exists customer_statements_{column}_idx on {s}.customer_statements ({column})"
        )
    _isolate(s, "customer_statements")

    op.execute(
        f"""
        create table if not exists {s}.customer_statement_items (
          id uuid primary key,
          tenant_id uuid not null,
          statement_id uuid not null references {s}.customer_statements(id) on delete cascade,
          line_no integer not null,
          occurred_on date not null,
          entity_type varchar(30) not null,
          entity_id uuid not null,
          reference varchar(100),
          description text,
          due_date date,
          charge numeric(14,2) not null default 0,
          credit numeric(14,2) not null default 0,
          balance_after numeric(14,2) not null,
          created_at timestamptz not null default now(),
          constraint customer_statement_items_line_no_uk unique (statement_id, line_no),
          constraint customer_statement_items_entity_type_chk
            check (entity_type in ('invoice', 'invoice_offset', 'payment', 'payment_application')),
          constraint customer_statement_items_side_chk
            check ((charge > 0 and credit = 0) or (credit > 0 and charge = 0))
        )
        """
    )
    for column in ("tenant_id", "statement_id"):
        op.execute(
            f"create index if not exists customer_statement_items_{column}_idx "
            f"on {s}.customer_statement_items ({column})"
        )
    _isolate(s, "customer_statement_items")


def downgrade() -> None:
    schema = settings.database_schema.replace('"', '""')
    op.execute(f'drop table if exists "{schema}".customer_statement_items')
    op.execute(f'drop table if exists "{schema}".customer_statements')
