# Customers in retail and B2B {#customers-one-table-for-retail-and-b2b-and-why-not-party}

Use the built-in customer collection for individuals and organizations. Follow one `customer_id` through quotation, order, invoice and settlement. Keep campaign attribution on leads and opportunities. See [customer balances](billing-accounts.md) for credit, prepayments and points.

## Why one table

The test is the one `Invoice` passes and the orders fail.

`PurchaseOrder` and `SalesOrder` are separate entities where OFBiz shares one
`OrderHeader`, because their counterparty, direction and closure all differ.
`Invoice` is one entity carrying both directions, because its closure mechanic
is identical on both sides and splitting would have duplicated the settlement
machinery — the expensive half.

Customers fail the splitting test the same way an invoice does. A member and a
hospital go through identical machinery end to end:

| | Retail member | B2B customer |
|---|---|---|
| quotation → order → invoice | same | same |
| `applied_amount` settlement | same | same |
| aging, outstanding | same | same |
| standing balance | `billing_accounts`, `unit_type: points` | `billing_accounts`, `unit_type: currency` |
| exactly-one-counterparty guard | same | same |

What genuinely differs is the FILE — a member has a phone and no tax id, a
hospital has a tax id, invoicing details and a procurement contact — and a
file's differences are
what nullable columns and `metadata_jsonb` are for.

Splitting would have cost more than the duplication. `customer_id` appears on
six tables, and the exactly-one-counterparty CHECK on `payments`,
`invoices` and `billing_accounts` would have gone from three branches to four.
That is the real hazard: **a fourth counterparty type is how a Party layer
arrives by the back door**, without anyone deciding to build one.

## Two axes, deliberately different in kind

```
customer_kind   person | company        closed   column + CHECK
customer_type   retail | wholesale | …  open     type_options vocabulary
```

`customer_kind` is OFBiz's Person/PartyGroup distinction with the Party table
not built. It is a constrained column and not vocabulary because the
distinction is universal rather than the tenant's to extend — no workspace
should be able to add a third kind or archive one of the two. That closure buys
two things that outlive today: a constraint may branch on it later (a phone
unique per person is the obvious candidate, and a tenant-extensible vocabulary
could never support one), and if a Party layer is ever built this is exactly
the discriminator it needs, unchanged.

Leave `customer_kind` unset when the source does not establish whether the customer is a person or an organization. Preserve uncertainty on import instead of inferring the kind from a name or a phone number.

`customer_type` is the tenant's own segmentation (retail, wholesale, dealer,
e-commerce, government and public bodies, related parties),
so it is a `type_options` family like every other `*_type`. A workspace adds
a group buyer or a franchisee without waiting for a release.

**Neither field gates anything**, and that is load-bearing rather than an
omission. What a dealer may be sold at, whether a member prepays, who gets payment terms
— those are judgments, and judgments live in agents and workflow definitions.
The moment the server branches on `customer_type`, the tenant can no longer
extend it safely, which is the same argument that keeps `Invoice.direction` and
`BillingAccount.unit_type` OUT of the vocabulary and in a CHECK.

## Retail imports and deduplication {#retails-one-real-structural-difference}

Use a stable `customer_code` for bulk imports. Preserve the source member ID where possible and agree on a mapping before importing. The phone index supports lookup. Phone numbers can be shared by several members of a household.

When sources disagree, keep each source and external ID in `/customer-identities`. With `master_data.manage`, review the evidence, confidence and validity dates before linking them via `/customer-identity-links`. Use `GET /customer-identities/{identity_id}/resolved` to check the active links. Revoke an incorrect link through `POST /customer-identity-links/{link_id}/revoke` and check the result. The underlying identities remain available.

## Related parties and customer identity {#why-not-party-and-when-to-revisit}

Sales documents reference a customer, purchase documents a vendor, and personnel documents an employee. Keep those IDs distinct even if an organization both buys and sells. A shared phone number is insufficient evidence to merge records.

## Related records {#what-hangs-off-the-customer-today}

Use these related records when preparing a quotation or converting a lead.

- **The rolodex** — `customer_contacts`: the people at a B2B customer, one row
  each, one primary per customer (setting a new one demotes the old in the
  same write), phone unique per customer. Documents keep their free-text
  contact snapshot; the rolodex is what an agent consults when writing one.
- **Price agreements** — `customer_products`: the customer's own item code and
  agreed price per product, the sell-side mirror of `supplier_products`. One
  row per (product, customer); a lapsed agreement revives rather than forks.
- **The pipeline's bridge** — `POST /leads/{id}/convert` creates the customer
  from a lead, carries the lead's person into the rolodex, and optionally
  opens the opportunity, in one transaction. A salesperson's `crm.own` does
  not carry master-data authority; the promotion is what the bridge means.
