# Retiring inventory snapshots

Book stock comes from inventory movements, including a position's opening
movement. Never use successive ERP balance reports to manufacture daily
receipts, issues or adjustments. A counted quantity, a source system's
reported balance and a book quantity are different assertions.

## Before upgrading an existing database

Select one authorized database. Run the following read-only preflight as
its migration owner, substituting the configured schema for `oryh`. Run
it again with writers quiesced before the cutover. A missing table is
not an empty table: check the target schema and Alembic revision first.

```sql
BEGIN READ ONLY;
SET LOCAL row_security = off;
SELECT to_regclass('oryh.inventory_snapshots') AS legacy_table;
-- Only if the table exists:
SELECT tenant_id, source, observation_status, count(*) AS rows,
       min(snapshot_date) AS first_day, max(snapshot_date) AS last_day,
       count(*) FILTER (WHERE remarks IS NOT NULL OR metadata_jsonb <> '{}') AS annotated
FROM oryh.inventory_snapshots
GROUP BY tenant_id, source, observation_status
ORDER BY tenant_id, source, observation_status;
ROLLBACK;
```

If nonempty, review each source with the data owner. Use the original
report, facility, product/SKU, lot, cutoff, count sheets, existing opening
movements and their references. A first date, a zero balance, a matching
quantity, or the word "observed" does **not** establish an opening or a
physical count. Retain an identified count or signed report as evidence
with its provenance. Only an explicitly confirmed missing opening belongs
in the ledger, once; it is not a side effect of this migration.

Before removing any rows, keep a restorable, access-controlled copy and
verify it against the source (row counts and contents), record the review
and obtain the data owner's disposition. Unclassified rows block retirement;
do not empty the table just to let a deployment proceed. Never put source
documents, customer data, or database credentials in Git.

The migration takes an exclusive lock, checks across tenants and refuses
to drop a nonempty table. It performs no data cleanup or movement posting.
When empty, it drops only the legacy table, without cascading to dependent
objects. Downgrade restores the prior empty schema, not archived evidence.
