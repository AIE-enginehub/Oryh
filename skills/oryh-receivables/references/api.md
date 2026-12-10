# Receivables API

<!-- only: bundle -->
Every path hangs off `api_base_url` exactly as given — no version prefix to add.
<!-- /only -->

{{include:_common/api-conventions.md}}

## Invoices (sales side)

| Call | Purpose |
|---|---|
| `GET /invoices?direction=sales&status=draft` | this workspace's sales invoices; `status` must be a state of the tenant's machine (422 names the real ones) |
| `GET /invoices?direction=sales&customer_id={id}&outstanding=true` | one customer's open items |
| `GET /invoices?direction=sales&outstanding=true&due_before=2026-08-02` | overdue receivables |
| `GET /invoices?direction=sales&invoice_kind=credit_note&outstanding=true` | credit notes not yet refunded or set against an invoice |
| `GET /invoices?original_invoice_id={id}` | the credit and debit notes on one invoice |
| `POST /invoices/{id}/offsets` | a credit note set against an open invoice of the same party: `{invoice_id, amount}` |
| `GET /invoices/{id}/offsets` | the offsets an invoice or credit note takes part in |
| `GET /invoices?direction=sales&outstanding=true&without_open_todo=true` | open items nobody is chasing yet |
| `GET /invoices?tax_invoice_number=24312000000098765432` | find by the tax document's own number |
| `GET /invoices?sales_order_id={id}` | what has already been billed for an order |
| `POST /invoices` | file one |
| `GET /invoices/{invoice_id}` | the header |
| `GET /invoices/{invoice_id}/detail` | lines, applications, totals, and the order match |
| `PATCH /invoices/{invoice_id}` | correct the header, or move the status |
| `DELETE /invoices/{invoice_id}` | soft delete — refused while payments are applied |
| `POST /invoices/{invoice_id}/restore` | undo that |
| `POST /attachments` | upload the issued tax document; the id goes in `attachment_id` |
| `GET /invoices/{invoice_id}/attachments/{attachment_id}/content` | read that file back |
| `GET /payments/{payment_id}/attachments/{attachment_id}/content` | the bank slip on a receipt of funds |
| `POST /invoices/{invoice_id}/submit` | draft → submitted (an invoicing request) |

`keyword=` also matches title, invoice_no, tax_invoice_number and the
counterparty snapshot. Lists accept `page`/`size`.

### Create

```json
POST /invoices
{
  "direction": "sales",
  "employee_id": "{{EMPLOYEE_ID}}",
  "customer_id": "customer-uuid",
  "title": "July 2026 goods",
  "invoice_date": "2026-07-31",
  "due_date": "2026-08-30",
  "currency": "CNY",
  "tax_amount": 5522.12,
  "invoice_type": "vat_special",
  "sales_order_id": "order-uuid",
  "items": [
    {"line_no": 1, "product_id": "product-uuid", "quantity": 4,
     "unit_price": 12000.0, "amount": 48000.0, "tax_rate": 13.0,
     "sales_order_item_id": "order-line-uuid"}
  ]
}
```

- `items` ride the create in one transaction: a bad line rolls the whole
  invoice back, so a validation error never leaves a half-raised document.
  The response reads the lines back under `items`.
- **An invoice must bill something**: send `items`, or a `total_amount` when the
  amount is agreed as one figure (a summary invoice). Neither is a 422.

- `direction` and `customer_id` are the document. A `vendor_id` here is a 422.
- `invoice_no` is server-allocated (`INV-`) unless you bring the workspace's
  own; a duplicate is a 409.
- `due_date` is what the overdue queue reads. Without it the invoice is never
  chased.
- `total_amount` may be omitted when there are lines — then the line sum is
  what settlement measures. `/detail` reports both.
- `total_amount`, `tax_amount` and `currency` are frozen once the invoice
  leaves its editable states (409). Restating what an issued invoice bills is a
  void-and-reissue or a credit note, never a PATCH.
- `invoice_type` must be an active option:
  `GET /type-options?family=invoice_type` (`POST /type-options` extends it).

