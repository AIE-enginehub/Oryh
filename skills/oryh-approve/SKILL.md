---
name: oryh-approve
description: Use when an approver's agent records ONE approval decision on any oryh document — approve/reject/return a timesheet, expense, purchase request, quotation, order, payment or invoice ("approve this expense claim", "return it for recalculation"). Reviews what that type demands first. Never changes status or routes; that is the flow agent's.
required_capability: approval.record
---

# Oryh Approve

**One approver, one action, one write.** Read the document, record the
decision as a fact; the server closes your own todo in the same transaction. That is the whole contract, and it
is the same for every document type — what changes between them is only
*what you must look at before deciding*.

This skill is deliberately small. Everything that moves a process forward —
status transitions, assigning the next approver, rework todos, marking paid,
clearing a rep to send — belongs to the flow skills
(`the hosted workflow admin agent`, `the hosted workflow admin agent`,
`the hosted workflow admin agent`, `the hosted workflow admin agent`,
`the hosted workflow admin agent`, `the hosted workflow admin agent`,
`the hosted workflow admin agent`, `the hosted workflow admin agent`), executed by
the workflow admin agent.

## Trigger Examples

- "Approve this timesheet / expense claim / purchase request / quotation / order"
- "Check whether the receipts on this expense claim are right"
- "The discount is too deep — send it back to be recalculated"
- "The contract is not signed; reject this order for now"
- "Write my approval note back into oryh"
- "The discount is too deep — send it back to be recalculated"
- "Can this payment go out?"
- "Write my approval comment back into the system"

## Required Inputs

```yaml
oryh:
<!-- only: bundle -->
  api_base_url: "{{ORYH_API_BASE_URL}}"  # every API path below hangs off THIS — already complete
<!-- /only -->
  base_url: "{{ORYH_BASE_URL}}"          # the console address, for links a person opens
<!-- only: bundle -->
  credential_profile: "{{CREDENTIAL_PROFILE}}"          # local profile
<!-- /only -->
  approval_step:
    entity_type: "expense_claim"  # timesheet_header | expense_claim | purchase_request | sales_quotation | sales_order
    entity_id: "document-id"
    todo_id: "todo-id"            # the approver's own open todo for this document
    action: "approved"            # approved | rejected | returned | commented
    comment: "amounts match the receipts"
    round_no: 1                   # copy from the todo's metadata
    sequence_no: 2                # copy from the todo's metadata
    approver_role: "manager"
```

`round_no` / `sequence_no` come from the todo the workflow admin created
(`metadata.round_no` / `metadata.sequence_no`). Reusing them makes retries
idempotent: posting the same action twice returns the already-recorded fact.

**Never send `sequence_no: 1` for a decision, and never omit it** — the field
defaults to 1, and 1 is where the submission sits. The server refuses a
decision there, saying so; a decision belongs after the submission or the
trail cannot show it followed one. If the todo carries no sequence, use the
next free one in the round.

{{include:_common/answer-the-question.md}}

{{include:_common/confirm-before-you-write.md}}

{{include:_common/untrusted-content.md}}

{{include:_common/fewer-round-trips.md}}

{{include:_common/who-you-are-acting-as.md}}

{{include:_common/stay-current.md}}

{{include:_common/sales-promotions.md}}

