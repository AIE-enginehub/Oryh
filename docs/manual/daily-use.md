# Daily use

Ask your agent to do a job, then use the record ID it returns to verify the result. This guide covers the 39 [skills in v2026.12.15.1](https://github.com/AIE-enginehub/Oryh/tree/v2026.12.15.1/skills). Your bundle depends on your role and the workspace audience for each skill. The server checks every operation separately.

## Everyone

| Ask for | Skill |
|---|---|
| "What do I need to do?" | `oryh-my-work` |
| "How does Oryh work?" / "what does this permission mean?" / "do I need admin for that?" | `oryh-help` |
| "Book meeting room B for Thursday" | `oryh-resource-booking` |
| "How much was I paid this month?" | `oryh-payslip` |
| "Connect me" / "my key stopped working" | `oryh-connect` |
| Keeping installed skills current | `oryh-skill-sync` |

`oryh-my-work` is the one worth teaching people first. It answers "what should
I do" from the server's own queues — what is waiting for their approval, what
they submitted that came back, what is due. Agents that support session-start
hooks run it at the beginning of a session, so the person is told rather than
having to ask.

## Filing your own documents

For interactive writes, expect a preview of the document, amounts, assumptions and intended state. Check the whole proposal before confirming. Read-only queries, explicitly calibrated exceptions and unattended workflows have different confirmation requirements.

| Document | Skill |
|---|---|
| Timesheet | `oryh-timesheet-submit` |
| Expense claim (reads the receipt) | `oryh-expense-submit` |
| Leave request, and the balance behind it | `oryh-leave-submit` |
| Purchase request | `oryh-purchase-submit` |
| Sales quotation | `oryh-quotation-submit` |
| Sales order | `oryh-order-submit` |
| Attribute leads and deals to a campaign, read what it produced | `oryh-crm` |
| Record a call or visit, schedule a meeting and log it when held, file a customer's email | `oryh-crm` |
| Keep places and sales territories, and see which territory covers a customer | `oryh-master-data` |
| Replace a confirmed order the warehouse cannot ship — the new draft names the cancelled one | `oryh-order-submit` |

The input is ordinary speech. "Monday to Wednesday on the Globex integration,
eight hours a day, Thursday I was in interviews" is a timesheet. The agent
turns it into fields and reads the result back — and reading it back is the
important half, because the structure is the agent's interpretation and only
the person can confirm it is what they meant.

If a required reference is missing, ask the owner to resolve it. A quotation can also preserve a prospect's supplied name as a snapshot. Never silently substitute a similar customer or product.

Whole-document timesheet and expense creates support `?validate_only=true` for a server check without saving. For paginated lists that return `meta.total`, use the same filters with `page=1&size=1` to count visible matches.

## Approving

| Ask for | Skill |
|---|---|
| Approve, reject or return one document | `oryh-approve` |
| Tell the participants something moved | `approval-notifier` |

`oryh-approve` records the approver's decision. A separate driver reads the approval flow and routes documents. The public release includes templates, while hosted routing skills are maintained separately. For unattended self-hosted routing, supply an authorized driver skill, an enabled subscription and the [Flow Runner](operations.md#run-the-flow-runner) with workspace and model credentials.

## Sales pipeline

| Ask for | Skill |
|---|---|
| Plan a trade fair, register attendees and review its results | `oryh-campaign` |
| Capture and advance leads, convert one into a customer and an opportunity; record who introduced a deal, who the end client is, and open the project once it is won | `oryh-crm` |
| Record orders from Tmall, JD or another platform — dedup by the platform number, translate listings through the product map, confirm the unmapped ones once | `oryh-order-submit` |
| Land a whole platform export as drafts — dedup, translate through the map, propose the likeliest product for the rest, and have the person confirm every proposal in one message before the drafts are created | `oryh-channel-order-import` |
| Resolve platform listings to catalog products by this workspace's own rules — the rules are the skill's calibration, the confirmed pairings are the map | `oryh-product-matching` |

## Procurement and stock

| Ask for | Skill |
|---|---|
| Place and maintain purchase orders, receive against them; hand an OEM factory the material advice from the bill of materials | `oryh-purchase-order` |
| File a contract's original and its key terms, then ask "what is the payment schedule on this one"; reference the upstream agreement a subcontract serves | `oryh-contracts` |
| Check stock, count or adjust it, record damage, reserve units and prepare picklists | `oryh-inventory` |
| Dispatch an order, receive a customer return or send a purchase return. Track the parcel and post its stock movement once | `oryh-shipping` |

Receive purchase orders through `oryh-purchase-order`. Never post an extra shipment for the same receipt.

## Projects and budgets

| Ask for | Skill |
|---|---|
| Set milestones, freeze a baseline and review delays and effort | `oryh-project` |
| Plan monthly amounts, post a reasoned change and compare commitments with actuals | `oryh-budget` |

## Finance

| Ask for | Skill |
|---|---|
| Bill a customer, register receipts, settle | `oryh-receivables` |
| Book what a supplier billed, check it against the PO, pay it | `oryh-payables` |
| Customer deposits and credit lines | `oryh-billing-account` |
| Where the money sits and moves — bank and platform accounts, statement import, bank charges as register facts, reconciliation of a line to a payment or to a whole payroll batch | `oryh-treasury` |
| Post or reverse a balanced journal entry and close a period with `period.close` | `oryh-ledger` |
| Read the income statement and balance sheet with `ledger.read` | `oryh-financial-statements` |

Settlement is a ledger, not a status field — an invoice is not "paid" because
somebody set it to paid, it is paid because payments were matched against it.
The reasoning is in [invoices, payments and
settlement](../receivables-payables.md) and [billing
accounts](../billing-accounts.md).

## HR and pay

| Ask for | Skill |
|---|---|
| Set or revise pay terms and prepare a payslip with the additional invoice grant | `oryh-payroll` |
| Read pay — your own, or a batch if you hold `payroll.read` | `oryh-payslip` |

Pay is the sharpest example of reads being permissions: `oryh-payslip` shows a
person their own payslip with no special grant, and shows a batch only to
someone the workspace deliberately named. See [payroll](../payroll.md).

## Administrators

| Ask for | Skill |
|---|---|
| "We just deployed — where do I start?" | `oryh-workspace-setup` |
| "Let Xie Ting place purchase orders" | `oryh-access-admin` |
| Write, publish, amend or repeal a company rule — a policy, an approval flow, a data rule, a linkage | `oryh-business-rules` |
| Load or maintain master data | `oryh-master-data` |
| Turn a process requirement into workspace configuration | `oryh-skill-author` |
| Bulk-import history from an old system | `oryh-data-migration` |
| Record or query any workspace-defined object | `oryh-business-object` |
| Summarise a set of them — "this week's site surveys" | `oryh-business-object-summary` |

## Changing how it behaves

| Request | Where to change it | When to check |
|---|---|---|
| “Show just titles and due dates.” | Calibrate `oryh-my-work`. | Refresh installed skills with `oryh-skill-sync`, then try a fresh session. Check distribution changes the same way. |
| “Pay approved claims directly.” | Review the expense `linkage` and `oryh-payables` calibration together. Stop on conflicting instructions. | The next decision reads the published rule for the relevant date and scope. Sync any changed skill separately. |
| “Add a review step to this custom record.” | Check the object type's lifecycle, allowed transitions and driver. | Test a new record and an existing one against the saved definition. |

A rule draft has no effect. Publishing a rule requires no skill download and creates no background job. The server still checks identity, permissions, transitions and accounting constraints. See [business rules](../business-rules.md).

## Next

[Administration](administration.md) — the console, screen by screen.
