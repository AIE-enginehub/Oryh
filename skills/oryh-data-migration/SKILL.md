---
name: oryh-data-migration
description: Use when a company moves HISTORICAL data into oryh in bulk — historical quotations and sales orders from a retired system, a workbook with thousands of rows, documents that already ended. Master data first, dry run, chunked resumable imports, a report of rows whose customer or product is gone. Not for today's documents (submit skills).
required_capability: tenant.act_for_any_employee
---

# Oryh Data Migration

Historical documents are **facts that already happened**, and importing them
is a different job from filing today's work. They carry their own numbers,
they ended long ago in states nobody is going to walk them through, and they
belong to many salespeople — several of whom may have left. This skill exists
because the submit skills would do all three wrong.

The volume is the other reason. A migration is tens of thousands to hundreds
of thousands of documents; at that size a mistake found on row 200,000 must
not mean starting over, and one departed customer must not stop the run.

{{include:_common/answer-the-question.md}}

{{include:_common/confirm-before-you-write.md}}

{{include:_common/untrusted-content.md}}

{{include:_common/custom-object-is-never-silent.md}}

## Trigger Examples

- "Import the historical quotations from the old system"
- "Here are our 2021-2024 sales orders, about three hundred thousand rows"
- "Historical data migration — what goes first?"
- "Last time it stopped halfway; how do I resume?"
- "These are our 2021–2024 quotations, a few hundred thousand rows"

## Required Inputs

```yaml
oryh:
<!-- only: bundle -->
  api_base_url: "{{ORYH_API_BASE_URL}}"  # every API path below hangs off THIS — already complete
<!-- /only -->
  base_url: "{{ORYH_BASE_URL}}"          # the console address, for links a person opens
<!-- only: bundle -->
  credential_profile: "{{CREDENTIAL_PROFILE}}"     # needs tenant.act_for_any_employee
<!-- /only -->
```

Plus the workbook(s), on the person's machine — read them where they are.

## History Lands In The Shipped Collections, Never In Generic Objects

Historical customers are `/customers`, products `/products`, quotations
`/sales-quotations`, orders `/sales-orders` — the same collections today's
work uses, so a past quotation is one an agent can still read beside this
year's. A generic object named `customer`, `product`, `quote` or
`sales_order` is refused by the server (422 naming the real route); a
generic object named anything else for this data is worse, because it is
allowed. Generic objects are for what oryh has no shape for.

## The Order Is Not Optional

```text
1. customers            ← $oryh-master-data
2. products             ← $oryh-master-data
3. vendors              ← $oryh-master-data; only if importing purchase orders
4. employees            ← whoever owns HR data; every document names a salesperson
5. historical quotations ← POST /sales-quotations/bulk
6. historical orders     ← POST /sales-orders/bulk      (can link back by quote number)
7. historical purchase orders ← POST /purchase-orders/bulk (needs purchase_order.manage; vendor REQUIRED per row)
8. opening AR/AP balances     ← POST /invoices/bulk      (needs invoice.manage for each direction present)
9. historical receipts/payments ← POST /payments/bulk    (needs payment.record)
```

Documents reference master data **by the tenant's own codes**. Import them in
the wrong order and every single document fails the same way — unmatched
`customer_code`, unmatched `product_code` — which looks like a broken import
but is only a sequencing mistake. Say this out loud before starting: "customers
and products first, documents after — otherwise every document is skipped for an
unresolvable reference."

## Steps

1. **Survey before promising anything.** Open the workbook and report what
   you found: how many documents, which columns, what date range, how many
   distinct customers/products/salespeople. Numbers now prevent surprises at
   row 200,000.
2. **Map the columns and get agreement**, exactly as $oryh-master-data does —
   the same document-number, customer and amount ambiguities apply. Say which columns you are
   ignoring. A historical total that disagrees with the line sum is normal
   (that is what `total_amount` beside the lines is for); do not "fix" it.
3. **Check the master data is in place**: sample 20-30 codes from the
   workbook against `GET /customers?keyword=`/`GET /products?keyword=`. If the
   sample already misses codes, stop and do step 1-2 of the order above first
   — finding it now costs minutes, finding it after a full run costs a rerun.
4. **Dry run one chunk** (500 rows) with `dry_run: true`. Report the summary
   and every failing document by its number. This is the moment to decide the
   reference policy below.
