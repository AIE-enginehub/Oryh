# Capabilities, skills and the API {#capabilities-skills-and-the-api-how-they-relate}

A skill is operating guidance. Its `required_capability` filters distribution. Each API request still checks the credential, operation, scope and target. A person can receive a skill and encounter a 403 halfway through a task.

## The three layers

| Layer | Question | Example |
|---|---|---|
| Role and identity | Who is acting, with which grants? | The user holds `payroll.manage`. |
| Distribution | Does this active skill reach that person? | The eligible audience receives `oryh-payroll`. |
| API | Can that person complete this specific step? | Filing a payslip also needs `invoice.manage:payroll`. |

Creating and submitting a payment needs `payment.record`. Advancing it needs `payment.advance`. Settlement uses `payment.apply`. Hand a denied step to the authorized role. Do not swap credentials to finish it.

### Service identities {#the-one-principal-that-carries-grants-without-a-role}

A workspace's own tenant service credential can bypass ordinary role checks and reach sensitive records. Reserve it for trusted automation and recovery. The hosted flow agent is a distinct principal with fixed grants and attribution. Hosted routing skills are separate from the [self-hosted runner setup](manual/operations.md#run-the-flow-runner).

## Skill distribution in v2026.12.15.1 {#system-capability-api-skill-map}

These are the 39 [public skill manifests](https://github.com/AIE-enginehub/Oryh/tree/v2026.12.15.1/skills). Alternatives qualify independently. “None declared” still leaves authentication, audience and API checks in place. The bootstrap is available before login.

| Skill | Declared distribution requirement |
|---|---|
| `approval-notifier` | `todos.assign` |
| `oryh-access-admin` | `users.manage` |
| `oryh-approve` | `approval.record` |
| `oryh-billing-account` | `billing_account.post` |
| `oryh-budget` | `budget.manage` |
| `oryh-business-object` | `business_object.write` |
| `oryh-business-object-summary` | `business_object.summarize` |
| `oryh-business-rules` | `policy.manage` or `policy.publish` or `workflows.publish` |
| `oryh-campaign` | `campaign.manage` |
| `oryh-channel-order-import` | `order.submit_own` |
| `oryh-connect` | None declared |
| `oryh-contracts` | `contract.manage` |
| `oryh-crm` | `crm.own` |
| `oryh-data-migration` | `tenant.act_for_any_employee` |
| `oryh-expense-submit` | `expense.submit_own` |
| `oryh-financial-statements` | `ledger.read` |
| `oryh-help` | None declared |
| `oryh-inventory` | `inventory.manage` |
| `oryh-leave-submit` | `leave.submit_own` |
| `oryh-ledger` | `ledger.post` |
| `oryh-master-data` | `master_data.manage` |
| `oryh-my-work` | None declared |
| `oryh-order-submit` | `order.submit_own` |
| `oryh-payables` | `invoice.manage:purchase` |
| `oryh-payroll` | `payroll.manage` |
| `oryh-payslip` | None declared |
| `oryh-product-matching` | `order.submit_own` |
| `oryh-project` | `project.manage` |
| `oryh-purchase-order` | `purchase_order.manage` |
| `oryh-purchase-submit` | `purchase.submit_own` |
| `oryh-quotation-submit` | `quotation.submit_own` |
| `oryh-receivables` | `invoice.manage:sales` |
| `oryh-resource-booking` | `booking.own` |
| `oryh-shipping` | `shipment.manage` |
| `oryh-skill-author` | `skills.manage` |
| `oryh-skill-sync` | None declared |
| `oryh-timesheet-submit` | `timesheet.submit_own` |
| `oryh-treasury` | `fin_account.manage` |
| `oryh-workspace-setup` | `users.manage` |

## Operations that need a second check

| Operation under `/api/v1` | Authorization to verify |
|---|---|
| `GET /business-objects` | `business_object.read:<type>` or an applicable implied read. Creation and assignment can give narrower visibility. |
| `GET /inventory-items` | `inventory.read` or an implied read such as `shipment.manage`. Stock adjustments need `inventory.manage`. |
| `POST /shipments/{id}/post-stock` | `shipment.manage`, also included in `inventory.manage`. Check the posting timestamp before retrying. |
| `POST /purchase-orders/{id}/receive` | `purchase_order.manage`. Avoid double posting a freight record. |
| `POST /attachments` | Any of `expense.submit_own`, `purchase.submit_own`, `purchase_order.manage`, `quotation.submit_own`, `order.submit_own`, `invoice.manage` (any scope), `payment.record`, `policy.manage`, `master_data.manage` or `contract.manage` authorizes upload. To read an attachment, use the parent record’s attachment endpoint. Direct access through `GET /attachments/{id}/content` requires `users.manage`. |
| `POST /business-rules` and publication | `policy.manage` to draft a policy, `policy.publish` to publish, `workflows.publish` for the other three kinds |
| `POST /approval-records` | `approval.record` records a decision. Advancing a quotation separately needs `quotation.advance`. |
| `POST /journal-entries` and `POST /accounting-periods/close` | `ledger.post` and `period.close` respectively. Statements need `ledger.read`. |
| `GET /store-daily-reports` and related writes | `store_report.record` permits reading and recording reports. Users who can read all sales orders can also read reports. `order.submit_own` alone no longer grants write access. |

Personal documents can be visible through ownership, routing or the family's `read_all` capability. Shared records have family-specific rules. A summary skill works within that visibility. Read access to another person's payslip requires `payroll.read`.

## The `verb:scope` grammar

For a scopable verb, `business_object.write:site_survey` covers that type. The bare verb or `business_object.write:*` covers all types. An unscoped skill filter for this verb may accept a single scoped grant. The API still checks the requested type. A `:sales` invoice grant does not authorize purchase invoices.

## Authoring a skill

Use **Settings & automation → Skills**, the skills API or `scripts/import_skill.py`. Set the minimum capability, then choose the audience. Review the grants for every step, including lookups. Sync the local bundle and verify both a permitted and a restricted task under the intended identity.

## Where each piece lives

Review [permissions](../app/core/permissions.py), [distribution](../app/services/bundles.py) and [record visibility](../app/api/visibility.py). For a particular installation, consult its `/openapi.json` and active role settings.

## Related docs

[Daily use](manual/daily-use.md) · [Rules](business-rules.md) · [Payroll](payroll.md)