### Lines

| Call | Purpose |
|---|---|
| `GET /invoice-items?invoice_id={id}` | this invoice's lines |
| `POST /invoice-items` | add a line to an invoice that already exists (raising one is `POST /invoices` with `items`) |
| `GET /invoice-items/{item_id}` | one line |
| `PATCH /invoice-items/{item_id}` | correct it |
| `DELETE /invoice-items/{item_id}` | drop it |

```json
POST /invoice-items
{
  "invoice_id": "invoice-uuid",
  "line_no": 1,
  "invoice_item_type": "goods",
  "product_id": "product-uuid",
  "quantity": 4,
  "unit_price": 12000.0,
  "amount": 48000.0,
  "tax_rate": 13.0,
  "sales_order_item_id": "order-line-uuid"
}
```

- `invoice_item_type` carries charges and allowances: `goods`, `service`,
  `shipping`, `discount` (negative amount), `tax`, `rounding`, `other` —
  `GET /type-options?family=invoice_item_type`.
- Quantity and price are both optional: a freight line has only an `amount`.
- `sales_order_item_id` may only point at a line of the order this invoice
  bills; pin the invoice with `sales_order_id` first or it is a 422.
- Lines are writable only in the machine's editable states (409 otherwise).

## Aging

`GET /aging?side=receivable`

| Parameter | Meaning |
|---|---|
| `side` | `receivable` |
| `as_of` | the day; default today. Outstanding is worked out from facts dated on or before it |
| `buckets` | ascending day edges, at most six; default `30,60,90` |
| `party_id` | one customer |
| `currency` | one currency |
| `detail` | `false` leaves out each party's `documents` |
| `exclude_status` | comma-separated document states to leave out (`written_off`) — the workspace's call |
| `orders` | `true`: also count sales orders and returns settled directly, without an invoice — the workspace's call; needs `order.read_all` |

Counted: sales invoices and notes, and receipts not fully applied, from the day their workflow reached issue (approval, for a
claim) and not void or deleted; settlements by their payment's date (never
before the document), at `target_amount` across currencies; credit-note
offsets by the day recorded; unapplied money from paid payments dated by then.
Days past due = `as_of − due_date`; no due date → `no_due_date`, never
overdue. Unapplied money and open credit notes in the party's favour →
`credits` (negative). Totals per currency, never converted.

```json
{"side": "receivable", "as_of": "2026-06-30",
 "buckets": ["not_due", "1-30", "31-60", "61-90", "over_90"],
 "currencies": [{"currency": "HKD",
   "totals": {"not_due": 48000.0, "1-30": 12000.0, "31-60": 0.0, "61-90": 3500.0, "over_90": 0.0,
              "no_due_date": 0.0, "credits": -2000.0, "net": 61500.0},
   "parties": [{"party_type": "customer", "party_id": "…", "name": "…", "totals": {"…": 0},
                "oldest_days_past_due": 74,
                "documents": [{"type": "invoice", "id": "…", "number": "INV-0042", "status": "issued",
                               "date": "2026-03-20", "due_date": "2026-04-17", "days_past_due": 74,
                               "bucket": "61-90", "billed": 3500.0, "settled": 0.0, "outstanding": 3500.0}]}]}],
 "credits_omitted": false, "omitted": [], "excluded_statuses": [], "basis": "…"}
```

Document `type`: `invoice`, `credit_note`, `debit_note`, `payment`
(unapplied money), and with `orders=true` `sales_order` and `sales_return`.
An order counts from confirmation on, a return from approval on, when it
names a customer, is not deleted and no live invoice names it (an invoiced
order counts through its invoice). It bills its agreed total, else its live
lines and adjustments (a return is negative), is dated by `order_date`, has
no due date (`no_due_date`, or `credits` for a return), carries
`billing_account_id`, and is settled by receipts (+) and refunds (−) applied
to it directly, anonymous ones included. The response echoes `orders`; asked
for without `order.read_all`, orders are left out and named in `omitted`. Parties are ordered by `net`, largest first. `omitted`
names what this key may not read (the receivable side needs `invoice.read:sales`); `credits_omitted` is true
without `payment.read`. Payslips never appear.

