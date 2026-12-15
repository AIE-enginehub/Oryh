---
name: oryh-billing-account
description: Use for a party's standing balance in oryh — customer deposit, credit limit, member points/stored value (deposit, draw against credit, grant or redeem points, "what is my points balance"). One account is one balance in one unit. Not for invoicing (oryh-receivables) or paying suppliers (oryh-payables); never converts points to money.
required_capability: billing_account.post
---

# Oryh Billing Account

A billing account is **one party's standing balance in one unit**. Money and
points are the same object here — a balance, a floor, an owner, and an
append-only ledger of movements — which is why one customer can hold a stored
value account, a loyalty account and a coupon quota side by side.

Four facts shape everything:

- **The balance is never set; it is posted to.** Every movement is a ledger
  entry, and the balance is their sum. There is no "correct the balance" call.
- **The floor is `-credit_limit`.** A points account has a limit of 0, so it
  cannot be overdrawn. A credit account may go negative exactly as far as it
  was allowed, and the server refuses the entry that would go further.
- **Money and points never convert.** "500 points off 5 yuan" is TWO facts you record
  separately, never one exchange the server performs. See below — this is the
  single most important line in this skill.
- **Corrections are counter-entries.** The ledger has no edit and no delete.

{{include:_common/answer-the-question.md}}

{{include:_common/confirm-before-you-write.md}}

{{include:_common/api-auth-principal.md}}

{{include:_common/who-you-are-acting-as.md}}

## Trigger Examples

- "City First Hospital prepaid 100,000" / "how much credit do they have left?"
- "Add 300 points to the customer for this order"
- "Redeem points against this invoice"
- "Use 500 of her points for ¥5 off this order" / "the order was cancelled — give the points back"
- "Run the points expiry" / "last year's points should be cleared"
- "Freeze this member's account"

## Required Inputs

```yaml
oryh:
<!-- only: bundle -->
  api_base_url: "{{ORYH_API_BASE_URL}}"  # every API path below hangs off THIS — already complete
<!-- /only -->
  base_url: "{{ORYH_BASE_URL}}"          # the console address, for links a person opens
<!-- only: bundle -->
  credential_profile: "{{CREDENTIAL_PROFILE}}"     # needs billing_account.post; opening accounts needs billing_account.manage
<!-- /only -->
  employee_id: "{{EMPLOYEE_ID}}"
```

`billing_account.post` may be scoped to one unit type — a workspace can hand
`:points` to membership operations and `:currency` to finance. Granting points is the
fraud-prone action, which is why it is separable from both opening accounts and
moving money. If your key holds only one scope, do that half and say plainly
who owns the other.

## Opening an Account

`POST /billing-accounts` with exactly one owner (`customer_id`, `vendor_id` or
`employee_id`) and the unit:

- money: `unit_type: "currency"`, `unit: "CNY"`
- points: `unit_type: "points"`, `unit` from
  `GET /type-options?family=billing_account_unit` (the workspace extends it —
  a fuel-card allowance, cinema vouchers, whatever they actually call it)

`credit_limit` is how far the balance may go **negative**. Leave it 0 for
points and for prepaid money; set it only when the workspace really is
extending credit, and confirm the number with the person rather than assuming.

An `opening_balance` is recorded as the account's first entry, not as a field —
so the balance is the ledger's sum from the very first row.

**The unit, the unit type and the owner cannot be changed afterwards.** Each of
them decides what may be posted and to whom; a wrong account is closed and a
right one opened.

## Every Movement Has A Door

No entry is typed by hand. The ledger has no write of its own
(`/billing-account-entries` is read-only); every row is written by the act
that causes it, and carries that act:

| What happened | The act that writes the row | Reason it lands under |
|---|---|---|
| A customer paid in, we refunded out, an account settled an invoice | `POST /payments/{id}/apply` (below) | `deposit` / `refund` / `charge` |
| The account was opened with a balance | `opening_balance` on `POST /billing-accounts` | `initial` |
| A points batch lapsed | `POST /billing-accounts/{id}/expire` (below) | `expired` |
| Points spent for a discount on a sales order | `POST /sales-orders/{id}/redeem-points` (below) | `redeemed` |
| Points from such a redemption given back | `POST /sales-orders/{id}/restore-points` (below) | `redemption_reversed` |
| Points earned or redeemed, a balance adjusted, a transfer between accounts, anything else | an **account document** the tenant defined, posted once: `POST /business-objects/{id}/post-entries` | the document type's own reason |

A movement you cannot place in this table is a question for the person —
what happened, and which door is it? — never a row to invent.

## Account Documents: The Tenant's Own Doors

An account document is a business object whose type definition carries an
`account_effect` — the ledger reason its lines post under (a word from
`GET /type-options?family=billing_account_entry_reason` that is not one of
the reserved doors above) and the state in which posting is allowed, the
tenant's approval in their own words:

