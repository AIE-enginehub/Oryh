<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-treasury: API contract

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
| `keyword` | query | string | no |  |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `status` | query | string | no |  |

## DELETE /fin-accounts/{account_id} — Delete Fin Account

## DELETE /payments/{payment_id} — Delete Payment

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /type-options/{type_option_id} — Archive Type Option

## GET /employees — List Employees
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `hire_date_from` | query | date | no | rows whose hire_date is on or after this |
| `hire_date_thru` | query | date | no | rows whose hire_date is on or before this |

## GET /employees/{employee_id} — Get Employee

## GET /fin-account-transactions — List Fin Account Transactions
Shared query: `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `fin_account_id`, `trans_type`, `payment_id`, `reference_no`, `entity_id`, `entity_type`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `unlinked` | query | boolean | no |  |
| `include_archived_accounts` | query | boolean | no |  |
| `date_from` | query | date | no |  |
| `date_to` | query | date | no |  |

## GET /fin-accounts — List Fin Accounts
Shared query: `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `account_type`, `currency`

## GET /fin-accounts/{account_id} — Get Fin Account

## GET /payments — List Payments
Shared query: `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `direction`, `customer_id`, `vendor_id`, `payee_employee_id`, `employee_id`, `payment_no`, `reference_no`, `attachment_id`, `contract_id`, `currency`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `payment_date_from` | query | date | no |  |
| `payment_date_thru` | query | date | no |  |
| `unapplied` | query | boolean | no |  |
| `without_open_todo` | query | boolean | no |  |
| `include_deleted` | query | boolean | no |  |
| `paid_at_from` | query | date-time | no | rows whose paid_at is at or after this |
| `paid_at_thru` | query | date-time | no | rows whose paid_at is at or before this |
| `submitted_at_from` | query | date-time | no | rows whose submitted_at is at or after this |
| `submitted_at_thru` | query | date-time | no | rows whose submitted_at is at or before this |

## GET /payments/{payment_id} — Get Payment

## GET /payments/{payment_id}/attachments/{attachment_id}/content — Get Payment Attachment

## GET /payments/{payment_id}/detail — Get Payment Detail

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `include_deleted` | query | boolean | no |  |

## GET /todos — List Todos
Shared query: `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `employee_id`, `entity_type`, `entity_id`, `include`, `todo_type`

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

## PATCH /fin-account-transactions/{trans_id} — Link Fin Account Trans

Body:

| field | type | | notes |
|---|---|---|---|
| `entity_id` | string | optional |  |
| `entity_type` | string (≤50 chars) | optional |  |
| `payment_id` | string | optional |  |
| `payment_reference_no` | string (≤100 chars) | optional |  |

## PATCH /fin-accounts/{account_id} — Update Fin Account

Body:

