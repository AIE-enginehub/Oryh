<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-payslip: API contract

Every endpoint this skill names, with the parameters the server actually
accepts. Paths are relative to the API root. Responses are `{data, meta}` and
lists page with `page`/`size` (see the conventions in this skill).
A `{name}` in a path is a required string id unless the endpoint lists it.
`Shared query:` names parameters defined once in the table below;
`Optional string query:` names optional string parameters with no notes;
`Body: Name` names a request body defined once under Shared request bodies.

## Shared query parameters

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `currency` | query | string | no |  |
| `employee_id` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `status` | query | string | no |  |

## GET /employees — List Employees
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `hire_date_from` | query | date | no | rows whose hire_date is on or after this |
| `hire_date_thru` | query | date | no | rows whose hire_date is on or before this |

## GET /employees/{employee_id} — Get Employee

## GET /employees/{employee_id}/pay-history — Get Employee Pay History
Optional string query: `component`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `in_force_on` | query | date | no |  |

## GET /employees/{employee_id}/todos — List Employee Todos
Shared query: `status`, `keyword`, `page`, `size`, `order_by`
Optional string query: `entity_type`, `entity_id`

## GET /invoices — List Invoices
Shared query: `employee_id`, `status`, `keyword`, `include_deleted`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`
Optional string query: `direction`, `customer_id`, `vendor_id`, `payee_employee_id`, `invoice_no`, `tax_invoice_number`, `sales_order_id`, `purchase_order_id`, `expense_claim_id`, `billing_account_id`, `invoice_kind`, `original_invoice_id`, `attachment_id`, `contract_id`, `invoice_type`, `project_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `period_start` | query | date | no |  |
| `outstanding` | query | boolean | no |  |
| `due_before` | query | date | no |  |
| `without_open_todo` | query | boolean | no |  |
| `due_date_from` | query | date | no | rows whose due_date is on or after this |
| `due_date_thru` | query | date | no | rows whose due_date is on or before this |
| `invoice_date_from` | query | date | no | rows whose invoice_date is on or after this |
| `invoice_date_thru` | query | date | no | rows whose invoice_date is on or before this |
| `issued_at_from` | query | date-time | no | rows whose issued_at is at or after this |
| `issued_at_thru` | query | date-time | no | rows whose issued_at is at or before this |
| `period_end_from` | query | date | no | rows whose period_end is on or after this |
| `period_end_thru` | query | date | no | rows whose period_end is on or before this |
| `period_start_from` | query | date | no | rows whose period_start is on or after this |
| `period_start_thru` | query | date | no | rows whose period_start is on or before this |
| `submitted_at_from` | query | date-time | no | rows whose submitted_at is at or after this |
| `submitted_at_thru` | query | date-time | no | rows whose submitted_at is at or before this |

## GET /invoices/{invoice_id} — Get Invoice

## GET /invoices/{invoice_id}/attachments/{attachment_id}/content — Get Invoice Attachment

## GET /invoices/{invoice_id}/detail — Get Invoice Detail
Shared query: `include_deleted`

## GET /invoices/{invoice_id}/offsets — List Invoice Offsets

## GET /object-directory — Get Object Directory

## GET /pay-histories — List Pay Histories
Shared query: `employee_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`
Optional string query: `component`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `in_force_on` | query | date | no |  |
| `effective_from_from` | query | date | no | rows whose effective_from is on or after this |
| `effective_from_thru` | query | date | no | rows whose effective_from is on or before this |
| `effective_thru_from` | query | date | no | rows whose effective_thru is on or after this |
| `effective_thru_thru` | query | date | no | rows whose effective_thru is on or before this |

## GET /pay-histories/{record_id} — Get Pay History

## GET /payment-applications — List Payment Applications
Shared query: `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `payment_id`, `applied_to_type`, `applied_to_id`, `invoice_item_id`

## GET /payments — List Payments
Shared query: `employee_id`, `status`, `keyword`, `include_deleted`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`
Optional string query: `direction`, `customer_id`, `vendor_id`, `payee_employee_id`, `payment_no`, `reference_no`, `attachment_id`, `contract_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `payment_date_from` | query | date | no |  |
| `payment_date_thru` | query | date | no |  |
| `unapplied` | query | boolean | no |  |
| `without_open_todo` | query | boolean | no |  |
| `paid_at_from` | query | date-time | no | rows whose paid_at is at or after this |
| `paid_at_thru` | query | date-time | no | rows whose paid_at is at or before this |
| `submitted_at_from` | query | date-time | no | rows whose submitted_at is at or after this |
| `submitted_at_thru` | query | date-time | no | rows whose submitted_at is at or before this |

## GET /payments/{payment_id} — Get Payment

## GET /payments/{payment_id}/attachments/{attachment_id}/content — Get Payment Attachment

## GET /payments/{payment_id}/detail — Get Payment Detail
Shared query: `include_deleted`

## GET /todos — List Todos
Shared query: `employee_id`, `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `entity_type`, `entity_id`, `include`, `todo_type`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `due_before` | query | date-time | no |  |
| `completed_at_from` | query | date-time | no | rows whose completed_at is at or after this |
| `completed_at_thru` | query | date-time | no | rows whose completed_at is at or before this |
| `due_at_from` | query | date-time | no | rows whose due_at is at or after this |
| `due_at_thru` | query | date-time | no | rows whose due_at is at or before this |

## GET /todos/{todo_id} — Get Todo

## GET /type-options — List Type Options
Shared query: `status`
Optional string query: `family`