```json
POST /object-type-definitions
{"object_type": "points_grant", "title": "points grant document",
 "state_machine": {"initial": "draft", "states": ["draft", "approved", "rejected"],
                   "transitions": {"draft": ["approved", "rejected"], "approved": [], "rejected": []},
                   "account_effect": {"reason": "earned", "state": "approved"}}}
```

Filing and posting one, in that order:

1. `POST /business-objects` `{object_type, title, status, payload: {lines:
   [{billing_account_id, amount, expires_at?, description?}], …}}` — lines
   are SIGNED and may name several accounts: a points grant document is plus lines, a
   points redemption document minus lines pointing at the order they paid, a transfer document one
   minus line and one plus line, a balance adjustment document either. Whatever else the
   tenant's schema asks for (the order, the rule applied, who asked) goes
   in the payload beside them — it is what makes the balance explainable a
   year later.
2. Walk it to the state the definition posts from (`PATCH
   /business-objects/{id}` `{"status": …}`). Creating the document straight
   in that state takes `business_object.advance` for its type, the grant the
   walk itself needs.
3. `POST /business-objects/{id}/post-entries` — **once**. The server posts
   every line under the type's reason with the document as provenance
   (`entity_type: "business_object"`), judges each account's floor and
   status as the settlement path does (a breach refuses the whole
   document — never half-posted), needs `billing_account.post` for each
   account's unit type, stamps `payload.entries_posted_at`, and answers a
   second call with a 409. A wrong posting is a counter-document, never an
   edit — and editing a posted document moves nothing.

`expires_at` only means something on a points account (422 otherwise);
amounts carry at most two decimals. **Read the type definitions once**
(`GET /object-type-definitions?entity_kind=business_object`) to learn which
documents this workspace has; a workspace that has none yet needs the
admin to write one sentence — say so rather than looking for another door.

## Prepayments and charge accounts (money accounts)

Two kinds of money meet on one account, and the table is worth keeping straight
when you explain it to a person — it is the thing most easily said backwards:

| account owner | `balance` is | `credit_limit` is | deposits arrive as |
|---|---|---|---|
| a customer | THEIR money with US | credit WE extend THEM | their **inbound** payment |
| a vendor | OUR money with THEM | credit THEY extend US | our **outbound** payment |

A prepayment is a payment applied to the account, not an entry you write by
hand — that way the payment is marked as used and the account's ledger records
it in the same breath:

```json
POST /payments/{payment_id}/apply
{"lines": [{"applied_to_type": "billing_account", "applied_to_id": "account-id",
            "amount_applied": 100000.0}]}
```

The payment's counterparty must BE the account's owner; a mismatch is a 409,
not a warning.

**Charging occupies credit.** A sales or purchase order, or an invoice, charged to the
account (`billing_account_id` on the document) OCCUPIES its credit from that
moment. "How much is still available" is the detail's `available_amount`:

```text
available = balance + credit_limit − exposure_amount
```

`GET /billing-accounts/{id}/detail` reports all three plus `charged_orders` and
`charged_invoices` — every document still drawing on the account, with its
occupied amount. That list is your first read before charging anything new, and
your sweep target for forgotten releases (see the flow skills).

**Settling by transfer.** Settling a charged invoice from the account's own money is ONE
atomic call on the deposit payment — the negative line releases the account
(ledger `reason: charge`), the positive line settles the invoice:

```json
POST /payments/{deposit_payment_id}/apply
{"lines": [
  {"applied_to_type": "billing_account", "applied_to_id": "account-id", "amount_applied": -100.0},
  {"applied_to_type": "invoice", "applied_to_id": "invoice-id", "amount_applied": 100.0}
]}
```

Which deposit funds which invoice (FIFO or named) is the workspace's rule —
suggest FIFO when nobody states one, and say which payments you drew from.
A credit-carried invoice needs no transfer at all: the customer's later payment
applies directly to the invoice, and available recovers by itself.

Refunding money back out of the relationship is a counter-direction payment
applied to the account (ledger `reason: refund`) — a different fact from a
transfer, and the statement reads differently because of it.

**Release on cancellation.** Line removals, negative adjustments and document
deletion hand credit back automatically. An order *cancelled but kept on file*
does not: clear its `billing_account_id` — that PATCH is the release, it is
never refused, and forgetting it is what the 30-day advisory in the integrity
audit exists to catch.

## Points: earning, redeeming, expiring

**How many points a purchase earns, and what they are worth, are NOT in this
skill and NOT in the server.** Read them from the workspace's own words — its
membership rules are a `policy`:

```text
GET /business-rules?kind=policy&in_force_on=<today>&keyword=points
```

…or whatever category that workspace filed its membership rules under. If nothing states a
rate, ask — do not invent one.