| field | type | | notes |
|---|---|---|---|
| `account_number` | string (≤64 chars) | optional |  |
| `account_type` | string (≤50 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `institution` | string (≤200 chars) | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |

## PATCH /payments/{payment_id} — Update Payment

Body:

| field | type | | notes |
|---|---|---|---|
| `amount` | number (≤9999999999.99) | optional |  |
| `attachment_id` | string | optional |  |
| `bank_account` | string (≤200 chars) | optional |  |
| `contract_id` | string | optional |  |
| `counterparty_account` | string (≤200 chars) | optional |  |
| `counterparty_name_snapshot` | string (≤200 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `payee_employee_id` | string | optional |  |
| `payment_date` | date | optional |  |
| `payment_method` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `reference_no` | string (≤100 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `status` | string (≤30 chars) | optional |  |
| `vendor_id` | string | optional |  |

## PATCH /todos/{todo_id} — Update Todo

Body:

| field | type | | notes |
|---|---|---|---|
| `completed_by` | string (≤100 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `due_at` | date-time | optional |  |
| `status` | `open` | `completed` | `cancelled` | optional |  |
| `title` | string (≤200 chars) | optional |  |

## PATCH /type-options/{type_option_id} — Update Type Option

Body:

| field | type | | notes |
|---|---|---|---|
| `description` | string (≤2000 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /fin-account-transactions — Create Fin Account Trans

Body:

| field | type | | notes |
|---|---|---|---|
| `amount` | number (≥-9999999999.99, ≤9999999999.99) | required |  |
| `fin_account_id` | string | required |  |
| `counterparty` | string (≤200 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `entity_id` | string | optional |  |
| `entity_type` | string (≤50 chars) | optional |  |
| `fee_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `gross_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `payment_id` | string | optional |  |
| `reference_no` | string (≤128 chars) | optional |  |
| `trans_date` | date | optional |  |
| `trans_type` | `adjustment` | `deposit` | `fee` | `interest` | `opening` | `refund` | `transfer_in` | `transfer_out` | `withdrawal` | optional |  |

## POST /fin-account-transactions/bulk — Bulk Import Fin Account Trans

Body:

| field | type | | notes |
|---|---|---|---|
| `fin_account_id` | string | required |  |
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `amount` | number (≥-9999999999.99, ≤9999999999.99) | required |  |
  | `counterparty` | string (≤200 chars) | optional |  |
  | `custom_fields` | object | optional |  |
  | `description` | string (≤2000 chars) | optional |  |
  | `fee_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
  | `gross_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
  | `reference_no` | string (≤128 chars) | optional |  |
  | `trans_date` | date | optional |  |
  | `trans_type` | `adjustment` | `deposit` | `fee` | `interest` | `opening` | `refund` | `transfer_in` | `transfer_out` | `withdrawal` | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |

## POST /fin-accounts — Create Fin Account

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤200 chars) | required |  |
| `account_number` | string (≤64 chars) | optional |  |
| `account_type` | string (≤50 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `institution` | string (≤200 chars) | optional |  |
| `opening_balance` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `opening_date` | date | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |

## POST /payments — Create Payment

Body:

| field | type | | notes |
|---|---|---|---|
| `amount` | number (≤9999999999.99) | required |  |
| `direction` | `inbound` | `outbound` | required |  |
| `attachment_id` | string | optional |  |
| `bank_account` | string (≤200 chars) | optional |  |
| `contract_id` | string | optional |  |
| `counterparty_account` | string (≤200 chars) | optional |  |
| `counterparty_name_snapshot` | string (≤200 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `employee_id` | string | optional |  |
| `payee_employee_id` | string | optional |  |
| `payment_date` | date | optional |  |
| `payment_method` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `payment_no` | string (≤64 chars) | optional |  |
| `reference_no` | string (≤100 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string (≤30 chars) | optional |  |
| `vendor_id` | string | optional |  |

## POST /payments/bulk — Bulk Import Payments

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `amount` | number (≤9999999999.99) | required |  |
  | `direction` | `inbound` | `outbound` | required |  |
  | `payment_no` | string (≤64 chars) | required |  |
  | `bank_account` | string (≤200 chars) | optional |  |
  | `counterparty_account` | string (≤200 chars) | optional |  |
  | `counterparty_name_snapshot` | string (≤200 chars) | optional |  |
  | `currency` | string (≤3 chars) | optional |  |
  | `custom_fields` | object | optional |  |
  | `customer_code` | string (≤64 chars) | optional |  |
  | `customer_id` | string | optional |  |
  | `employee_code` | string (≤64 chars) | optional |  |
  | `employee_id` | string | optional |  |
  | `payee_employee_code` | string (≤64 chars) | optional |  |
  | `payee_employee_id` | string | optional |  |
  | `payment_date` | date | optional |  |
  | `payment_method` | string (≤30 chars) | optional |  |
  | `reference_no` | string (≤100 chars) | optional |  |
  | `remarks` | string (≤2000 chars) | optional |  |
  | `status` | string (≤30 chars) | optional |  |
  | `vendor_code` | string (≤64 chars) | optional |  |
  | `vendor_id` | string | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |
| `on_existing` | `update` | `skip` | optional |  |
| `on_missing_reference` | `error` | `snapshot` | optional |  |

## POST /payments/{payment_id}/apply — Apply Payment

Body:

| field | type | | notes |
|---|---|---|---|
| `lines` | array of objects (fields below) | required |  |
| ↳ each `lines[]` item: | | | |
  | `amount_applied` | number (≥-9999999999.99, ≤9999999999.99) | required |  |
  | `applied_to_id` | string | required |  |
  | `applied_to_type` | `invoice` | `expense_claim` | `billing_account` | `payment` | `sales_order` | required |  |
  | `exchange_rate` | number | optional |  |
  | `exchange_rate_id` | string | optional |  |
  | `invoice_item_id` | string | optional |  |
  | `note` | string (≤500 chars) | optional |  |
  | `target_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `idempotency_key` | string (≤64 chars) | optional |  |

## POST /payments/{payment_id}/restore — Restore Payment

## POST /payments/{payment_id}/submit — Submit Payment

## POST /type-options — Create Type Option

Body:

| field | type | | notes |
|---|---|---|---|
| `family` | string | required |  |
| `name` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
| `description` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
