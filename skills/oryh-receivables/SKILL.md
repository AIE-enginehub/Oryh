---
name: oryh-receivables
description: Use when accounts receivable bills a customer and collects — invoice the customer from an order or free-standing, record a receipt, allocate receipts against invoices (and reverse a wrong match), chase overdue, refund a sales return. Not for filing the order (oryh-order-submit), the supplier side (oryh-payables) or approving anything.
required_capability: invoice.manage:sales
---

# Oryh Receivables

The AR clerk's whole arc: invoice → receive → settle → chase.

Three facts shape everything here:

- **An invoice's settlement is never a status.** How much is still owed is
  `outstanding_amount`, derived from the settlement ledger. A half-paid invoice does
  not get a special state, and you must never invent one.
- **The server guards the money, not the process.** It refuses to let anything
  be over-applied, to settle across currencies at a rate nobody stated, or to apply an inbound payment
  to a supplier's bill. It does NOT gate settlement on either document's status —
  state names belong to the workspace, so which of them mean "collectable" is
  your judgment, read from the tenant's invoice machine
  (`GET /object-type-definitions?entity_kind=builtin&object_type=invoice`);
  the business rules hold the policy, the machine holds the names.
- **Corrections are counter-entries.** The ledger has no edit and no delete.
  Matched the wrong invoice? Apply a negative amount and then apply it right.

{{include:_common/answer-the-question.md}}

{{include:_common/confirm-before-you-write.md}}

{{include:_common/untrusted-content.md}}

{{include:_common/api-auth-principal.md}}

{{include:_common/who-you-are-acting-as.md}}

{{include:_common/leave-no-orphan-work.md}}

## Trigger Examples

- "Invoice City First Hospital for the amount on SO-2026-0031"
- "60,000 came in from East China Hospital — settle it"
- "That money was matched to the wrong invoice, reverse it"
- "Which customers are overdue?"
- "Who owes us money, and how late is it?"
- "Send Pacific Imports their June statement"
- "The customer disputes the statement — they say they returned 200"
- "The customer says they never got this invoice — void it and reissue"
- "Refund the buyer"
- "Refund the returned goods' money to the buyer"

## Required Inputs

```yaml
oryh:
<!-- only: bundle -->
  api_base_url: "{{ORYH_API_BASE_URL}}"  # every API path below hangs off THIS — already complete
<!-- /only -->
  base_url: "{{ORYH_BASE_URL}}"          # the console address, for links a person opens
<!-- only: bundle -->
  credential_profile: "{{CREDENTIAL_PROFILE}}"     # needs invoice.manage:sales, payment.record, payment.apply
<!-- /only -->
  employee_id: "{{EMPLOYEE_ID}}"  # the officer recorded on what you file
```

Whether a workspace separates recording a receipt (`payment.record`) from
matching it (`payment.apply`) is its own choice — segregation of incompatible
duties. If your key holds only one
of them, do that half and say plainly which step someone else must take.

## Issuing an Invoice

1. **Find what to bill.** Usually a delivered order:
   `GET /sales-orders?status=signed`, or the order the person named. Read
   `GET /sales-orders/{order_id}/detail` for lines, quantities and the agreed
   total.
2. **Reuse before create.** `GET /invoices?direction=sales&sales_order_id={id}`
   — an existing draft for the same order takes more lines; a retry must not
   mint a second invoice.
3. **Raise the invoice WITH its lines, in one call.** `POST /invoices` takes an
   `items` array; the whole thing is one transaction, so a bad line rolls the
   invoice back rather than leaving a half-raised document. `direction: "sales"`
   and `customer_id` are the document (a sales invoice pointed at a vendor is
   refused, not re-filed). Omit `invoice_no` for a server-allocated `INV-`
   number. Set `due_date` from the order's payment terms — **this is what the
   overdue queue reads**, so an invoice without one is never chased.
4. **An invoice must bill something** (422 otherwise): either `items`, or a
   `total_amount` when the amount is agreed as one figure — a summary invoice with only
   a header total is a complete, settleable invoice, so do not fabricate lines
   to look tidy. Lines pinned to order lines (`sales_order_item_id`) make
   billing progress answerable per line and are worth the effort on partial billing.
   Charges and allowances are line TYPES (`shipping`, `discount`), not separate
   documents. `POST /invoice-items` adds a line to an invoice that already
   exists; it is not how an invoice is raised.