**Redeeming on an order is two facts, written in one act — never one
conversion.** "500 points for ¥5 off":

```text
POST /sales-orders/{id}/redeem-points
{"billing_account_id": "<the customer's points account>", "points": 500, "discount_amount": 5}
```

writes a `redeemed` entry of -500 and a `points` discount of -5 on the order
that names it (`billing_account_entry_id`), together or not at all. You
supply both numbers from the workspace's rate; the server will not turn 500
points into ¥5 — that rate is a business rule, and a record layer that
quietly applied one would be inventing policy. The order must still be
editable, the points must be there (the floor is 0), and the discount may
not take the order below zero. Whose points may pay for an order — the
customer's own, a family's, a company pool — is the workspace's rule: read it,
and if nothing says, use the order's customer's own account.
Points are spent when the order is placed, so they cannot pay two open
orders. Send an `Idempotency-Key`: a retried redemption must not spend
twice.

- **Billing it**: on the sales invoice the discount is a line typed `points`
  naming the same `billing_account_entry_id`, amount -5. It moves no
  points, and the order's discount is billed at most once (a credit note
  line gives it back).
- **The discount changes only with its points**: editing or deleting it as
  an ordinary adjustment is refused. To change it, take it off and redeem
  again.
- **Giving points back**: `POST /sales-orders/{id}/restore-points`.
  - The order is still being edited and the customer changes their mind:
    `{"remove_discount": true}` — the discount comes off and, by default,
    every outstanding point returns with it. If the workspace's rule forfeits
    some, send `points` (0 for none) and say which rule you applied; the
    audit will then name those points as spent with no discount standing.
  - The order was cancelled: `{}` returns everything outstanding; the
    discount stays on the cancelled order as history.
  - A partial return after billing: `{"points": 200}` — how many is the
    workspace's rule (pro rata, or none); say which you applied. The money
    goes back on the credit note.
  - Returned points are a fresh batch: set `expires_at` by the workspace's
    rule (the original batch's date, or a new window), or leave it unset.
  - Never more than was spent: the server refuses the excess. Name the
    redemption with `entry_id` when the order carries more than one
    (`GET /sales-orders/{id}/points-redemptions` lists them with what is
    outstanding).
- A revised order carries its points discount, still naming the same
  redemption.
- Whether a cancelled order's points come back is the workspace's call, and
  yours to write; the integrity audit lists points spent where no discount
  stands and nothing was given back.

Points spent on something other than an order (a gift, a voucher) still go
through an account document whose type posts `redeemed`.

**The expiry sweep**:

```text
GET /billing-accounts/{account_id}/expiring?before=2026-12-31T00:00:00Z
```

Returns the earn batches past that date that nothing has expired yet. Then, for
each batch you decide is actually spent, write the expiry through the sweep's
own door:

```json
POST /billing-accounts/{account_id}/expire
{"lines": [{"entry_id": "<the earn entry id>", "amount": 300.0,
            "description": "2025 batch; 50 were redeemed FIFO, 250 lapse"}]}
```

The server holds the sweep to its facts — the batch is this account's,
carried an expiry, has not been expired yet (409 otherwise), and the amount
is at most the batch — and writes the `expired` row pointing at the batch.
**That pointer is what makes the sweep safe to re-run**: the next pass sees
the batch as handled. There is no other way to write an `expired` row.

`expiring_amount` is the sum of those batches, **not** the amount to expire.
How much of a batch survived redemption depends on whether the workspace draws
points FIFO, LIFO or from a pool; the server does not track which batch a
redemption came from, and that basis lives in that policy. Say which
rule you applied when you report.

## Validate Before Writing

- Owner must exist here; exactly one of the three (422 names the rule).
- A points unit must be an active option; a currency unit is a 3-letter code.
- Breaching the floor is a 409 that names what IS available — read it, do not
  retry the same numbers.
- A `frozen` or `closed` account refuses every movement, including settlement.
  Freezing is deliberate; ask before reactivating.
- A credit limit may be lowered below what is drawn: that is the owner's call.
  The account then takes no new charge but can still be paid down, and it
  shows in `GET /billing-accounts?over_limit=true`. Say so before you write it.
- An account still holding a balance cannot be deleted.

## What This Skill Never Does

- Convert points into money, or money into points.
- Decide earning rates, redemption rates, tiers or the expiry basis.
- Set a balance directly, type a ledger entry, or edit/delete one. There is
  no direct write; every row is a payment, the sweep, the opening balance
  or an account document posted once.
- Apply a payment to a points account (409 — and rightly).
- Change an account's unit, unit type or owner.
- Reactivate a frozen account without being asked to.

## Reference

- [references/api.md](references/api.md): every endpoint, the entry contract,
  and the guards with the exact conditions that raise them.

Chinese request aliases and original example wording are available in
[locale examples](locales/zh-CN/examples.json); preserve user-provided names and text.
