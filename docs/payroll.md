# Payroll records and payslip calculations {#payroll-the-payslip-is-an-invoice-and-the-server-computes-nothing}

A payslip uses an invoice with `direction=payroll`. The agent prepares the calculation from dated terms and approved sources. ORYH validates the lines, derives totals and tracks settlement.

## Retrieve the applicable standards {#the-server-computes-nothing}

1. Read the employee's pay terms for the period. Identify the relevant jurisdiction and any changes during the period.
2. Retrieve the workspace's current company rules and dated external standards, for example `GET /business-rules?kind=policy&category=external_standard&in_force_on=2026-07-15`.
3. Verify the source, publisher, code, version and effective range. If a standard is missing, stale or disputed, pause and ask HR to verify and publish the applicable source. Never infer a rate from model memory.
4. Record the basis, rate, arithmetic and version in the line's `notes` where applicable. A payslip line must cite `pay_history_id` or explain the calculation in `notes`. Omit zero deductions and explain them in the remarks when useful.

The server does not select statutory rates. A valid payload alone cannot establish that the applicable policy was used. See [business rule versions](business-rules.md).

## `pay_histories`: every term of one person's pay

OFBiz's `PayHistory` is a salary with a date range. This one is widened: a row
states **one component** of one person's pay over one range.

| component | shape | example |
|---|---|---|
| `base_salary` | `amount` + `period_type` | 15000 a month |
| `allowance` | `amount` | travel allowance 500/month |
| `commission` | `rate` + `basis` | 3% of collections |
| `bonus` | `formula` | two months' salary on target |
| `overtime_rate` | `amount` or `formula` | 1.5× on ordinary days |

Three shapes, because compensation terms genuinely come in three: a scalar, a
proportion of something, and everything else. `formula` is free text and **the
server never parses it** — it is there for the agent to read, exactly as a
workflow definition is. At least one shape must be stated; a `rate` without a
`basis` is refused, because a proportion with nothing to apply it to is half a
rule.

### Personal terms and company rules {#why-these-terms-live-here-rather-than-in-a-business-object}

Keep an individual's commission rate or salary in `pay_histories`. The employee can read their own terms. Reading another employee's terms requires `payroll.read`. Custom objects have their own visibility rules and lack these payroll-specific protections. Keep shared compensation policies and dated external standards in `business_rules`.

### A pay revision is not editing a number

`POST /pay-histories` from a new date closes the previous record for **that
component** the day before and opens the new one, in a single transaction. As
two calls they would eventually drift, and a compensation history with a hole in
it cannot explain a payslip.

Components are closed independently, which is the whole reason `component` is in
the unique key and in the supersede query. Superseding by employee alone would
have ended somebody's commission arrangement every time they got a pay rise, and
nobody would have noticed until the quarter closed.

A record a payslip has cited is frozen (409). Moving it would change what an
issued document says without touching that document.

## The payslip

A payslip is an `Invoice` with `direction = 'payroll'`, one `InvoiceItem` per
earning or deduction, **earnings positive, deductions negative**.

### Payroll as an invoice direction {#why-direction-gained-a-third-value}

An employee is the payroll counterparty. The document reuses the invoice approval and settlement model while applying additional line, period and visibility checks.

### What the payslip refuses

| refused | why |
|---|---|
| a second payslip for the same person and `period_start` | double payment is the most expensive mistake here and the least likely to be noticed — so it is a partial unique index, not an agent's care |
| `total_amount` | net pay IS the sum of the lines; a second opinion about what somebody earns can only be wrong |
| a deduction written positive | `payroll_iit` as `+389.4` hands the person nearly twice what they are owed, and nothing downstream would object |
| a line with neither `pay_history_id` nor `notes` | the rates are not stored here, so this line is the only record of the calculation |
| a customer, a vendor, or either order link | a payslip bills nobody and fulfils no order |
| a `pay_history_id` belonging to someone else | that is a different person's salary on this person's payslip |
| a signed line of `0.00` | a line that moves nothing is not a movement — a month with no income tax has no tax line, and the reason belongs in `remarks` |