## Customer statements

| Call | Purpose |
|---|---|
| `POST /customer-statements` | generate a frozen draft: `{customer_id, currency, period_start, period_end, include_orders?}` |
| `GET /customer-statements?customer_id=&status=&currency=&with_drift=` | statements, newest period first, without lines; `with_drift=true` adds `has_drift` to each |
| `GET /customer-statements/{id}` | header, `items[]`, `basis` |
| `GET /customer-statements/{id}/drift` | what the book says now for the statement's customer, currency and period, against what was frozen |
| `POST /customer-statements/{id}/send` | record it went: `{sent_via, sent_at?}` — draft → sent |
| `POST /customer-statements/{id}/answer` | `{outcome: confirmed\|disputed, answered_by, answer?, answered_at?, evidence_attachment_id?}` — sent → confirmed / disputed |
| `POST /customer-statements/{id}/supersede` | `{period_start?, period_end?}` — a new draft from today's facts; this one → superseded |
| `DELETE /customer-statements/{id}` | a draft only |

Header: `statement_no` (`CS-…`), `includes_orders` (orders settled directly were
stated, as aging's `orders=true`; kept by supersede and drift), `opening_balance` (aging's net for the day
before `period_start`), `charged_total`, `credited_total`, `closing_balance`
(aging's net on `period_end`; opening + charged − credited, a database
fact), `status`, `sent_*`, `answered_*`, `answer`, `supersedes_id`,
`superseded_by_id`.

Each item: `line_no`, `occurred_on`, `entity_type` (`invoice`, `payment`,
`payment_application`, `invoice_offset`, and on a statement that includes
orders `sales_order` — a charge, or a credit for a return — and
`order_invoiced`: on the day an invoice naming an order is issued, a credit of
what was still open on the order, as the invoice takes it over), `entity_id`, `reference`,
`description`, `due_date`, `charge` or `credit` (one positive), and
`balance_after`. A settlement between two documents on the statement moves
nothing and is not a line; one carrying money across currencies, into a
deposit account or onto an order settled directly is.

Drift: `frozen` and `now` (`opening_balance`, `closing_balance`),
`difference` (`opening`, `closing`), `added[]` (lines the book now has in the
period that the statement does not, each with `recorded_at` and
`recorded_after_generation`), `removed[]` (stated lines no longer in the
period, with `state_now`: `exists`, `status`, `deleted`, and for an order
`invoiced_by`), `changed[]`
(stated lines whose amount or day moved: `was` and `now`), `has_drift` and
`basis`. It changes nothing; what to do about it is the reader's.

Refusals: 409 for a period overlapping a live statement of the same customer
and currency (the message names it), a step from the wrong status, deleting
anything but a draft; 422 when there is nothing to state, or a dispute
without `answer`. Writes need `invoice.manage:sales`; reads
`invoice.read:sales` and `payment.read`. On a statement that includes
orders, drift and supersede also need `order.read_all` (403 otherwise), and
`with_drift` gives `has_drift: null` to a reader without it.

## Payments in

| Call | Purpose |
|---|---|
| `GET /payments?direction=inbound&unapplied=true` | money not yet matched to anything |
| `GET /payments?customer_id={id}` | one customer's payments |
| `GET /payments?reference_no=BANK-99887766` | find a bank line already recorded |
| `POST /payments` | record one |
| `GET /payments/{payment_id}/detail` | its applications and what is left |
| `PATCH /payments/{payment_id}` | correct it |

```json
POST /payments
{
  "direction": "inbound",
  "employee_id": "{{EMPLOYEE_ID}}",
  "customer_id": "customer-uuid",
  "amount": 60000.0,
  "currency": "CNY",
  "payment_date": "2026-08-01",
  "payment_method": "bank_transfer",
  "reference_no": "BANK-99887766",
  "status": "paid"
}
```