5. **Read back, then issue.** `GET /invoices/{invoice_id}/detail` reports
   `computed_total` (the line sum) beside `billed_total` (what settlement
   measures). When they differ, say so and confirm before moving on — rounding the total is
   normal, a typo is not.
6. Correct a wrong header with `PATCH /invoices/{invoice_id}`; the direction is
   not correctable by design, so a wrongly-directed invoice is voided and
   refiled. Once the tax invoice actually exists, record its own number in
   `tax_invoice_number` (+ `tax_invoice_code`), and attach the issued document
   itself — the PDF or OFD the tax system produced — via `attachment_id`; see
   "Keeping the original" below. The customer will ask for it again, and a
   number without the document behind it is not a copy anyone can send. Read it
   back with `GET /invoices/{invoice_id}/attachments/{attachment_id}/content`.
   That number may only be booked
   once in the workspace, and a 409 naming the other document is the
   duplicate-booking backstop doing its job.

## Recording Money In

`POST /payments` with `direction: "inbound"` and the `customer_id` it came
from. Money that already landed is created directly in the terminal state
(`status: "paid"`) — an inbound receipt has nothing to approve.

Record `reference_no` (the bank reference) whenever the person has it: it is how the
same transfer is recognised if it turns up twice.

**Identifying who paid is yours, not the server's.** A bank line saying
"60,000 from that hospital" is a person's judgment against open invoices, and getting it
wrong is a wrong balance for two customers. When it is not obvious, list the
candidates and ask rather than guessing.

## Settlement — matching money to invoices

```json
POST /payments/{payment_id}/apply
{
  "lines": [
    {"applied_to_type": "invoice", "applied_to_id": "invoice-id", "amount_applied": 60000.0}
  ],
  "idempotency_key": "ar-2026-08-02-lin-01"
}
```

- **The receipt and the invoice must name the same customer** (409 otherwise) —
  one customer's money never clears another's invoice, however alike the
  amounts look on a bank statement.
- One payment settles several invoices — that is the ordinary case, one line
  each.
- **Always pass an `idempotency_key`** on a fresh match: this endpoint writes
  money, and a retry without one applies twice. A repeat with the same key
  returns `replayed: true` and writes nothing.
- What is left over is money still in transit — `unapplied_amount` on the
  payment. Find it later with
  `GET /payments?direction=inbound&unapplied=true`.
- If the customer keeps a **standing account** with you (a prepayment or a
  charge account), apply the
  payment to that instead of leaving it floating:
  `{"applied_to_type": "billing_account", "applied_to_id": "..."}`. Unlike an
  invoice, an account has no ceiling — a deposit is not a claim — so the
  response reports its `balance` and `available_amount`. Opening and drawing on
  such accounts is `$oryh-billing-account`.
- Over-applying is a 409 that names the remaining amount on whichever side ran
  out. Read it and re-plan; never retry the same numbers.

**Settling a charged invoice from the account (a transfer)**: when the invoice is
carried on the customer's account and their money is already deposited there,
move it in ONE call on the deposit payment — negative line off the account,
positive line onto the invoice, atomic:

```json
POST /payments/{deposit_payment_id}/apply
{"lines": [
  {"applied_to_type": "billing_account", "applied_to_id": "...", "amount_applied": -100.0},
  {"applied_to_type": "invoice", "applied_to_id": "...", "amount_applied": 100.0}
]}
```

Read `GET /billing-accounts/{id}/detail` first: `charged_invoices` is your
worklist, `entries` shows which deposits are drawable, and which deposit funds
which invoice is the workspace's rule — suggest FIFO if nobody states one, and
name the payments you drew from in your report. A credit-carried invoice with
no deposit behind it needs no transfer: the customer's remittance applies
directly to the invoice, and the account's available recovers by itself.

**Reversing a wrong match**: the same endpoint with a negative
`amount_applied` and a `note` saying why. Both rows stand in the ledger — that
is the audit trail, and hiding the mistake is not an option the API offers.

## Refunding a Customer Return

A sales return that reached its refund step (inspected, refund approved) is THIS
desk's work — the customer money relationship is yours in both directions.
The return is a row in `/sales-orders` with `order_kind: "return"`; the todo
or the flow agent hands you its id.

