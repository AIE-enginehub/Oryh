<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-data-migration: API contract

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
| `billing_account_id` | query | string | no |  |
| `contract_id` | query | string | no |  |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `currency` | query | string | no |  |
| `customer_id` | query | string | no |  |
| `employee_id` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `page` | query | integer (≥1) | no |  |
| `project_id` | query | string | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `status` | query | string | no |  |
| `submitted_at_from` | query | date-time | no | rows whose submitted_at is at or after this |
| `submitted_at_thru` | query | date-time | no | rows whose submitted_at is at or before this |
| `validate_only` | query | boolean | no |  |
| `vendor_id` | query | string | no |  |
| `without_open_todo` | query | boolean | no |  |

## DELETE /customers/{customer_id} — Delete Customer

## DELETE /invoices/{invoice_id} — Delete Invoice

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /payments/{payment_id} — Delete Payment

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /products/{product_id} — Delete Product

## DELETE /purchase-orders/{po_id} — Delete Purchase Order

## DELETE /sales-orders/{order_id} — Delete Sales Order

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /sales-quotations/{quotation_id} — Delete Sales Quotation

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## GET /customers — List Customers
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `tax_id`, `phone`, `customer_kind`, `customer_type`, `geo_id`, `territory_id`, `owner_employee_id`

## GET /customers/{customer_id} — Get Customer

## GET /customers/{customer_id}/detail — Get Customer Detail

## GET /customers/{customer_id}/relations — List Customer Relations Of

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
Shared query: `customer_id`, `vendor_id`, `employee_id`, `billing_account_id`, `status`, `without_open_todo`, `keyword`, `include_deleted`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `submitted_at_from`, `submitted_at_thru`, `contract_id`, `currency`, `project_id`
Optional string query: `direction`, `payee_employee_id`, `invoice_no`, `tax_invoice_number`, `sales_order_id`, `purchase_order_id`, `expense_claim_id`, `invoice_kind`, `original_invoice_id`, `attachment_id`, `invoice_type`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `period_start` | query | date | no |  |
| `outstanding` | query | boolean | no |  |
| `due_before` | query | date | no |  |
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

## GET /invoices/{invoice_id} — Get Invoice

## GET /invoices/{invoice_id}/attachments/{attachment_id}/content — Get Invoice Attachment

## GET /invoices/{invoice_id}/detail — Get Invoice Detail
Shared query: `include_deleted`

## GET /invoices/{invoice_id}/offsets — List Invoice Offsets

## GET /payments — List Payments
Shared query: `customer_id`, `vendor_id`, `employee_id`, `status`, `without_open_todo`, `keyword`, `include_deleted`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `submitted_at_from`, `submitted_at_thru`, `contract_id`, `currency`
Optional string query: `direction`, `payee_employee_id`, `payment_no`, `reference_no`, `attachment_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `payment_date_from` | query | date | no |  |
| `payment_date_thru` | query | date | no |  |
| `unapplied` | query | boolean | no |  |
| `paid_at_from` | query | date-time | no | rows whose paid_at is at or after this |
| `paid_at_thru` | query | date-time | no | rows whose paid_at is at or before this |

## GET /payments/{payment_id} — Get Payment

## GET /payments/{payment_id}/attachments/{attachment_id}/content — Get Payment Attachment

## GET /payments/{payment_id}/detail — Get Payment Detail
Shared query: `include_deleted`

## GET /products — List Products
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`
Optional string query: `category_id`, `product_type`

## GET /products/{product_id} — Get Product

## GET /products/{product_id}/attachments/{attachment_id}/content — Get Product Attachment

## GET /purchase-orders — List Purchase Orders
Shared query: `vendor_id`, `billing_account_id`, `employee_id`, `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `contract_id`, `currency`, `project_id`
Optional string query: `po_number`, `order_kind`, `original_order_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_date_from` | query | date | no | rows whose order_date is on or after this |
| `order_date_thru` | query | date | no | rows whose order_date is on or before this |
| `promised_date_from` | query | date | no | rows whose promised_date is on or after this |
| `promised_date_thru` | query | date | no | rows whose promised_date is on or before this |

## GET /purchase-orders/{po_id} — Get Purchase Order

## GET /purchase-orders/{po_id}/attachments/{attachment_id}/content — Get Purchase Order Attachment

## GET /purchase-orders/{po_id}/detail — Get Purchase Order Detail

## GET /sales-orders — List Sales Orders
Shared query: `employee_id`, `customer_id`, `billing_account_id`, `status`, `include_deleted`, `without_open_todo`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `submitted_at_from`, `submitted_at_thru`, `contract_id`, `currency`, `project_id`
Optional string query: `store_id`, `quotation_id`, `order_no`, `order_kind`, `original_order_id`, `supersedes_order_id`, `opportunity_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_date_from` | query | date | no | rows whose order_date is on or after this |
| `order_date_thru` | query | date | no | rows whose order_date is on or before this |
| `promised_date_from` | query | date | no | rows whose promised_date is on or after this |
| `promised_date_thru` | query | date | no | rows whose promised_date is on or before this |
| `shipped_at_from` | query | date-time | no | rows whose shipped_at is at or after this |
| `shipped_at_thru` | query | date-time | no | rows whose shipped_at is at or before this |
| `signed_at_from` | query | date-time | no | rows whose signed_at is at or after this |
| `signed_at_thru` | query | date-time | no | rows whose signed_at is at or before this |

## GET /sales-orders/{order_id} — Get Sales Order
Shared query: `include_deleted`

## GET /sales-orders/{order_id}/attachments/{attachment_id}/content — Get Sales Order Attachment

## GET /sales-orders/{order_id}/detail — Get Sales Order Detail
Shared query: `include_deleted`

## GET /sales-orders/{order_id}/points-redemptions — List Points Redemptions

## GET /sales-quotations — List Sales Quotations
Shared query: `employee_id`, `customer_id`, `status`, `include_deleted`, `without_open_todo`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `submitted_at_from`, `submitted_at_thru`, `currency`, `project_id`
Optional string query: `opportunity_id`, `quote_number`, `revision_of_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `valid_before` | query | date | no |  |
| `closed_at_from` | query | date-time | no | rows whose closed_at is at or after this |
| `closed_at_thru` | query | date-time | no | rows whose closed_at is at or before this |
| `quote_date_from` | query | date | no | rows whose quote_date is on or after this |
| `quote_date_thru` | query | date | no | rows whose quote_date is on or before this |
| `sent_at_from` | query | date-time | no | rows whose sent_at is at or after this |
| `sent_at_thru` | query | date-time | no | rows whose sent_at is at or before this |
| `valid_until_from` | query | date | no | rows whose valid_until is on or after this |
| `valid_until_thru` | query | date | no | rows whose valid_until is on or before this |