### The item vocabulary carries a sign

`type_options` gained a nullable `sign` column, and `payroll_item_type` is the
one family that uses it. The shipped catalog maps OFBiz's `PAYROL_*` ids onto
this repository's lowercase naming:

| name | sign | OFBiz |
|---|---|---|
| `payroll_salary` | + | `PAYROL_SALARY` |
| `payroll_hourly_rate` | + | `PAYROL_HRLY_RATE` |
| `payroll_bonus` | + | `PAYROL_BONUS` |
| `payroll_commission` | + | `PAYROL_COMMISSION` |
| `payroll_allowance` | + | `CN_PAYROL_ALLOWANCE` |
| `payroll_iit` | − | `CN_PAYROL_IIT` |
| `payroll_pension_ee` | − | `CN_PAYROL_PENSION_EE` |
| `payroll_medical_ee` | − | `CN_PAYROL_MEDICAL_EE` |
| `payroll_unemploy_ee` | − | `CN_PAYROL_UNEMPLOY_EE` |
| `payroll_housing_ee` | − | `CN_PAYROL_HOUSING_EE` |
| `payroll_other_deduction` | − | — |

A tenant may add its own; an entry in this family without a `sign` is refused on
use, because an unsigned payslip line is exactly the ambiguity the family exists
to remove.

Which vocabulary an invoice line validates against depends on the invoice's
direction — `payroll_item_type` for a payslip, `invoice_item_type` for
everything else. That is the same move billing accounts make when validating
`unit` against one of two families by `unit_type`.

## What the payslip does not carry

The payslip covers employee earnings and deductions. Employer contributions belong in the company's own expense records, with their source and payment evidence. A payslip alone cannot establish total employment cost.

## Paying it out

One outbound payment per person, all sharing a `reference_no` as the bank batch
number. That is the whole of a payroll batch — no `PaymentGroup` object, no new schema.
Each payout is applied to that person's payslip through the ordinary settlement
endpoint, so `outstanding_amount`, the reversal-by-counter-entry rule and the
over-application guard all work unchanged.

## Payroll visibility and authority {#confidentiality-the-first-gated-read}

| Task | Grant |
|---|---|
| Read one's own payslip | Linked employee using `oryh-payslip` |
| Read another person's pay or review a batch | `payroll.read` |
| Set personal pay terms | `payroll.manage` |
| Create payroll invoices | `invoice.manage:payroll` |
| Create and submit payment | `payment.record` |
| Advance payment status | `payment.advance` |
| Apply a payment to its payslip | `payment.apply` |

Payroll visibility also affects invoice lists, payment applications and counts. A money handler may see an unsettled payment naming an employee. Once applied to another person's payslip, additional payroll visibility is required. Approval of a payment and inspection of the salary breakdown are separate responsibilities.

A workspace's tenant service key can read sensitive records. Keep it private, use a user-bound credential for ordinary work and check the exact grants of automated actors. See [capabilities and skills](capabilities-skills-api.md).

## What the integrity audit asserts

Every invariant above is restated over the whole database in
`scripts/data_integrity_audit.py`, because the write path only guards what goes
through it:

- no two terms of the same component in force at once, and none ending before it starts
- every term states an amount, a rate with its basis, or a formula
- one payslip per person per period; every payslip names its person and its period
- no payslip declares a total of its own, and none is empty
- every line moves the way its type's sign says, falling back to the shipped
  catalog for a tenant that never customized the family
- every line shows its working
- a salary line cites only that person's own record
- nobody is paid a negative net

## Mapping to OFBiz

| OFBiz | here |
|---|---|
| `PayHistory` | `pay_histories`, widened from the salary to every per-person term |
| `Invoice(invoiceTypeId = PAYROL_INVOICE)` | `invoices.direction = 'payroll'` |
| `InvoiceItem(invoiceItemTypeId = PAYROL_*)` | `invoice_items.invoice_item_type`, family `payroll_item_type` |
| `PayGrade` / `SalaryStep` | not modelled — HR master data; use a tenant business object |
| `PaymentGroup` | a shared `reference_no` |