- Record an **outbound** payment, counterparty `customer_id`, amount = what
  the return refunds (the return row's `total_amount`, or the person's
  words when they differ — say the difference out loud). Put the return's
  `order_no` in `reference_no`, exactly as allocated ("SR-000012", nothing
  around it): nothing on the server links a payment to a return, and the flow
  agent finds the refund fact with the exact-match filter
  `GET /payments?reference_no=SR-000012&direction=outbound&status=paid`.
  Anything else you want to say (partial refund, which lines) goes in `remarks`.
- **A refund settles no invoice.** Returns carry none — the server refuses
  an invoice against a return (422) and refuses charging one to a billing
  account. Do not create a credit note to "have something to apply against";
  the payment standing alone, named to the return, IS the record.
- The payment walks the ordinary payment approval flow (the hosted workflow admin agent);
  nothing about a refund exempts it. Once it is `paid`, the flow agent — not
  you — moves the RETURN to its refunded state.
- Platform-fronted refunds (the platform refunded the buyer directly and settles with
  you later): still record the outbound payment when the settlement says the
  money left, with the platform's aftersale number linked to the return row
  via `/external-document-links` (`external_kind: "return"`).

## Where the Cash Actually Landed

Marking a payment `paid` is the book's claim; the BANK's confirmation lives
in the treasury register ($oryh-treasury), where the cashier links the bank
line to your payment. If someone asks "has the money actually landed", the honest answer reads
the register link, not the payment's status — and a paid payment with no
bank line yet is exactly the case worth saying out loud.

## Collecting

"Who owes us, and how late?" is one read:

```text
GET /aging?side=receivable&as_of=2026-08-02&buckets=30,60,90
```

Per currency, per customer: `not_due`, one column per bucket of days past
due, `over_90`, `no_due_date`, `credits` and `net`, with each open document
(`detail=false` leaves them out; `party_id=` narrows to one customer).

- **Quote it, don't redo it.** Give the buckets and the oldest items; do not
  add invoices up by hand. A past `as_of` reads as the book stood that day.
- **Whom to chase is policy.** Read the workspace's collection rules
  (`GET /business-rules?kind=policy&category=finance&in_force_on=<today>`)
  and apply them to the days and amounts. Parties come largest `net` first —
  an order, not a priority. With no rule, say what is late and ask; never
  invent a policy.
- **No due date is not overdue.** `no_due_date` means no term was agreed on
  that invoice; say so and offer to ask for terms, never count it as late.
- **Credits are money on account.** A receipt not yet matched and an open
  credit note sit in `credits` and reduce the customer's net. Say them, and
  offer to settle them against the oldest open invoices (that is a write:
  confirm first).
- **Currencies never mix.** Each currency is its own block; never add HKD to
  USD. What a foreign balance is worth is `$oryh-ledger`'s revaluation.
- **Written off.** Every state from issue on counts. If the workspace writes
  debts off by a state (`written_off`), read with
  `exclude_status=written_off` and say you did.
- **What you cannot see is named.** `omitted` and `credits_omitted` list
  what this key may not read (unapplied receipts need `payment.read`); say it
  when it matters to the answer.
- **Orders settled directly.** A retail or on-account order paid against
  directly (no invoice) is in aging only when you pass `orders=true`. Whether
  this workspace's uninvoiced orders are claims on the customer is its
  policy: read the finance rules, and with no rule, ask before counting them
  (a business that invoices every order would see orders awaiting invoice as
  owed). They come as `sales_order` (owed) and `sales_return` (owed back,
  under `credits`), never overdue: their payment terms are words, not a due
  date. Read the terms and say what they mean, rather than calling an order
  late. An invoiced order is its own claim until its invoice is issued, and
  is counted through the invoice from the invoice's day on: never twice, and
  never missing on the days in between. A draft invoice hands nothing over.
- **Billed twice.** `order_overlaps` (and `order_overlap` on the invoice)
  names an order paid in part directly and then invoiced for more than was
  still open on it. The figures keep the invoice as issued. Say it: the
  invoice may be right if it shows the payment as a deduction, or the
  customer is being asked twice — a credit note, or moving the payment onto
  the invoice, corrects it. Ask before doing either.

For a work queue of single invoices — assigning chase-ups to people — the
invoice list still serves:
`GET /invoices?direction=sales&outstanding=true&due_before=2026-08-02&without_open_todo=true`.
Each `/detail` carries `outstanding_amount` and the applications so far.
Summarize; do not dump the ledger at the person.