## GET /sales-quotations/{quotation_id} — Get Sales Quotation
Shared query: `include_deleted`

## GET /sales-quotations/{quotation_id}/attachments/{attachment_id}/content — Get Sales Quotation Attachment

## GET /sales-quotations/{quotation_id}/detail — Get Sales Quotation Detail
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

## PATCH /customers/{customer_id} — Update Customer

Body:

| field | type | | notes |
|---|---|---|---|
| `address` | string (≤500 chars) | optional |  |
| `contact` | string (≤200 chars) | optional |  |
| `customer_code` | string (≤64 chars) | optional |  |
| `customer_kind` | `person` | `company` | optional |  |
| `customer_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `email` | string (≤320 chars) | optional |  |
| `geo_id` | string | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `owner_employee_id` | string | optional |  |
| `payment_terms` | string (≤500 chars) | optional |  |
| `phone` | string (≤50 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `tax_id` | string (≤64 chars) | optional |  |
| `territory_id` | string | optional |  |

## PATCH /employees/{employee_id} — Update Employee

Body:

| field | type | | notes |
|---|---|---|---|
| `cost_center_id` | string | optional |  |
| `email` | string (≤320 chars) | optional |  |
| `employee_code` | string (≤64 chars) | optional |  |
| `hire_date` | date | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `status` | `active` | `inactive` | optional |  |
| `timezone` | string (≤100 chars) | optional |  |

## PATCH /invoices/{invoice_id} — Update Invoice

Body:

| field | type | | notes |
|---|---|---|---|
| `attachment_id` | string | optional |  |
| `billing_account_id` | string | optional |  |
| `contract_id` | string | optional |  |
| `cost_center_id` | string | optional |  |
| `counterparty_name_snapshot` | string (≤200 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `due_date` | date | optional |  |
| `extracted_fields` | object | optional |  |
| `invoice_date` | date | optional |  |
| `invoice_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `payee_employee_id` | string | optional |  |
| `period_end` | date | optional |  |
| `period_start` | date | optional |  |
| `project_id` | string | optional |  |
| `purchase_order_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `sales_order_id` | string | optional |  |
| `status` | string (≤30 chars) | optional |  |
| `tax_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `tax_invoice_code` | string (≤32 chars) | optional |  |
| `tax_invoice_number` | string (≤64 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `total_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `vendor_id` | string | optional |  |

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

## PATCH /products/{product_id} — Update Product

Body:

| field | type | | notes |
|---|---|---|---|
| `brand` | string (≤100 chars) | optional |  |
| `category_id` | string | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `list_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `product_code` | string (≤64 chars) | optional |  |
| `product_type` | `finished_good` | `raw_material` | `semi_finished` | `service` | optional |  |
| `season` | string (≤50 chars) | optional |  |
| `series` | string (≤100 chars) | optional |  |
| `spec` | string (≤200 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `unit` | string (≤50 chars) | optional |  |

## PATCH /purchase-orders/{po_id} — Update Purchase Order

Body:

| field | type | | notes |
|---|---|---|---|
| `billing_account_id` | string | optional |  |
| `contract_id` | string | optional |  |
| `contract_no` | string (≤64 chars) | optional |  |
| `cost_center_id` | string | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `delivery_terms` | string (≤2000 chars) | optional |  |
| `order_date` | date | optional |  |
| `original_order_id` | string | optional |  |
| `payment_terms` | string (≤2000 chars) | optional |  |
| `project_id` | string | optional |  |
| `promised_date` | date | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `status` | string (≤30 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `total_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `vendor_id` | string | optional |  |
| `vendor_name_snapshot` | string (≤200 chars) | optional |  |

## PATCH /sales-orders/{order_id} — Update Sales Order

Body:

| field | type | | notes |
|---|---|---|---|
| `billing_account_id` | string | optional |  |
| `contact_name` | string (≤200 chars) | optional |  |
| `contact_phone` | string (≤50 chars) | optional |  |
| `contract_id` | string | optional |  |
| `contract_no` | string (≤64 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `customer_identity_id` | string | optional |  |
| `customer_name_snapshot` | string (≤200 chars) | optional |  |
| `delivery_terms` | string (≤2000 chars) | optional |  |
| `logistics_company` | string (≤100 chars) | optional |  |
| `logistics_tracking_no` | string (≤100 chars) | optional |  |
| `order_date` | date | optional |  |
| `original_order_id` | string | optional |  |
| `payment_terms` | string (≤2000 chars) | optional |  |
| `project_id` | string | optional |  |
| `promised_date` | date | optional |  |
| `quotation_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `ship_to_address` | string (≤500 chars) | optional |  |
| `shipped_at` | date-time | optional |  |
| `signed_at` | date-time | optional |  |
| `source_quote_number` | string (≤64 chars) | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string | optional |  |
| `store_id` | string | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `total_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |

## PATCH /sales-quotations/{quotation_id} — Update Sales Quotation

Body:

| field | type | | notes |
|---|---|---|---|
| `contact_email` | string (≤320 chars) | optional |  |
| `contact_name` | string (≤200 chars) | optional |  |
| `contact_phone` | string (≤50 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `customer_name_snapshot` | string (≤200 chars) | optional |  |
| `delivery_terms` | string (≤2000 chars) | optional |  |
| `opportunity_id` | string | optional |  |
| `outcome_note` | string (≤2000 chars) | optional |  |
| `payment_terms` | string (≤2000 chars) | optional |  |
| `project_id` | string | optional |  |
| `quote_date` | date | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `total_amount` | number (≥0.0, ≤9999999999.99) | optional |  |
| `valid_until` | date | optional |  |

## PATCH /todos/{todo_id} — Update Todo

Body:

| field | type | | notes |
|---|---|---|---|
| `completed_by` | string (≤100 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `due_at` | date-time | optional |  |
| `status` | `open` | `completed` | `cancelled` | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /customers — Create Customer

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤200 chars) | required |  |
| `address` | string (≤500 chars) | optional |  |
| `contact` | string (≤200 chars) | optional |  |
| `customer_code` | string (≤64 chars) | optional |  |
| `customer_kind` | `person` | `company` | optional |  |
| `customer_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `email` | string (≤320 chars) | optional |  |
| `geo_id` | string | optional |  |
| `metadata` | object | optional |  |
| `owner_employee_id` | string | optional |  |
| `payment_terms` | string (≤500 chars) | optional |  |
| `phone` | string (≤50 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `tax_id` | string (≤64 chars) | optional |  |
| `territory_id` | string | optional |  |

## POST /customers/bulk — Bulk Upsert Customers

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `customer_code` | string (≤64 chars) | required |  |
  | `name` | string (≤200 chars) | required |  |
  | `address` | string (≤500 chars) | optional |  |
  | `contact` | string (≤200 chars) | optional |  |
  | `customer_kind` | `person` | `company` | optional |  |
  | `customer_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
  | `email` | string (≤320 chars) | optional |  |
  | `geo_id` | string | optional |  |
  | `metadata` | object | optional |  |
  | `owner_employee_id` | string | optional |  |
  | `payment_terms` | string (≤500 chars) | optional |  |
  | `phone` | string (≤50 chars) | optional |  |
  | `status` | `active` | `archived` | optional |  |
  | `tax_id` | string (≤64 chars) | optional |  |
  | `territory_id` | string | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |

## POST /employees — Create Employee

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤200 chars) | required |  |
| `cost_center_id` | string | optional |  |
| `email` | string (≤320 chars) | optional |  |
| `employee_code` | string (≤64 chars) | optional |  |
| `hire_date` | date | optional |  |
| `metadata` | object | optional |  |
| `status` | `active` | `inactive` | optional |  |
| `timezone` | string (≤100 chars) | optional |  |

## POST /invoices — Create Invoice
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `direction` | `sales` | `purchase` | `payroll` | `reimbursement` | required |  |
| `employee_id` | string | required |  |
| `title` | string (≤200 chars) | required |  |
| `attachment_id` | string | optional |  |
| `billing_account_id` | string | optional |  |
| `contract_id` | string | optional |  |
| `cost_center_id` | string | optional |  |
| `counterparty_name_snapshot` | string (≤200 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `due_date` | date | optional |  |
| `extracted_fields` | object | optional |  |
| `invoice_date` | date | optional |  |
| `invoice_kind` | `invoice` | `credit_note` | `debit_note` | optional |  |
| `invoice_no` | string (≤64 chars) | optional |  |
| `invoice_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `items` | array of objects (fields below) | optional |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `billing_account_entry_id` | string | optional |  |
  | `budget_line_id` | string | optional |  |
  | `custom_fields` | object | optional |  |
  | `invoice_id` | string | optional |  |
  | `invoice_item_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
  | `line_no` | integer (≥1.0) | optional |  |
  | `notes` | string (≤2000 chars) | optional |  |
  | `original_invoice_item_id` | string | optional |  |
  | `pay_history_id` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string (≤200 chars) | optional |  |
  | `purchase_order_item_id` | string | optional |  |
  | `quantity` | number (≤9999999.99) | optional |  |
  | `sales_order_item_id` | string | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string (≤200 chars) | optional |  |
  | `tax_amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
  | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `original_invoice_id` | string | optional |  |
| `payee_employee_id` | string | optional |  |
| `period_end` | date | optional |  |
| `period_start` | date | optional |  |
| `project_id` | string | optional |  |
| `purchase_order_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `sales_order_id` | string | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string (≤30 chars) | optional |  |
| `tax_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `tax_invoice_code` | string (≤32 chars) | optional |  |
| `tax_invoice_number` | string (≤64 chars) | optional |  |
| `total_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `vendor_id` | string | optional |  |

## POST /invoices/bulk — Bulk Import Invoices

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `direction` | `sales` | `purchase` | `payroll` | `reimbursement` | required |  |
  | `invoice_no` | string (≤64 chars) | required |  |
  | `counterparty_name_snapshot` | string (≤200 chars) | optional |  |
  | `currency` | string (≤3 chars) | optional |  |
  | `custom_fields` | object | optional |  |
  | `customer_code` | string (≤64 chars) | optional |  |
  | `customer_id` | string | optional |  |
  | `due_date` | date | optional |  |
  | `employee_code` | string (≤64 chars) | optional |  |
  | `employee_id` | string | optional |  |
  | `invoice_date` | date | optional |  |
  | `invoice_type` | string (≤30 chars) | optional |  |
  | `items` | array of objects (fields below) | optional |  |
  | ↳ each `items[]` item: | | | |
    | `amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
    | `custom_fields` | object | optional |  |
    | `invoice_item_type` | string (≤30 chars) | optional |  |
    | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
    | `notes` | string (≤2000 chars) | optional |  |
    | `product_code` | string (≤64 chars) | optional |  |
    | `product_name_snapshot` | string (≤200 chars) | optional |  |
    | `quantity` | number (≤9999999.99) | optional |  |
    | `sku_code` | string (≤64 chars) | optional |  |
    | `spec` | string (≤200 chars) | optional |  |
    | `tax_amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
    | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
    | `unit` | string (≤50 chars) | optional |  |
    | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
  | `project_code` | string (≤64 chars) | optional |  |
  | `remarks` | string (≤2000 chars) | optional |  |
  | `status` | string (≤30 chars) | optional |  |
  | `tax_amount` | number (≥0.0, ≤9999999999.99) | optional |  |
  | `tax_invoice_code` | string (≤32 chars) | optional |  |
  | `tax_invoice_number` | string (≤64 chars) | optional |  |
  | `title` | string (≤200 chars) | optional |  |
  | `total_amount` | number (≥0.0, ≤9999999999.99) | optional |  |
  | `vendor_code` | string (≤64 chars) | optional |  |
  | `vendor_id` | string | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |
| `on_missing_reference` | `error` | `snapshot` | optional |  |

## POST /invoices/{credit_note_id}/offsets — Create Invoice Offset

Body:

| field | type | | notes |
|---|---|---|---|
| `amount` | number (≥-9999999999.99, ≤9999999999.99) | required |  |
| `invoice_id` | string | required |  |
| `note` | string (≤2000 chars) | optional |  |

## POST /invoices/{invoice_id}/restore — Restore Invoice

## POST /invoices/{invoice_id}/save — Save Invoice Lines
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `expected_revision` | string (≤64 chars) | required |  |
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number | optional |  |
  | `billing_account_entry_id` | string | optional |  |
  | `budget_line_id` | string | optional |  |
  | `custom_fields` | object | optional |  |
  | `id` | string | optional | a live row to keep; absent = a new row |
  | `invoice_id` | string | optional |  |
  | `invoice_item_type` | string | optional |  |
  | `line_no` | integer | optional |  |
  | `notes` | string | optional |  |
  | `original_invoice_item_id` | string | optional |  |
  | `pay_history_id` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string | optional |  |
  | `purchase_order_item_id` | string | optional |  |
  | `quantity` | number | optional |  |
  | `sales_order_item_id` | string | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string | optional |  |
  | `tax_amount` | number | optional |  |
  | `tax_rate` | number | optional |  |
  | `unit` | string | optional |  |
  | `unit_price` | number | optional |  |

## POST /invoices/{invoice_id}/submit — Submit Invoice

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

## POST /products — Create Product

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤200 chars) | required |  |
| `brand` | string (≤100 chars) | optional |  |
| `category_id` | string | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `list_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `metadata` | object | optional |  |
| `product_code` | string (≤64 chars) | optional |  |
| `product_type` | `finished_good` | `raw_material` | `semi_finished` | `service` | optional |  |
| `season` | string (≤50 chars) | optional |  |
| `series` | string (≤100 chars) | optional |  |
| `spec` | string (≤200 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `unit` | string (≤50 chars) | optional |  |

## POST /products/bulk — Bulk Upsert Products

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `name` | string (≤200 chars) | required |  |
  | `product_code` | string (≤64 chars) | required |  |
  | `brand` | string (≤100 chars) | optional |  |
  | `category_code` | string (≤64 chars) | optional |  |
  | `category_id` | string | optional |  |
  | `currency` | string (≤3 chars) | optional |  |
  | `list_price` | number (≥0.0, ≤9999999.99) | optional |  |
  | `metadata` | object | optional |  |
  | `prices` | array of objects (fields below) | optional |  |
  | ↳ each `prices[]` item: | | | |
    | `price` | number (≥0.0, ≤9999999.99) | required |  |
    | `price_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
    | `currency` | string (≤3 chars) | optional |  |
    | `tax_in_price` | boolean | optional |  |
    | `tax_percentage` | number (≥0.0, ≤100.0) | optional |  |
  | `product_type` | `finished_good` | `raw_material` | `semi_finished` | `service` | optional |  |
  | `season` | string (≤50 chars) | optional |  |
  | `series` | string (≤100 chars) | optional |  |
  | `spec` | string (≤200 chars) | optional |  |
  | `status` | `active` | `archived` | optional |  |
  | `suppliers` | array of objects (fields below) | optional |  |
  | ↳ each `suppliers[]` item: | | | |
    | `vendor_code` | string (≤64 chars) | required |  |
    | `currency` | string (≤3 chars) | optional |  |
    | `last_price` | number (≥0.0, ≤9999999.99) | optional |  |
    | `lead_time_days` | integer (≥0.0, ≤3650.0) | optional |  |
    | `min_order_quantity` | number (≤9999999.99) | optional |  |
    | `order_increment` | number (≤9999999.99) | optional |  |
    | `preference` | integer (≥1.0, ≤100.0) | optional |  |
    | `supplier_product_code` | string (≤64 chars) | optional |  |
    | `supplier_product_name` | string (≤200 chars) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |

## POST /products/{product_id}/skus/batch — Batch Create Product Skus

Body:

| field | type | | notes |
|---|---|---|---|
| `dimension` | string (≤50 chars) | required |  |
| `values` | array of string | required |  |
| `list_price` | number (≥0.0, ≤9999999.99) | string (pattern `^(?!^[-+.]*$)[+-]?0*\d*\.?\d{0,2}0*$`) | optional |  |

## POST /purchase-orders — Create Purchase Order
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `vendor_id` | string | required |  |
| `adjustments` | array of objects (fields below) | optional |  |
| ↳ each `adjustments[]` item: | | | |
  | `adjustment_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `item_index` | integer (≥0.0, ≤199.0) | optional |  |
  | `metadata` | object | optional |  |
  | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |
| `billing_account_id` | string | optional |  |
| `contract_id` | string | optional |  |
| `contract_no` | string (≤64 chars) | optional |  |
| `cost_center_id` | string | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `delivery_terms` | string (≤2000 chars) | optional |  |
| `employee_id` | string | optional |  |
| `items` | array of objects (fields below) | optional |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `attachment_id` | string | optional |  |
  | `budget_line_id` | string | optional |  |
  | `custom_fields` | object | optional |  |
  | `line_no` | integer (≥1.0) | optional |  |
  | `notes` | string (≤2000 chars) | optional |  |
  | `po_id` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string (≤200 chars) | optional |  |
  | `promised_date` | date | optional |  |
  | `purchase_request_item_id` | string | optional |  |
  | `quantity` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string (≤200 chars) | optional |  |
  | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
  | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `order_date` | date | optional |  |
| `order_kind` | `order` | `return` | optional |  |
| `original_order_id` | string | optional |  |
| `payment_terms` | string (≤2000 chars) | optional |  |
| `po_number` | string (≤64 chars) | optional |  |
| `project_id` | string | optional |  |
| `promised_date` | date | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string (≤30 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `total_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `vendor_name_snapshot` | string (≤200 chars) | optional |  |

## POST /purchase-orders/bulk — Bulk Import Purchase Orders

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `po_number` | string (≤64 chars) | required |  |
  | `adjustments` | array of objects (fields below) | optional |  |
  | ↳ each `adjustments[]` item: | | | |
    | `adjustment_type` | string (≤20 chars) | required |  |
    | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
    | `description` | string (≤500 chars) | optional |  |
    | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
    | `metadata` | object | optional |  |
    | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |
  | `contract_no` | string (≤64 chars) | optional |  |
  | `currency` | string (≤3 chars) | optional |  |
  | `custom_fields` | object | optional |  |
  | `delivery_terms` | string (≤2000 chars) | optional |  |
  | `employee_code` | string (≤64 chars) | optional |  |
  | `employee_id` | string | optional |  |
  | `items` | array of objects (fields below) | optional |  |
  | ↳ each `items[]` item: | | | |
    | `quantity` | number (≥-9999999.99, ≤9999999.99) | required |  |
    | `amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
    | `attributions` | array of objects (fields below) | optional |  |
    | ↳ each `attributions[]` item: | | | |
      | `share_ratio` | number (≤1.0) | required |  |
      | `attribution_status` | `attributed` | `unattributed` | optional |  |
      | `eligible_for_ranking` | boolean | optional |  |
      | `employee_code` | string (≤64 chars) | optional |  |
      | `employee_id` | string | optional |  |
      | `metadata` | object | optional |  |
      | `notes` | string (≤2000 chars) | optional |  |
      | `role` | string (≤50 chars) | optional |  |
      | `share_amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
    | `custom_fields` | object | optional |  |
    | `is_gift` | boolean | optional |  |
    | `lead_time` | string (≤100 chars) | optional |  |
    | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
    | `list_price_snapshot` | number (≥0.0, ≤9999999.99) | optional |  |
    | `notes` | string (≤2000 chars) | optional |  |
    | `preserve_amount_variance` | boolean | optional |  |
    | `product_code` | string (≤64 chars) | optional |  |
    | `product_name_snapshot` | string (≤200 chars) | optional |  |
    | `promised_date` | date | optional |  |
    | `sku_code` | string (≤64 chars) | optional |  |
    | `spec` | string (≤200 chars) | optional |  |
    | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
    | `unit` | string (≤50 chars) | optional |  |
    | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
  | `order_date` | date | optional |  |
  | `payment_terms` | string (≤2000 chars) | optional |  |
  | `promised_date` | date | optional |  |
  | `remarks` | string (≤2000 chars) | optional |  |
  | `status` | string (≤30 chars) | optional |  |
  | `title` | string (≤200 chars) | optional |  |
  | `total_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
  | `vendor_code` | string (≤64 chars) | optional |  |
  | `vendor_id` | string | optional |  |
  | `vendor_name_snapshot` | string (≤200 chars) | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |
| `on_missing_reference` | `error` | `snapshot` | optional |  |

## POST /purchase-orders/{po_id}/receive — Receive Purchase Order

Body:

| field | type | | notes |
|---|---|---|---|
| `lines` | array of objects (fields below) | required |  |
| ↳ each `lines[]` item: | | | |
  | `po_item_id` | string | required |  |
  | `quantity` | number (≤9999999.99) | required |  |
  | `bin_number` | string (≤64 chars) | optional |  |
  | `expire_date` | date | optional |  |
  | `facility` | string (≤100 chars) | optional |  |
  | `lot_id` | string (≤64 chars) | optional |  |
  | `unit_cost` | number (≥0.0, ≤9999999.99) | optional |  |

## POST /purchase-orders/{po_id}/restore — Restore Purchase Order

## POST /purchase-orders/{po_id}/save — Save Purchase Order Lines
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `expected_revision` | string (≤64 chars) | required |  |
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `attachment_id` | string | optional |  |
  | `budget_line_id` | string | optional |  |
  | `custom_fields` | object | optional |  |
  | `id` | string | optional |  |
  | `line_no` | integer (≥1.0) | optional |  |
  | `notes` | string (≤2000 chars) | optional |  |
  | `po_id` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string (≤200 chars) | optional |  |
  | `promised_date` | date | optional |  |
  | `purchase_request_item_id` | string | optional |  |
  | `quantity` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string (≤200 chars) | optional |  |
  | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
  | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `adjustments` | array of objects (fields below) | optional |  |
| ↳ each `adjustments[]` item: | | | |
  | `adjustment_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `id` | string | optional |  |
  | `item_index` | integer (≥0.0, ≤199.0) | optional |  |
  | `metadata` | object | optional |  |
  | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |

## POST /sales-orders — Create Sales Order
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `title` | string (≤200 chars) | required |  |
| `adjustments` | array of objects (fields below) | optional |  |
| ↳ each `adjustments[]` item: | | | |
  | `adjustment_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `item_index` | integer (≥0.0, ≤199.0) | optional |  |
  | `metadata` | object | optional |  |
  | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |
| `billing_account_id` | string | optional |  |
| `contact_name` | string (≤200 chars) | optional |  |
| `contact_phone` | string (≤50 chars) | optional |  |
| `contract_id` | string | optional |  |
| `contract_no` | string (≤64 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `customer_identity_id` | string | optional |  |
| `customer_name_snapshot` | string (≤200 chars) | optional |  |
| `delivery_terms` | string (≤2000 chars) | optional |  |
| `employee_id` | string | optional |  |
| `items` | array of objects (fields below) | optional |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `attachment_id` | string | optional |  |
  | `attributions` | array of objects (fields below) | optional |  |
  | ↳ each `attributions[]` item: | | | |
    | `share_ratio` | number (≤1.0) | required |  |
    | `attribution_status` | `attributed` | `unattributed` | optional |  |
    | `eligible_for_ranking` | boolean | optional |  |
    | `employee_id` | string | optional |  |
    | `metadata` | object | optional |  |
    | `notes` | string (≤2000 chars) | optional |  |
    | `role` | string (≤50 chars) | optional |  |
    | `share_amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `custom_fields` | object | optional |  |
  | `is_gift` | boolean | optional |  |
  | `line_no` | integer (≥1.0) | optional |  |
  | `list_price_snapshot` | number (≥0.0, ≤9999999.99) | optional |  |
  | `notes` | string (≤2000 chars) | optional |  |
  | `order_id` | string | optional |  |
  | `original_order_item_id` | string | optional |  |
  | `preserve_amount_variance` | boolean | optional |  |
  | `price_rule_id` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string (≤200 chars) | optional |  |
  | `promised_date` | date | optional |  |
  | `quantity` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string (≤200 chars) | optional |  |
  | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
  | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `logistics_company` | string (≤100 chars) | optional |  |
| `logistics_tracking_no` | string (≤100 chars) | optional |  |
| `opportunity_id` | string | optional |  |
| `order_date` | date | optional |  |
| `order_kind` | `order` | `return` | optional |  |
| `order_no` | string (≤64 chars) | optional |  |
| `original_order_id` | string | optional |  |
| `payment_terms` | string (≤2000 chars) | optional |  |
| `project_id` | string | optional |  |
| `promised_date` | date | optional |  |
| `quotation_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `ship_to_address` | string (≤500 chars) | optional |  |
| `source_quote_number` | string (≤64 chars) | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string | optional |  |
| `store_id` | string | optional |  |
| `total_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |

## POST /sales-orders/bulk — Bulk Import Sales Orders

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `order_no` | string (≤64 chars) | required |  |
  | `adjustments` | array of objects (fields below) | optional |  |
  | ↳ each `adjustments[]` item: | | | |
    | `adjustment_type` | string (≤20 chars) | required |  |
    | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
    | `description` | string (≤500 chars) | optional |  |
    | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
    | `metadata` | object | optional |  |
    | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |
  | `contact_name` | string (≤200 chars) | optional |  |
  | `contact_phone` | string (≤50 chars) | optional |  |
  | `contract_no` | string (≤64 chars) | optional |  |
  | `currency` | string (≤3 chars) | optional |  |
  | `custom_fields` | object | optional |  |
  | `customer_code` | string (≤64 chars) | optional |  |
  | `customer_id` | string | optional |  |
  | `customer_identity_id` | string | optional |  |
  | `customer_name_snapshot` | string (≤200 chars) | optional |  |
  | `delivery_terms` | string (≤2000 chars) | optional |  |
  | `employee_code` | string (≤64 chars) | optional |  |
  | `employee_id` | string | optional |  |
  | `items` | array of objects (fields below) | optional |  |
  | ↳ each `items[]` item: | | | |
    | `quantity` | number (≥-9999999.99, ≤9999999.99) | required |  |
    | `amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
    | `attributions` | array of objects (fields below) | optional |  |
    | ↳ each `attributions[]` item: | | | |
      | `share_ratio` | number (≤1.0) | required |  |
      | `attribution_status` | `attributed` | `unattributed` | optional |  |
      | `eligible_for_ranking` | boolean | optional |  |
      | `employee_code` | string (≤64 chars) | optional |  |
      | `employee_id` | string | optional |  |
      | `metadata` | object | optional |  |
      | `notes` | string (≤2000 chars) | optional |  |
      | `role` | string (≤50 chars) | optional |  |
      | `share_amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
    | `custom_fields` | object | optional |  |
    | `is_gift` | boolean | optional |  |
    | `lead_time` | string (≤100 chars) | optional |  |
    | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
    | `list_price_snapshot` | number (≥0.0, ≤9999999.99) | optional |  |
    | `notes` | string (≤2000 chars) | optional |  |
    | `preserve_amount_variance` | boolean | optional |  |
    | `product_code` | string (≤64 chars) | optional |  |
    | `product_name_snapshot` | string (≤200 chars) | optional |  |
    | `promised_date` | date | optional |  |
    | `sku_code` | string (≤64 chars) | optional |  |
    | `spec` | string (≤200 chars) | optional |  |
    | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
    | `unit` | string (≤50 chars) | optional |  |
    | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
  | `order_date` | date | optional |  |
  | `order_kind` | `order` | `return` | optional |  |
  | `original_order_id` | string | optional |  |
  | `payment_terms` | string (≤2000 chars) | optional |  |
  | `project_code` | string (≤64 chars) | optional |  |
  | `promised_date` | date | optional |  |
  | `remarks` | string (≤2000 chars) | optional |  |
  | `ship_to_address` | string (≤500 chars) | optional |  |
  | `source_quote_number` | string (≤64 chars) | optional |  |
  | `status` | string (≤30 chars) | optional |  |
  | `store_id` | string | optional |  |
  | `title` | string (≤200 chars) | optional |  |
  | `total_amount` | number (≥-9999999999.99, ≤9999999999.99) | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |
| `on_existing` | `update` | `skip` | optional |  |
| `on_missing_reference` | `error` | `snapshot` | optional |  |

## POST /sales-orders/{order_id}/redeem-points — Redeem Points

Body:

| field | type | | notes |
|---|---|---|---|
| `billing_account_id` | string | required |  |
| `discount_amount` | number (≤9999999.99) | required |  |
| `points` | number (≤999999999.99) | required |  |
| `description` | string (≤500 chars) | optional |  |
| `order_item_id` | string | optional |  |

## POST /sales-orders/{order_id}/release — Release Stock For Order

Body:

| field | type | | notes |
|---|---|---|---|
| `description` | string (≤500 chars) | optional |  |
| `lines` | array of objects (fields below) | optional |  |

## POST /sales-orders/{order_id}/reserve — Reserve Stock For Order

Body:

| field | type | | notes |
|---|---|---|---|
| `lines` | array of objects (fields below) | required |  |
| ↳ each `lines[]` item: | | | |
  | `inventory_item_id` | string | required |  |
  | `quantity` | number (≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `order_item_id` | string | optional |  |
| `description` | string (≤500 chars) | optional |  |

## POST /sales-orders/{order_id}/restore — Restore Sales Order

Body:

| field | type | | notes |
|---|---|---|---|
| `restored_by` | string (≤100 chars) | optional |  |

## POST /sales-orders/{order_id}/restore-points — Restore Points

Body:

| field | type | | notes |
|---|---|---|---|
| `description` | string (≤500 chars) | optional |  |
| `entry_id` | string | optional |  |
| `expires_at` | date-time | optional |  |
| `points` | number (≥0.0, ≤999999999.99) | optional |  |
| `remove_discount` | boolean | optional |  |

## POST /sales-orders/{order_id}/revise — Revise Sales Order

Body:

| field | type | | notes |
|---|---|---|---|
| `reason` | string (≤2000 chars) | optional |  |

## POST /sales-orders/{order_id}/save — Save Sales Order Lines
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `expected_revision` | string (≤64 chars) | required |  |
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `attachment_id` | string | optional |  |
  | `attributions` | array of objects (fields below) | optional |  |
  | ↳ each `attributions[]` item: | | | |
    | `share_ratio` | number (≤1.0) | required |  |
    | `attribution_status` | `attributed` | `unattributed` | optional |  |
    | `eligible_for_ranking` | boolean | optional |  |
    | `employee_id` | string | optional |  |
    | `metadata` | object | optional |  |
    | `notes` | string (≤2000 chars) | optional |  |
    | `role` | string (≤50 chars) | optional |  |
    | `share_amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `custom_fields` | object | optional |  |
  | `id` | string | optional |  |
  | `is_gift` | boolean | optional |  |
  | `line_no` | integer (≥1.0) | optional |  |
  | `list_price_snapshot` | number (≥0.0, ≤9999999.99) | optional |  |
  | `notes` | string (≤2000 chars) | optional |  |
  | `order_id` | string | optional |  |
  | `original_order_item_id` | string | optional |  |
  | `preserve_amount_variance` | boolean | optional |  |
  | `price_rule_id` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string (≤200 chars) | optional |  |
  | `promised_date` | date | optional |  |
  | `quantity` | number (≥-9999999.99, ≤9999999.99) | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string (≤200 chars) | optional |  |
  | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
  | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `adjustments` | array of objects (fields below) | optional |  |
| ↳ each `adjustments[]` item: | | | |
  | `adjustment_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `id` | string | optional |  |
  | `item_index` | integer (≥0.0, ≤199.0) | optional |  |
  | `metadata` | object | optional |  |
  | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |

## POST /sales-orders/{order_id}/submit — Submit Sales Order

Body:

| field | type | | notes |
|---|---|---|---|
| `source` | `web` | `api` | `ai` | `system` | optional |  |
| `submitted_by` | string | optional |  |

## POST /sales-quotations — Create Sales Quotation
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `employee_id` | string | required |  |
| `title` | string (≤200 chars) | required |  |
| `adjustments` | array of objects (fields below) | optional |  |
| ↳ each `adjustments[]` item: | | | |
  | `adjustment_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `item_index` | integer (≥0.0, ≤199.0) | optional |  |
  | `metadata` | object | optional |  |
  | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |
| `contact_email` | string (≤320 chars) | optional |  |
| `contact_name` | string (≤200 chars) | optional |  |
| `contact_phone` | string (≤50 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `customer_name_snapshot` | string (≤200 chars) | optional |  |
| `delivery_terms` | string (≤2000 chars) | optional |  |
| `items` | array of objects (fields below) | optional |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number (≥0.0, ≤9999999.99) | optional |  |
  | `attachment_id` | string | optional |  |
  | `custom_fields` | object | optional |  |
  | `is_gift` | boolean | optional |  |
  | `lead_time` | string (≤100 chars) | optional |  |
  | `line_no` | integer (≥1.0) | optional |  |
  | `list_price_snapshot` | number (≥0.0, ≤9999999.99) | optional |  |
  | `notes` | string (≤2000 chars) | optional |  |
  | `price_rule_id` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string (≤200 chars) | optional |  |
  | `quantity` | number (≤9999999.99) | optional |  |
  | `quotation_id` | string | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string (≤200 chars) | optional |  |
  | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
  | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `opportunity_id` | string | optional |  |
| `payment_terms` | string (≤2000 chars) | optional |  |
| `project_id` | string | optional |  |
| `quote_date` | date | optional |  |
| `quote_number` | string (≤64 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string | optional |  |
| `total_amount` | number (≥0.0, ≤9999999999.99) | optional |  |
| `valid_until` | date | optional |  |

## POST /sales-quotations/bulk — Bulk Import Sales Quotations

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `quote_number` | string (≤64 chars) | required |  |
  | `adjustments` | array of objects (fields below) | optional |  |
  | ↳ each `adjustments[]` item: | | | |
    | `adjustment_type` | string (≤20 chars) | required |  |
    | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
    | `description` | string (≤500 chars) | optional |  |
    | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
    | `metadata` | object | optional |  |
    | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |
  | `contact_email` | string (≤320 chars) | optional |  |
  | `contact_name` | string (≤200 chars) | optional |  |
  | `contact_phone` | string (≤50 chars) | optional |  |
  | `currency` | string (≤3 chars) | optional |  |
  | `custom_fields` | object | optional |  |
  | `customer_code` | string (≤64 chars) | optional |  |
  | `customer_id` | string | optional |  |
  | `customer_name_snapshot` | string (≤200 chars) | optional |  |
  | `delivery_terms` | string (≤2000 chars) | optional |  |
  | `employee_code` | string (≤64 chars) | optional |  |
  | `employee_id` | string | optional |  |
  | `items` | array of objects (fields below) | optional |  |
  | ↳ each `items[]` item: | | | |
    | `quantity` | number (≤9999999.99) | required |  |
    | `amount` | number (≥0.0, ≤9999999999.99) | optional |  |
    | `custom_fields` | object | optional |  |
    | `is_gift` | boolean | optional |  |
    | `lead_time` | string (≤100 chars) | optional |  |
    | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
    | `list_price_snapshot` | number (≥0.0, ≤9999999.99) | optional |  |
    | `notes` | string (≤2000 chars) | optional |  |
    | `product_code` | string (≤64 chars) | optional |  |
    | `product_name_snapshot` | string (≤200 chars) | optional |  |
    | `promised_date` | date | optional |  |
    | `sku_code` | string (≤64 chars) | optional |  |
    | `spec` | string (≤200 chars) | optional |  |
    | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
    | `unit` | string (≤50 chars) | optional |  |
    | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
  | `outcome_note` | string (≤2000 chars) | optional |  |
  | `payment_terms` | string (≤2000 chars) | optional |  |
  | `project_code` | string (≤64 chars) | optional |  |
  | `quote_date` | date | optional |  |
  | `remarks` | string (≤2000 chars) | optional |  |
  | `status` | string (≤30 chars) | optional |  |
  | `title` | string (≤200 chars) | optional |  |
  | `total_amount` | number (≥0.0, ≤9999999999.99) | optional |  |
  | `valid_until` | date | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |
| `on_missing_reference` | `error` | `snapshot` | optional |  |

## POST /sales-quotations/{quotation_id}/close — Close Sales Quotation

Body:

| field | type | | notes |
|---|---|---|---|
| `outcome` | `accepted` | `declined` | `expired` | required |  |
| `closed_by` | string | optional |  |
| `outcome_note` | string (≤2000 chars) | optional |  |
| `source` | `web` | `api` | `ai` | `system` | optional |  |

## POST /sales-quotations/{quotation_id}/restore — Restore Sales Quotation

Body:

| field | type | | notes |
|---|---|---|---|
| `restored_by` | string (≤100 chars) | optional |  |

## POST /sales-quotations/{quotation_id}/revise — Revise Sales Quotation

Body:

| field | type | | notes |
|---|---|---|---|
| `reason` | string (≤2000 chars) | optional |  |
| `revised_by` | string | optional |  |
| `source` | `web` | `api` | `ai` | `system` | optional |  |

## POST /sales-quotations/{quotation_id}/save — Save Sales Quotation Lines
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `expected_revision` | string (≤64 chars) | required |  |
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number (≥0.0, ≤9999999.99) | optional |  |
  | `attachment_id` | string | optional |  |
  | `custom_fields` | object | optional |  |
  | `id` | string | optional |  |
  | `is_gift` | boolean | optional |  |
  | `lead_time` | string (≤100 chars) | optional |  |
  | `line_no` | integer (≥1.0) | optional |  |
  | `list_price_snapshot` | number (≥0.0, ≤9999999.99) | optional |  |
  | `notes` | string (≤2000 chars) | optional |  |
  | `price_rule_id` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string (≤200 chars) | optional |  |
  | `quantity` | number (≤9999999.99) | optional |  |
  | `quotation_id` | string | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string (≤200 chars) | optional |  |
  | `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
  | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `adjustments` | array of objects (fields below) | optional |  |
| ↳ each `adjustments[]` item: | | | |
  | `adjustment_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
  | `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `id` | string | optional |  |
  | `item_index` | integer (≥0.0, ≤199.0) | optional |  |
  | `metadata` | object | optional |  |
  | `source_percentage` | number (≥0.0, ≤100.0) | optional |  |

## POST /sales-quotations/{quotation_id}/send — Send Sales Quotation

Body:

| field | type | | notes |
|---|---|---|---|
| `sent_at` | date-time | optional |  |
| `sent_by` | string | optional |  |
| `source` | `web` | `api` | `ai` | `system` | optional |  |

## POST /sales-quotations/{quotation_id}/submit — Submit Sales Quotation

Body:

| field | type | | notes |
|---|---|---|---|
| `source` | `web` | `api` | `ai` | `system` | optional |  |
| `submitted_by` | string | optional |  |
