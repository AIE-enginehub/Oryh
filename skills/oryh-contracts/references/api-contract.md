<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-contracts: API contract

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
| `attachment_id` | query | string | no |  |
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

## DELETE /contract-documents/{document_id} — Delete Contract Document

## DELETE /contract-items/{item_id} — Delete Contract Item

## DELETE /contract-terms/{term_id} — Delete Contract Term

## DELETE /contracts/{contract_id} — Delete Contract

## DELETE /document-parties/{party_id} — Delete Document Party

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

## DELETE /purchase-orders/{po_id} — Delete Purchase Order

## DELETE /sales-orders/{order_id} — Delete Sales Order

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /type-options/{type_option_id} — Archive Type Option

## GET /attachments/{attachment_id} — Get Attachment

## GET /attachments/{attachment_id}/content — Get Attachment Content

## GET /contract-documents — List Contract Documents
Shared query: `contract_id`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `attachment_id`
Optional string query: `document_type`

## GET /contract-documents/{document_id} — Get Contract Document

## GET /contract-items — List Contract Items
Shared query: `contract_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`
Optional string query: `product_id`

## GET /contract-terms — List Contract Terms
Shared query: `contract_id`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `term_type`, `document_id`

## GET /contracts — List Contracts
Shared query: `vendor_id`, `customer_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`, `employee_id`
Optional string query: `side`, `contract_type`, `parent_contract_id`, `opportunity_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `effective_from_from` | query | date | no | rows whose effective_from is on or after this |
| `effective_from_thru` | query | date | no | rows whose effective_from is on or before this |
| `effective_to_from` | query | date | no | rows whose effective_to is on or after this |
| `effective_to_thru` | query | date | no | rows whose effective_to is on or before this |
| `signed_at_from` | query | date-time | no | rows whose signed_at is at or after this |
| `signed_at_thru` | query | date-time | no | rows whose signed_at is at or before this |
| `signed_date_from` | query | date | no | rows whose signed_date is on or after this |
| `signed_date_thru` | query | date | no | rows whose signed_date is on or before this |

## GET /contracts/{contract_id} — Get Contract

## GET /contracts/{contract_id}/attachments/{attachment_id}/content — Get Contract Attachment

## GET /contracts/{contract_id}/execution — Contract Execution

## GET /document-parties — List Document Parties
Shared query: `customer_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `entity_type`, `entity_id`, `party_role`

## GET /document-parties/{party_id} — Get Document Party

## GET /employees — List Employees
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `hire_date_from` | query | date | no | rows whose hire_date is on or after this |
| `hire_date_thru` | query | date | no | rows whose hire_date is on or before this |

## GET /employees/{employee_id} — Get Employee

## GET /invoices — List Invoices
Shared query: `customer_id`, `vendor_id`, `employee_id`, `billing_account_id`, `status`, `without_open_todo`, `keyword`, `include_deleted`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `submitted_at_from`, `submitted_at_thru`, `attachment_id`, `contract_id`, `currency`, `project_id`
Optional string query: `direction`, `payee_employee_id`, `invoice_no`, `tax_invoice_number`, `sales_order_id`, `purchase_order_id`, `expense_claim_id`, `invoice_kind`, `original_invoice_id`, `invoice_type`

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
Shared query: `customer_id`, `vendor_id`, `employee_id`, `status`, `without_open_todo`, `keyword`, `include_deleted`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `submitted_at_from`, `submitted_at_thru`, `attachment_id`, `contract_id`, `currency`
Optional string query: `direction`, `payee_employee_id`, `payment_no`, `reference_no`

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

## PATCH /contract-documents/{document_id} — Update Contract Document

Body:

| field | type | | notes |
|---|---|---|---|
| `caption` | string (≤200 chars) | optional |  |
| `document_type` | string (≤50 chars) | optional |  |
| `extracted_text` | string (≤2000000 chars) | optional |  |
| `metadata` | object | optional |  |
| `page_no` | integer (≥1.0, ≤99999.0) | optional |  |
| `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |

## PATCH /contract-items/{item_id} — Update Contract Item

Body:

| field | type | | notes |
|---|---|---|---|
| `currency` | string (≤3 chars) | optional |  |
| `delivery_note` | string (≤500 chars) | optional |  |
| `description` | string (≤500 chars) | optional |  |
| `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
| `metadata` | object | optional |  |
| `product_id` | string | optional |  |
| `quantity` | number (≤99999999.9999) | optional |  |
| `unit` | string (≤50 chars) | optional |  |
| `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |

## PATCH /contract-terms/{term_id} — Update Contract Term

Body:

| field | type | | notes |
|---|---|---|---|
| `clause_ref` | string (≤50 chars) | optional |  |
| `content` | string (≤20000 chars) | optional |  |
| `document_id` | string | optional |  |
| `metadata` | object | optional |  |
| `page_no` | integer (≥1.0, ≤99999.0) | optional |  |
| `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |
| `summary` | string (≤2000 chars) | optional |  |
| `term_type` | string (≤50 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

## PATCH /contracts/{contract_id} — Update Contract

Body:

| field | type | | notes |
|---|---|---|---|
| `contract_type` | string (≤50 chars) | optional |  |
| `counterparty_name_snapshot` | string (≤200 chars) | optional |  |
| `counterparty_signatory` | string (≤100 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `effective_from` | date | optional |  |
| `effective_to` | date | optional |  |
| `employee_id` | string | optional |  |
| `opportunity_id` | string | optional |  |
| `our_signatory` | string (≤100 chars) | optional |  |
| `parent_contract_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `side` | `purchase` | `sales` | optional |  |
| `signed_date` | date | optional |  |
| `status` | string (≤50 chars) | optional |  |
| `summary` | string (≤10000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `total_amount` | number (≥0.0, ≤999999999999.99) | optional |  |
| `upstream` | object | optional |  |
| `vendor_id` | string | optional |  |

## PATCH /document-parties/{party_id} — Update Document Party

Body:

| field | type | | notes |
|---|---|---|---|
| `contact_id` | string | optional |  |
| `customer_id` | string | optional |  |
| `metadata` | object | optional |  |
| `party_role` | string (≤50 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `terms` | object | optional |  |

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

## POST /attachments — Create Attachment

Body:

| field | type | | notes |
|---|---|---|---|
| `content_base64` | string | required |  |
| `content_type` | string (≤100 chars) | required |  |
| `filename` | string (≤255 chars) | required |  |

## POST /contract-documents — Create Contract Document

Body:

| field | type | | notes |
|---|---|---|---|
| `attachment_id` | string | required |  |
| `contract_id` | string | required |  |
| `caption` | string (≤200 chars) | optional |  |
| `document_type` | string (≤50 chars) | optional |  |
| `extracted_text` | string (≤2000000 chars) | optional |  |
| `metadata` | object | optional |  |
| `page_no` | integer (≥1.0, ≤99999.0) | optional |  |
| `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |

## POST /contract-items — Create Contract Item

Body:

| field | type | | notes |
|---|---|---|---|
| `contract_id` | string | required |  |
| `currency` | string (≤3 chars) | optional |  |
| `delivery_note` | string (≤500 chars) | optional |  |
| `description` | string (≤500 chars) | optional |  |
| `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
| `metadata` | object | optional |  |
| `product_id` | string | optional |  |
| `quantity` | number (≤99999999.9999) | optional |  |
| `unit` | string (≤50 chars) | optional |  |
| `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |

## POST /contract-terms — Create Contract Term

Body:

| field | type | | notes |
|---|---|---|---|
| `content` | string (≤20000 chars) | required |  |
| `contract_id` | string | required |  |
| `term_type` | string (≤50 chars) | required |  |
| `clause_ref` | string (≤50 chars) | optional |  |
| `document_id` | string | optional |  |
| `metadata` | object | optional |  |
| `page_no` | integer (≥1.0, ≤99999.0) | optional |  |
| `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |
| `summary` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /contracts — Create Contract
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `title` | string (≤200 chars) | required |  |
| `contract_no` | string (≤64 chars) | optional |  |
| `contract_type` | string (≤50 chars) | optional |  |
| `counterparty_name_snapshot` | string (≤200 chars) | optional |  |
| `counterparty_signatory` | string (≤100 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `documents` | array of objects (fields below) | optional |  |
| ↳ each `documents[]` item: | | | |
  | `attachment_id` | string | required |  |
  | `caption` | string (≤200 chars) | optional |  |
  | `document_type` | string (≤50 chars) | optional |  |
  | `extracted_text` | string (≤2000000 chars) | optional |  |
  | `metadata` | object | optional |  |
  | `page_no` | integer (≥1.0, ≤99999.0) | optional |  |
  | `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |
| `effective_from` | date | optional |  |
| `effective_to` | date | optional |  |
| `employee_id` | string | optional |  |
| `items` | array of objects (fields below) | optional |  |
| ↳ each `items[]` item: | | | |
  | `currency` | string (≤3 chars) | optional |  |
  | `delivery_note` | string (≤500 chars) | optional |  |
  | `description` | string (≤500 chars) | optional |  |
  | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
  | `metadata` | object | optional |  |
  | `product_id` | string | optional |  |
  | `quantity` | number (≤99999999.9999) | optional |  |
  | `unit` | string (≤50 chars) | optional |  |
  | `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `opportunity_id` | string | optional |  |
| `our_signatory` | string (≤100 chars) | optional |  |
| `parent_contract_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `side` | `purchase` | `sales` | optional |  |
| `signed_date` | date | optional |  |
| `status` | string (≤50 chars) | optional |  |
| `summary` | string (≤10000 chars) | optional |  |
| `terms` | array of objects (fields below) | optional |  |
| ↳ each `terms[]` item: | | | |
  | `content` | string (≤20000 chars) | required |  |
  | `term_type` | string (≤50 chars) | required |  |
  | `clause_ref` | string (≤50 chars) | optional |  |
  | `document_id` | string | optional |  |
  | `document_index` | integer (≥0.0, ≤99.0) | optional |  |
  | `metadata` | object | optional |  |
  | `page_no` | integer (≥1.0, ≤99999.0) | optional |  |
  | `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |
  | `summary` | string (≤2000 chars) | optional |  |
  | `title` | string (≤200 chars) | optional |  |
| `total_amount` | number (≥0.0, ≤999999999999.99) | optional |  |
| `upstream` | object | optional |  |
| `vendor_id` | string | optional |  |

## POST /contracts/{contract_id}/restore — Restore Contract

## POST /contracts/{contract_id}/save — Save Contract Lines
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `expected_revision` | string (≤64 chars) | required |  |
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `currency` | string | optional |  |
  | `delivery_note` | string | optional |  |
  | `description` | string | optional |  |
  | `id` | string | optional | a live row to keep; absent = a new row |
  | `line_no` | integer | optional |  |
  | `metadata` | object | optional |  |
  | `product_id` | string | optional |  |
  | `quantity` | number | optional |  |
  | `unit` | string | optional |  |
  | `unit_price` | number | optional |  |

## POST /document-parties — Create Document Party

Body:

| field | type | | notes |
|---|---|---|---|
| `customer_id` | string | required |  |
| `entity_id` | string | required |  |
| `entity_type` | `opportunity` | `contract` | `project` | required |  |
| `party_role` | string (≤50 chars) | required |  |
| `contact_id` | string | optional |  |
| `metadata` | object | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `terms` | object | optional |  |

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

## POST /type-options — Create Type Option

Body:

| field | type | | notes |
|---|---|---|---|
| `family` | string | required |  |
| `name` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
| `description` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