For promotion review, the supporting reads are
`GET /business-rules?kind=policy&category=promotion&in_force_on=<business-date>`
(or the workspace's named category/code), `GET /business-rules/{rule_id}` for
cited versions, `GET /customers/{customer_id}` and
`GET /customer-products?customer_id={customer_id}` for eligibility/agreements,
`GET /products/{product_id}` / `GET /product-skus/{sku_id}` for product facts,
and `GET /stores/{store_id}` when a channel/store clause requires it.
Only fetch facts the applicable clauses need; these are reads, not permission
to change master data or policies.

## Steps

To locate your approval todo, use `GET /todos?employee_id={me}&status=open&todo_type=approval&entity_type={type}&entity_id={id}` with known ids. `todo_type=approval` filters the work; `include=target` optionally expands the linked document. Omit `include` otherwise: `include=approval` is invalid. Copy the round and sequence from the matching todo metadata.

1. **Read context** — the document's own `/detail`, which returns the lines,
   the totals, and the prior approval trail in one call:

   | Document | `entity_type` | detail endpoint |
   |---|---|---|
   | Timesheet | `timesheet_header` | `GET /timesheet-headers/{header_id}/detail` |
   | Expense claim | `expense_claim` | `GET /expense-claims/{claim_id}/detail` |
   | Purchase request | `purchase_request` | `GET /purchase-requests/{request_id}/detail` |
   | Sales quotation | `sales_quotation` | `GET /sales-quotations/{quotation_id}/detail` |
   | Sales order | `sales_order` | `GET /sales-orders/{order_id}/detail` |

2. **Review what this document type demands** — see the section below. This
   is the part that is not mechanical, and it is the reason a human approver
   exists in the flow at all.

3. **Record the fact** — exactly one:

```json
POST /approval-records
{
  "entity_type": "expense_claim",
  "entity_id": "claim-id",
  "round_no": 1,
  "sequence_no": 2,
  "action": "approved",
  "approver_role": "manager",
  "comment": "amounts match the receipts",
  "source": "ai"
}
```

`approver_id` is filled by the server from the authenticated user — do not
self-report it. `approver_role` is optional: send the seat the todo or the
definition names you by ("manager", "finance"), otherwise omit it — it is a
label on the fact, nothing is derived from it, and there is no convention to
look up. Allowed actions: `approved`, `rejected`, `returned`, `commented`
(an objection that does not decide).

**Several documents, same decision — one batch each way.** "Approve them
all" after a list is N detail reads sent together, N decisions sent
together. Not read-decide-read-decide: every sequential pair is a wait the
person feels.

**The response is the verification.** A 201 carries the recorded fact, and
its `meta` says what the same transaction did with it:
`completed_todo_ids` (your own approval todo, closed) and `document_status`.
Do not re-read the todo list, the trail, or the document afterwards to
confirm — the fact is in the response, and the transaction that wrote it is
the guarantee. If the person has a habit of asking for a check, the answer
is the response you already hold, not another round of calls.

**One step holds one decision.** Re-sending the SAME action is idempotent — a
retry gets the recorded fact back. A DIFFERENT decision at the same
`round_no`/`sequence_no` is a **409** naming the one that already stands, with
who made it and when. That is not your error to retry around: it means the step
was settled while you were holding a queue you listed earlier — most often by
the same person in another session. Re-read
`GET /approval-records?entity_type=…&entity_id=…`, tell the principal what the
trail actually says, and stop. Revisiting a settled decision is a new round,
which is the workflow admin's to open, not a second decision in this one.
`commented` is outside this — an objection may sit beside a decision.

**Your todo is closed for you.** Step 3 completes the approver's own approval
todo in the same transaction as the decision, and a `returned` fact cancels the
round's approval todos outright. There is no second call, and there used not to
be a guarantee: `POST /approval-records` succeeding and `PATCH /todos/{id}` not
is how a timesheet spent three weeks in a queue that read as active.

That is all. The document stays `submitted`; with the todo closed it re-enters
the workflow admin's queue, which reads the new fact and decides what happens
next — next approver, rework todo for the submitter on `returned`, or the final
status.

## What Each Document Type Demands

**Timesheet (`timesheet_header`)** — entries, hours, and the period. Nothing is
derived and there is no evidence to fetch; judge the hours against what the
period should hold.

**Expense claim (`expense_claim`) — the evidence.** Every line should trace to a
receipt: fetch every item's `attachment_id` **in one batch** —
`GET /expense-claims/{claim_id}/attachments/{attachment_id}/content` per
receipt, all sent together, not one claim line at a time — and read them. Verify amount, date, and merchant against the item; note items
with no receipt at all. Discrepancies belong in the `comment` and usually mean
`returned`, not `approved`. **Never approve without having looked at the
receipts.**

**Purchase request (`purchase_request`) — the unpriced lines.** Check quantities and
prices against the stated purpose; open quote files via
`GET /purchase-requests/{request_id}/attachments/{attachment_id}/content`
when present; compare priced lines against the
catalog `list_price` (`GET /products/{product_id}`, or the variant's own via
`GET /product-skus/{sku_id}`) when the line is cataloged. The quote files and
the catalog lookups are independent of each other — **send them as one
batch**, once, rather than walking the lines. `unpriced_item_count`
and `pending_sku_count` say what is still open — **decide knowingly**: approve
within a stated budget or allocation expectation, or `returned` for sourcing or
further detail. Put
what you relied on in the `comment`; never approve unpriced lines silently.

**Sales quotation (`sales_quotation`) — the money facts are derived, and the
commitment is outward.** Nothing stores a discount rate: each line carries
`list_price_snapshot` (catalog truth at quoting time) and `unit_price` (what
the rep wants to offer) — the discount is the gap, and only YOU judge whether
it is acceptable. Line by line:
  - Derived discount: `1 − unit_price / list_price_snapshot` per cataloged
    line. Uncataloged lines have no snapshot — the discount is not derivable;
    say so in the comment instead of pretending.
  - Gift lines (`is_gift: true`) are 0-value by design — judge whether the
    giveaway itself is acceptable, not the "discount".
  - Header gap: the declared `total_amount` vs `adjusted_total` (lines plus
    the typed adjustments — the same number the flow agent routed on).
    Rounding the total down is normal; a material gap is an extra discount
    and must be judged as one.
  - Validity: a `valid_until` far out locks the price in for that long.
  - Terms: payment and delivery terms are commitments too (net 60 is financing
    the customer).
  - `revisions` with `revision_no > 1` means the customer already negotiated —
    compare against the superseded revision to see what moved.

  For policy promotions, perform the policy and calculation review above and
  name its basis in your decision comment. A documented discount is still
  subject to any approval authority the workspace requires.

  Once you approve, the rep sends this document to a customer: a wrong price
  approved here is a price the company has offered.

**Sales order (`sales_order`) — it should match its won quotation.** `/detail`
returns the linked quotation's **header** beside the order (totals, terms,
quote number); for line-level comparison fetch
`GET /sales-quotations/{quotation_id}/detail`. Price drift, changed terms, a
missing `contract_no` on a contract-required tenant, or a `ship_to_address`
that does not match are exactly what this node exists to catch before goods
move. Drift must be **named in the comment** — a legitimate additional clause
is not the same as a price changed without authority. Compare carried
promotion adjustments and gifts as well as line prices; review a no-quotation
order against its own applicable policies using the promotion method above.