Exactly one counterparty (`customer_id` here); naming none or two is a 422.
An inbound receipt may be created in any state with `payment.record` alone; an
outbound payment (a refund) created past its initial state needs `payment.advance`.
`payment_method` comes from `GET /type-options?family=payment_method`.

## Settlement

```json
POST /payments/{payment_id}/apply
{
  "lines": [
    {"applied_to_type": "invoice", "applied_to_id": "invoice-a", "amount_applied": 40000.0},
    {"applied_to_type": "invoice", "applied_to_id": "invoice-b", "amount_applied": 20000.0,
     "note": "final payment"}
  ],
  "idempotency_key": "ar-2026-08-02-01"
}
```

Returns the written rows, the payment's `applied_amount` / `unapplied_amount`,
and a `targets` entry per document with its `settleable_total`,
`applied_amount` and `outstanding_amount`.

- A repeat with the same `idempotency_key` returns `replayed: true` and writes
  nothing.
- A negative `amount_applied` reverses an earlier match. Both rows stay.
- Across currencies (an HKD receipt for a USD invoice), the line adds
  `"target_amount": 1000.0` (USD, on the invoice) and `"exchange_rate":
  0.1283697` (one HKD in USD), optionally `"exchange_rate_id"`:
  `amount_applied × exchange_rate` must equal `target_amount` to the cent.
  The payment moves by `amount_applied`, the invoice by `target_amount`. A
  reversal states its own negative pair.
- `GET /payment-applications?payment_id={id}` or
  `?applied_to_type=invoice&applied_to_id={id}` reads the ledger. There is no
  PATCH and no DELETE on it.

### The guards, and exactly when they fire

| Condition | Answer |
|---|---|
| more applied than the payment holds | 409 naming what is still unapplied |
| more applied than the document bills | 409 naming what is still outstanding |
| reversing more than was applied (either side) | 409 |
| inbound payment against a purchase invoice | 409 — that one is settled by an outbound payment |
| payment and document in different currencies | 409 — needs an explicit rate, unsupported |
| target soft-deleted | 404 |
| `amount_applied: 0` | 422 |
| a payment applied to itself | 422 |
| deleting a payment that still has applications | 409 — reverse them first |
| reducing `amount` below what is applied | 409 |
| restating an issued invoice's `total_amount`/`tax_amount`/`currency` | 409 — void and reissue, or raise a credit note |
| deleting an invoice that payments are applied to | 409 — reverse them first |

Not guarded on purpose: the status of either document. State names belong to
the workspace, so "is this collectable yet" is read from the workflow
definition, not from the server.

## Lifecycle

```text
GET /object-type-definitions?entity_kind=builtin&object_type=invoice
```

Shipped default: `draft → submitted → issued`, then `paid`, `written_off` or
`void`; `cancelled` from draft/submitted/returned; `returned` sends a rejected
invoicing request back to its filer. Tenants rename and rewire — read the machine rather than assuming.

`paid` is a flow marker only. The truth is `outstanding_amount` on `/detail`.

## Related

- `GET /business-rules?kind=policy&category=finance&in_force_on=<today>` — the
  workspace's own billing and collection policy, in its own words; its invoice
  `data_rule` and `approval_flow` sit beside it under `kind=`.
- `POST /todos` with `entity_type: "invoice"` — a chase-up assignment.
- `POST /approval-records` with `entity_type: "invoice"` — an approval fact on
  an invoicing request.

## When the decision happened

{{include:_common/when-the-decision-happened.md}}

## Restating The Whole Document

```text
GET  /invoices/{id}/detail                                                    → revision (a hash of the header and the live lines)
POST /invoices/{id}/save?validate_only=true                → the same run, nothing written
POST /invoices/{id}/save
{"expected_revision": "<detail.revision>", "items": [{"id": "<existing line>", "quantity": 3}, {"product_id": "...", "quantity": 1, "unit_price": 8}]}
```

The diff rules are the conventions' (*Writes rewritten*). Only while the invoice is editable (before it is issued); header fields keep their PATCH.