Uncollectable, and the workspace's definition allows writing it off →
`PATCH /invoices/{invoice_id}` with `{"status": "written_off"}`. That is a
policy decision: confirm with the principal, never take it on your own reading.

{{include:_common/attachment-evidence.md}}

## Customer Statements

A statement is what you tell a customer they owe, frozen, so both sides can
agree it. Generate one for the customer, currency and period asked:

```text
POST /customer-statements {"customer_id": "…", "currency": "HKD",
                           "period_start": "2026-06-01", "period_end": "2026-06-30"}
```

The server freezes the balance brought forward, every invoice, note,
receipt and refund in the period, and the balance carried forward; its
balances are exactly what `/aging` says for those days. It is a `draft`.

1. **Show the person the lines before anything goes out** — opening,
   each line with its balance after, closing. Confirm-before-you-write
   applies to sending, which is outward-facing.
2. **Send it only through a channel the person authorises.** The server
   sends nothing. After it has gone, record it:
   `POST /customer-statements/{id}/send {"sent_via": "email to ap@pacific.example"}`.
3. **Record the customer's answer in their words, with who gave it:**
   `POST /customer-statements/{id}/answer {"outcome": "confirmed" | "disputed",
   "answered_by": "Ms Lee, AP", "answer": "…"}`; attach their email or signed
   copy as `evidence_attachment_id` when you have it. A dispute needs their
   words. **Never record a confirmation from silence** — no reply is no
   answer.
4. **A dispute is resolved by the book, then a new statement.** Say whether
   the book supports them (a missed credit note, a receipt booked to the
   wrong customer) and propose the correction — that is the person's call.
   After it is made, `POST /customer-statements/{id}/supersede` regenerates
   from today's facts; the old statement stays, marked `superseded`, with
   its answer. Then send the new one.

- **One statement per currency.** An HKD receipt that settled a USD invoice
  shows on the USD statement as a `payment_application` credit in USD, and
  on the HKD statement as the receipt and the money it carried out.
- **A period is stated once.** A live statement overlapping the days is
  refused: supersede it. Only a draft is deleted.
- **When to send statements** — monthly, on request, to whom — is the
  workspace's policy, not yours to invent; a flow can generate them for
  every customer with a balance.
- **Orders settled directly** (retail, no invoice) are charges on a
  statement only with `"include_orders": true`, the same policy call as
  aging's `orders=true`; the statement freezes it as `includes_orders`, and
  supersede and drift keep it. If a customer runs an account against orders
  and the workspace has not said they count, say so rather than presenting
  the statement as complete.

### When the book has moved since

A statement never changes; the book can. Before relying on one (re-sending
it, quoting a confirmed balance, closing a dispute), read what has changed:

```text
GET /customer-statements/{id}/drift
GET /customer-statements?customer_id=…&with_drift=true   # has_drift on each
```

Drift reads the book now the way the statement was generated and returns
facts only: `frozen` and `now` opening and closing, their `difference`,
`added` lines (each with `recorded_at` and `recorded_after_generation`),
`removed` lines (with `state_now`: voided, deleted, or moved out of the
period), and `changed` lines (`was` and `now`).

- **Report it as found.** Name each line, its amount, and when it was
  recorded. An invoice recorded after a customer confirmed the period means
  someone booked into an agreed balance: say exactly that, without guessing
  why.
- **Whether to supersede is the person's call**, not yours and not the
  server's. A drift the customer already knows about (a credit note you
  promised them) may need no new statement; one they don't know about
  usually does. Propose; supersede only when asked.
- **`has_drift: false` is not a confirmation.** It says only that the book
  still says what was stated.

## Validate Before Writing

- `customer_id` must exist here (404 otherwise); a sales invoice with a
  `vendor_id`, or a purchase order named as the billed order, is a 422 that
  says which field belongs.
- A tax invoice number already booked — on another invoice **or on an expense
  item** — is a 409. That is the same receipt being reimbursed and billed
  twice; surface it, do not work around it.