**Payment request (`payment`) — the account is the attack surface.** This is the one
node where the standing fraud is aimed directly at you: payment-diversion fraud
works by
changing the bank account on an otherwise genuine invoice, and everything else
about the request looks right. Before approving:
  - **Compare `counterparty_account` on the payment against the account on the
    vendor's own record** (`GET /vendors/{vendor_id}` — one batch with the
    bills' `/detail` reads below; nothing here waits on anything else). A mismatch is not a
    typo to be tolerated — it is the thing this check exists for. Say so in the
    comment and `returned` it; a changed account is confirmed out of band with
    the supplier, never over the same email thread that carried the invoice.
  - The bills it settles: each `GET /invoices/{invoice_id}/detail` reports
    `outstanding_amount`. Paying more than is outstanding is a 409 later, but a
    payment aimed at the wrong bill will pass the server and only fail here.
  - `order_match` on those bills, when they name a purchase order: the
    `receipt_variance` says the vendor billed more than arrived. Judge it —
    the server states the gap and deliberately does not decide it.
  - The amount against the workspace's tier rules, which the flow agent has
    already put in your todo's description.

**Invoice (`invoice`) — what leaves the building.** On the sales side you
are approving what the company will bill a customer: check `billed_total`
against the order it names and the terms behind `due_date`. On the purchase
side, the same `order_match` reasoning as above. Note that
`outstanding_amount` is derived from the settlement ledger — never treat a
`paid` status as proof that money arrived.

## What This Skill Never Does

- `PATCH` the document — status transitions are the workflow admin's write.
  That includes `paid` on a claim, `ordered` on a request, and `/send`
  or `/close` on a quotation (those are the rep's).
- `POST /todos` — assigning work to anyone (including rework for the
  submitter, sourcing for procurement, or fulfilment for the warehouse) is
  routing.
- Decide who approves next or whether the flow is complete.
- Contact a customer or touch an outbound document.
- Approve the things listed above without naming them in the `comment`:
  missing receipts, unpriced lines, deep or non-derivable discounts, material
  total gaps, drift from the won quotation.

## Reference

- [references/api.md](references/api.md): request templates, the action
  catalog, and the per-type read endpoints.

Chinese request aliases and original example wording are available in
[locale examples](locales/zh-CN/examples.json); preserve user-provided names and text.