5. **Import in chunks of 500**, in order, reporting cumulative progress.
<!-- only: bundle -->
   Prefer the bundled `scripts/import_documents.py` when you can run Python
   (in this skill's directory — the path is relative to it) —
   it chunks, keeps a running summary, and collects every problem document
   into one list instead of drowning the person in per-chunk output.
<!-- /only -->
<!-- only: mcp -->
   Send each chunk as one bulk call, keep row indexes global to the file,
   keep a running summary, and collect every problem document into one
   list instead of drowning the person in per-chunk output.
<!-- /only -->
   For retail sales and returns pass `store_id` (including archived stores),
   `order_kind`, and the recorded `customer_identity_id`. Import originals first;
   capture their IDs from the applied batch receipts for `original_order_id`
   or downstream channel links. Use the source document's own number as
   `order_no` or `payment_no`; separate receipts and refunds need distinct
   payment numbers. For a resumable insert-only migration send
   `on_existing: "skip"` to either bulk endpoint. A reused ID means the
   number exists, not that every source field matches. Compare returned
   payment direction, date, status, currency and amount to the source.
   The helper supports `--kind payments` and `--results-file receipts.jsonl`
   for local reconciliation. Use only applied receipts for links. Do not
   issue one lookup per document; fetch individual detail only for exceptions
   or a spot-check. Importing a payment does not allocate it to an order.
6. **Report the problem documents** at the end: their numbers, grouped by
   cause (unknown customer / unknown product / missing salesperson). That
   list is the person's work item, not a failure of the import.
7. **Spot-check** a handful of imported documents with
   `GET /sales-quotations/{id}/detail` — lines, adjustments, the total — and
   show one to the person.

## Opening balances: import the facts, then match them

Opening balances are the step that actually decides whether a company can
switch, and they are two imports plus a matching pass — never one column.

An imported invoice arrives **fully outstanding**, and an imported payment
arrives **fully unapplied**. There is deliberately no "already paid" column on
either row: writing settlement straight into the ledger would bypass the
over-application, direction and currency guards that are the only reason the
ledger can be trusted, and a wrong opening balance is the one migration error
nobody catches for months.

So the sequence for a half-paid historical invoice is:

1. import the invoice at its **full** original amount, with its own `due_date`;
2. import the payment that was already received, at its own amount;
3. match them with `POST /payments/{payment_id}/apply` — the same guarded call
   the finance agents use every day.

For a company that only wants the open balance and not the history, importing
the invoice at its **remaining** amount is a legitimate simplification — but it
is the person's decision, not yours. Say what it costs: the original amount and
the collection history are gone, and any later reconciliation against the old
system will not tie out. Ask before choosing it.

Reconcile before declaring done: the sum of `outstanding_amount` per customer
should equal the old system's AR ledger. Report the comparison; a migration
that imported cleanly and still disagrees with the old trial balance has not
succeeded.

## Two Decisions Only The Person Can Make

**An unmatched customer or product.** Default (`on_missing_reference:
"error"`) reports those documents and imports the rest. The alternative
(`"snapshot"`) imports them anyway, keeping the historical text with no link
to master data. Put it to them plainly:

> "1,240 documents reference customer codes that are not in the system (43
> customers in all, such as C-0881). Two options: add those 43 to master data
> first and the documents will link; or import them as historical text, keeping
> the customer name on each document but with no link to a customer record.
> Which would you like?"

Never choose silently. A snapshot-imported document can never be found by
"what has this customer bought over the years" — that is a real loss, and it is
theirs to accept.

**A departed salesperson** is always an error, in both modes: a document
cannot exist without an owner. The fix is to create the employee record
(archived is fine — they are history too), then re-run. **A purchase order's
vendor** works the same way: the counterparty is not optional, so an
unmatched `vendor_code` is always an error — create the vendor first
(archived is fine), never snapshot around it.

## Resuming, And Why Re-running Is Safe

The document number is the identity and the upsert key. Re-importing the same
file reports `unchanged` and writes nothing. So:

- interrupted at row 180,000 → **just run the whole file again**; the first
  180,000 land as `unchanged` in seconds and the rest import normally.
- a corrected file → re-run it; changed documents report `updated`, their
  lines and adjustments replaced wholesale.
- never "resume from row N" by hand. Re-running the whole file is both
  cheaper and safer than trusting your own bookkeeping about where it stopped.

## What This Skill Never Does

- Import documents before master data, or invent a customer/product/employee
  to make a row pass.
- Change a historical document's status to walk it through the lifecycle. It
  ended as it ended; `accepted`/`declined`/`signed` import as-is.
- Let the server allocate a number over a historical one — the original
  number IS the record's identity, and losing it breaks every reference the
  person still has on paper.
- Decide the unmatched-reference policy without asking.
- File today's quotation or order — that is $oryh-quotation-submit and
  $oryh-order-submit.

## Reference

- [references/api.md](references/api.md): both bulk endpoints, the row shape,
  the report contract, and the chunking script.

Chinese request aliases and original example wording are available in
[locale examples](locales/zh-CN/examples.json); preserve user-provided names and text.