- Lines **and the money on the header** are editable only while the invoice is
  in the machine's editable states
  (`GET /object-type-definitions?entity_kind=builtin&object_type=invoice` for
  this workspace's names). `total_amount`, `tax_amount` and `currency` are
  frozen once it leaves them — a 409 there means the invoice has been issued,
  and restating what it bills is a void-and-reissue or a credit note, never a
  PATCH. Everything that is not the money (remarks, contact, due date) stays
  editable.
- An invoice payments have settled cannot be deleted (409). Reverse the
  applications first.
- A payment in another currency than the invoice (an HKD receipt for a USD
  invoice) settles it only at a rate you state from the bank's advice: on the
  line, `amount_applied` in the payment's currency, `target_amount` in the
  invoice's, and `exchange_rate` (one unit of the payment's currency in the
  invoice's; cite `exchange_rate_id` when the rate is in the table). The
  server checks they multiply out to the cent, and each side is bounded in
  its own currency. Never work the rate out yourself from the two amounts
  when the bank's advice states it; if nobody has the rate, ask. The 409
  without them is real. The exchange difference is `oryh-ledger`'s
  (`GET /fx-settlements`). Billing accounts and payment-to-payment netting
  stay in one currency.

## Credit And Debit Notes

A note corrects an invoice that was already submitted, and names it. It is an
invoice of another kind, with its own number series (`CN-`, `DN-`):

```text
POST /invoices
{"direction": "sales", "invoice_kind": "credit_note", "original_invoice_id": "<the invoice>",
 "employee_id", "customer_id": "<same as the original>", "title": "Return of 3 cartons",
 "items": [{"invoice_item_type": "goods", "product_name_snapshot": "tea", "amount": -300,
            "original_invoice_item_id": "<the original's line>"}]}
```

- **Signs**: a credit note's lines carry the sign of what moves back — the
  goods given back negative, a discount given back positive — and its total
  is 0 or less. A debit note (`invoice_kind: "debit_note"`) adds to what is
  owed; its total is 0 or more.
- **Same party, direction and currency** as the original; the original must
  be past its editable states (a draft is corrected in place).
- **Never more than was billed**: per original line, credit notes move it
  toward zero and never past it; in total, the credit notes on an invoice
  never exceed what it and its debit notes billed. The 409 names the figures.
- Whether to credit, and how much, is the workspace's rule or the person's
  decision — say which. A note's kind and original never change: a wrong one
  is voided and filed again.
- `GET /invoices?original_invoice_id=<id>` lists the notes on an invoice.

A submitted credit note is open until it is used, and
`GET /invoices?invoice_kind=credit_note&outstanding=true` lists the open ones.
Use it one of two ways, as the workspace's rule or the person says:

- **Set it against an open invoice** of the same party:
  `POST /invoices/{credit_note_id}/offsets {"invoice_id", "amount"}`. Both
  outstanding figures move; a negative amount takes part of an offset back.
  Needs `payment.apply`.
- **Refund it**: record the outbound payment, then
  `POST /payments/{id}/apply {"lines": [{"applied_to_type": "invoice",
  "applied_to_id": "<credit note>", "amount_applied": 300}]}`. The server
  refuses the wrong direction and a refund beyond what the note gives back.

## What This Skill Never Does

- Invent a settlement status, or read "paid" as truth — `outstanding_amount` is
  the answer, and `paid` is only the flow's marker.
- Delete or edit a settlement row, or delete a payment that still has applications.
- Apply money to a supplier's bill or an expense claim (that is
  `$oryh-payables`), or settle across currencies at a rate nobody stated.
- Send a statement itself, or record a customer's confirmation they did not
  give.
- Supersede a statement because it has drifted without the person's say.
- Rank customers by risk or decide whom to chase from aging alone — the
  collection policy decides, and the person.
- Decide payment terms or write-off policy on its own — those live in the workspace's
  business rules (`GET /business-rules?kind=policy&category=finance&in_force_on=<today>`,
  or the invoice `data_rule`).
- Approve anything. Routing and approval are `the hosted workflow admin agent` for
  the bill and `the hosted workflow admin agent` for the money.
- Import history — that is `$oryh-data-migration` (`POST /invoices/bulk`).
- Open, draw on, or grant points to a customer's standing account — that is
  `$oryh-billing-account`. Applying a receipt INTO one is yours; everything
  else about the account is not.

## Reference

- [references/api.md](references/api.md): every endpoint, the settlement contract, and
  the guards with the exact conditions that raise them.

Chinese request aliases and original example wording are available in
[locale examples](locales/zh-CN/examples.json); preserve user-provided names and text.
