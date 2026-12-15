<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-expense-submit: API contract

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
| `employee_id` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `owner_employee_id` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `status` | query | string | no |  |

## DELETE /business-rules/{rule_id} — Delete Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `reason` | query | string (≤500 chars) | no |  |

## DELETE /expense-claims/{claim_id} — Delete Expense Claim

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /expense-items/{item_id} — Delete Expense Item

## DELETE /projects/{project_id} — Delete Project

## DELETE /type-options/{type_option_id} — Archive Type Option

## DELETE /vendors/{vendor_id} — Delete Vendor

## GET /approval-records — List Approval Records
Shared query: `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `entity_type`, `entity_id`, `action`, `approver_id`, `source`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `acted_at_from` | query | date-time | no | rows whose acted_at is at or after this |
| `acted_at_thru` | query | date-time | no | rows whose acted_at is at or before this |

## GET /approval-records/{approval_record_id} — Get Approval Record

## GET /attachments/{attachment_id} — Get Attachment

## GET /attachments/{attachment_id}/content — Get Attachment Content

## GET /budget-lines — List Budget Lines
Shared query: `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `owner_employee_id`
Optional string query: `budget_id`, `category`

## GET /budget-lines/{line_id}/availability — Budget Line Availability

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `amount` | query | number (≥0) | no |  |

## GET /budget-lines/{line_id}/documents — Budget Line Documents
Optional string query: `stage`

## GET /business-rules — List Business Rules
Shared query: `status`, `keyword`, `include_deleted`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `owner_employee_id`
Optional string query: `kind`, `entity_kind`, `object_type`, `name`, `code`, `category`, `visibility`, `attachment_id`, `supersedes_id`, `origin`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `in_force_on` | query | date | no |  |
| `effective_from_from` | query | date | no | rows whose effective_from is on or after this |
| `effective_from_thru` | query | date | no | rows whose effective_from is on or before this |
| `effective_thru_from` | query | date | no | rows whose effective_thru is on or after this |
| `effective_thru_thru` | query | date | no | rows whose effective_thru is on or before this |
| `published_at_from` | query | date-time | no | rows whose published_at is at or after this |
| `published_at_thru` | query | date-time | no | rows whose published_at is at or before this |

## GET /business-rules/{rule_id} — Get Business Rule

## GET /business-rules/{rule_id}/attachments/{attachment_id}/content — Get Business Rule Attachment

## GET /employees — List Employees
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `hire_date_from` | query | date | no | rows whose hire_date is on or after this |
| `hire_date_thru` | query | date | no | rows whose hire_date is on or before this |

## GET /employees/{employee_id} — Get Employee

## GET /expense-claims — List Expense Claims
Shared query: `employee_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `currency`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `without_open_todo` | query | boolean | no |  |
| `claim_date_from` | query | date | no | rows whose claim_date is on or after this |
| `claim_date_thru` | query | date | no | rows whose claim_date is on or before this |
| `submitted_at_from` | query | date-time | no | rows whose submitted_at is at or after this |
| `submitted_at_thru` | query | date-time | no | rows whose submitted_at is at or before this |

## GET /expense-claims/{claim_id} — Get Expense Claim
Shared query: `include_deleted`

## GET /expense-claims/{claim_id}/attachments/{attachment_id}/content — Get Expense Claim Attachment

## GET /expense-claims/{claim_id}/detail — Get Expense Claim Detail
Shared query: `include_deleted`

## GET /expense-items — List Expense Items
Shared query: `employee_id`
Optional string query: `claim_id`, `project_id`, `vendor_id`, `invoice_number`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `expense_date_from` | query | date | no |  |
| `expense_date_to` | query | date | no |  |

## GET /expense-items/{item_id} — Get Expense Item

## GET /projects — List Projects
Shared query: `keyword`, `status`, `owner_employee_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `customer_id`, `opportunity_id`, `contract_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `end_date_from` | query | date | no | rows whose end_date is on or after this |
| `end_date_thru` | query | date | no | rows whose end_date is on or before this |
| `start_date_from` | query | date | no | rows whose start_date is on or after this |
| `start_date_thru` | query | date | no | rows whose start_date is on or before this |

## GET /projects/{project_id} — Get Project

## GET /projects/{project_id}/detail — Get Project Detail

## GET /projects/{project_id}/execution — Get Project Execution

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `as_of` | query | date | no |  |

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

## GET /vendors — List Vendors
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `tax_id`

## GET /vendors/{vendor_id} — Get Vendor

## PATCH /budget-lines/{line_id} — Update Budget Line

Body:

| field | type | | notes |
|---|---|---|---|
| `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `owner_employee_id` | string | optional |  |
| `period_end` | date | optional |  |
| `period_start` | date | optional |  |
| `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |
| `status` | `active` | `closed` | optional |  |

## PATCH /business-rules/{rule_id} — Update Business Rule

Body:

| field | type | | notes |
|---|---|---|---|
| `attachment_id` | string | optional |  |
| `body` | string | optional |  |
| `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `custom_fields` | object | optional |  |
| `effective_from` | date | optional |  |
| `effective_thru` | date | optional |  |
| `owner_employee_id` | string | optional |  |
| `required_capability` | string (≤100 chars) | optional |  |
| `rules_json` | object | optional |  |
| `summary` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `visibility` | `internal` | `restricted` | `public` | optional |  |

## PATCH /expense-claims/{claim_id} — Update Expense Claim

Body:

| field | type | | notes |
|---|---|---|---|
| `claim_date` | date | optional |  |
| `cost_center_id` | string | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string | optional |  |
| `title` | string (≤200 chars) | optional |  |

## PATCH /expense-items/{item_id} — Update Expense Item

Body:

| field | type | | notes |
|---|---|---|---|
| `amount` | number (≤9999999.99) | optional |  |
| `attachment_id` | string | optional |  |
| `budget_line_id` | string | optional |  |
| `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `client` | string (≤200 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `expense_date` | date | optional |  |
| `extracted_fields` | object | optional |  |
| `invoice_number` | string (≤100 chars) | optional |  |
| `invoice_type` | `vat_special` | `vat_general` | `vat_electronic` | `receipt` | `other` | optional |  |
| `merchant` | string (≤200 chars) | optional |  |
| `notes` | string (≤2000 chars) | optional |  |
| `project_id` | string | optional |  |
| `project_name_snapshot` | string (≤200 chars) | optional |  |
| `tax_amount` | number (≥0.0, ≤9999999.99) | optional |  |
| `vendor_id` | string | optional |  |

## PATCH /projects/{project_id} — Update Project

Body:

| field | type | | notes |
|---|---|---|---|
| `client` | string (≤200 chars) | optional |  |
| `contract_id` | string | optional |  |
| `customer_id` | string | optional |  |
| `end_date` | date | optional |  |
| `metadata` | object | optional |  |
| `opportunity_id` | string | optional |  |
| `owner_employee_id` | string | optional |  |
| `project_code` | string (≤64 chars) | optional |  |
| `project_name` | string (≤200 chars) | optional |  |
| `start_date` | date | optional |  |
| `status` | string (≤50 chars) | optional |  |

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

## PATCH /vendors/{vendor_id} — Update Vendor

Body:

| field | type | | notes |
|---|---|---|---|
| `contact` | string (≤200 chars) | optional |  |
| `email` | string (≤320 chars) | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `phone` | string (≤50 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `tax_id` | string (≤64 chars) | optional |  |
| `vendor_code` | string (≤64 chars) | optional |  |

## POST /approval-records — Create Approval Record

Body:

| field | type | | notes |
|---|---|---|---|
| `action` | `submitted` | `approved` | `rejected` | `returned` | `commented` | required |  |
| `entity_id` | string | required |  |
| `entity_type` | `budget` | `budget_change` | `campaign` | `contract` | `employee_leave` | `event` | `expense_claim` | `invoice` | `lead` | `opportunity` | `payment` | `picklist` | `purchase_order` | `purchase_request` | `sales_order` | `sales_quotation` | `shipment` | `timesheet_header` | `approval_target` | `business_object` | required |  |
| `acted_at` | date-time | optional |  |
| `approver_id` | string | optional |  |
| `approver_role` | string (≤100 chars) | optional |  |
| `comment` | string (≤2000 chars) | optional |  |
| `document_status` | string (≤30 chars) | optional |  |
| `handoff` | object | optional |  |
| `metadata` | object | optional |  |
| `round_no` | integer (≥1.0) | optional |  |
| `sequence_no` | integer (≥1.0) | optional |  |
| `source` | `web` | `api` | `ai` | `system` | optional |  |

## POST /attachments — Create Attachment

Body:

| field | type | | notes |
|---|---|---|---|
| `content_base64` | string | required |  |
| `content_type` | string (≤100 chars) | required |  |
| `filename` | string (≤255 chars) | required |  |

## POST /budget-lines — Create Budget Line

Body:

| field | type | | notes |
|---|---|---|---|
| `budget_id` | string | required |  |
| `line_code` | string (≤64 chars) | required |  |
| `name` | string (≤200 chars) | required |  |
| `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `customer_id` | string | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `employee_id` | string | optional |  |
| `metadata` | object | optional |  |
| `owner_employee_id` | string | optional |  |
| `parent_line_id` | string | optional |  |
| `period_end` | date | optional |  |
| `period_start` | date | optional |  |
| `product_category_id` | string | optional |  |
| `sales_channel_id` | string | optional |  |
| `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |
| `status` | `active` | `closed` | optional |  |
| `store_id` | string | optional |  |
| `territory_id` | string | optional |  |

## POST /business-rules — Create Business Rule

Body:

| field | type | | notes |
|---|---|---|---|
| `body` | string | required |  |
| `attachment_id` | string | optional |  |
| `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `code` | string (≤50 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `effective_from` | date | optional |  |
| `effective_thru` | date | optional |  |
| `entity_kind` | `business_object` | `builtin` | optional |  |
| `kind` | `policy` | `approval_flow` | `data_rule` | `linkage` | optional |  |
| `name` | string (≤100 chars) | optional |  |
| `object_type` | string (≤100 chars) | optional |  |
| `owner_employee_id` | string | optional |  |
| `required_capability` | string (≤100 chars) | optional |  |
| `rules_json` | object | optional |  |
| `summary` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `visibility` | `internal` | `restricted` | `public` | optional |  |

## POST /business-rules/publish — Publish Business Rule Now

Body:

| field | type | | notes |
|---|---|---|---|
| `body` | string | required |  |
| `attachment_id` | string | optional |  |
| `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `code` | string (≤50 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `effective_from` | date | optional |  |
| `effective_thru` | date | optional |  |
| `entity_kind` | `business_object` | `builtin` | optional |  |
| `kind` | `policy` | `approval_flow` | `data_rule` | `linkage` | optional |  |
| `name` | string (≤100 chars) | optional |  |
| `note` | string (≤2000 chars) | optional |  |
| `object_type` | string (≤100 chars) | optional |  |
| `owner_employee_id` | string | optional |  |
| `required_capability` | string (≤100 chars) | optional |  |
| `rules_json` | object | optional |  |
| `summary` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `visibility` | `internal` | `restricted` | `public` | optional |  |

## POST /business-rules/{rule_id}/publish — Publish Business Rule

Body:

| field | type | | notes |
|---|---|---|---|
| `effective_from` | date | optional |  |
| `note` | string (≤2000 chars) | optional |  |

## POST /business-rules/{rule_id}/repeal — Repeal Business Rule

Body:

| field | type | | notes |
|---|---|---|---|
| `effective_thru` | date | optional |  |
| `note` | string (≤2000 chars) | optional |  |

## POST /business-rules/{rule_id}/visibility — Rescope Business Rule

Body:

| field | type | | notes |
|---|---|---|---|
| `visibility` | `internal` | `restricted` | `public` | required |  |
| `note` | string (≤2000 chars) | optional |  |
| `required_capability` | string (≤100 chars) | optional |  |

## POST /expense-claims — Create Expense Claim

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `validate_only` | query | boolean | no |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `employee_id` | string | required |  |
| `title` | string (≤200 chars) | required |  |
| `claim_date` | date | optional |  |
| `cost_center_id` | string | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `items` | array of objects (fields below) | optional |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number (≤9999999.99) | optional |  |
  | `attachment_id` | string | optional |  |
  | `budget_line_id` | string | optional |  |
  | `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
  | `claim_id` | string | optional |  |
  | `client` | string (≤200 chars) | optional |  |
  | `custom_fields` | object | optional |  |
  | `employee_id` | string | optional |  |
  | `expense_date` | date | optional |  |
  | `extracted_fields` | object | optional |  |
  | `invoice_number` | string (≤100 chars) | optional |  |
  | `invoice_type` | `vat_special` | `vat_general` | `vat_electronic` | `receipt` | `other` | optional |  |
  | `merchant` | string (≤200 chars) | optional |  |
  | `notes` | string (≤2000 chars) | optional |  |
  | `project_id` | string | optional |  |
  | `project_name_snapshot` | string (≤200 chars) | optional |  |
  | `tax_amount` | number (≥0.0, ≤9999999.99) | optional |  |
  | `vendor_id` | string | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `status` | string | optional |  |

## POST /expense-claims/{claim_id}/invoice — Raise Reimbursement Invoice

## POST /expense-claims/{claim_id}/restore — Restore Expense Claim

Body:

| field | type | | notes |
|---|---|---|---|
| `restored_by` | string (≤100 chars) | optional |  |

## POST /expense-claims/{claim_id}/save — Save Expense Claim

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `validate_only` | query | boolean | no |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `expected_revision` | string (≤64 chars) | required |  |
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `amount` | number | optional |  |
  | `attachment_id` | string | optional |  |
  | `budget_line_id` | string | optional |  |
  | `category` | string | optional |  |
  | `claim_id` | string | optional |  |
  | `client` | string | optional |  |
  | `custom_fields` | object | optional |  |
  | `employee_id` | string | optional |  |
  | `expense_date` | date | optional |  |
  | `extracted_fields` | object | optional |  |
  | `id` | string | optional | a live row to keep; absent = a new row |
  | `invoice_number` | string | optional |  |
  | `invoice_type` | `vat_special` | `vat_general` | `vat_electronic` | `receipt` | `other` | optional |  |
  | `merchant` | string | optional |  |
  | `notes` | string | optional |  |
  | `project_id` | string | optional |  |
  | `project_name_snapshot` | string | optional |  |
  | `tax_amount` | number | optional |  |
  | `vendor_id` | string | optional |  |
| `claim_date` | date | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `source_report_text` | string (≤10000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /expense-claims/{claim_id}/submit — Submit Expense Claim

Body:

| field | type | | notes |
|---|---|---|---|
| `source` | `web` | `api` | `ai` | `system` | optional |  |
| `submitted_by` | string | optional |  |

## POST /expense-items — Create Expense Item

Body:

| field | type | | notes |
|---|---|---|---|
| `amount` | number (≤9999999.99) | required |  |
| `claim_id` | string | required |  |
| `employee_id` | string | required |  |
| `expense_date` | date | required |  |
| `attachment_id` | string | optional |  |
| `budget_line_id` | string | optional |  |
| `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `client` | string (≤200 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `extracted_fields` | object | optional |  |
| `invoice_number` | string (≤100 chars) | optional |  |
| `invoice_type` | `vat_special` | `vat_general` | `vat_electronic` | `receipt` | `other` | optional |  |
| `merchant` | string (≤200 chars) | optional |  |
| `notes` | string (≤2000 chars) | optional |  |
| `project_id` | string | optional |  |
| `project_name_snapshot` | string (≤200 chars) | optional |  |
| `tax_amount` | number (≥0.0, ≤9999999.99) | optional |  |
| `vendor_id` | string | optional |  |

## POST /projects — Create Project

Body:

| field | type | | notes |
|---|---|---|---|
| `project_name` | string (≤200 chars) | required |  |
| `client` | string (≤200 chars) | optional |  |
| `contract_id` | string | optional |  |
| `customer_id` | string | optional |  |
| `end_date` | date | optional |  |
| `metadata` | object | optional |  |
| `opportunity_id` | string | optional |  |
| `owner_employee_id` | string | optional |  |
| `project_code` | string (≤64 chars) | optional |  |
| `start_date` | date | optional |  |
| `status` | string (≤50 chars) | optional |  |

## POST /type-options — Create Type Option

Body:

| field | type | | notes |
|---|---|---|---|
| `family` | string | required |  |
| `name` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
| `description` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /vendors — Create Vendor

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤200 chars) | required |  |
| `contact` | string (≤200 chars) | optional |  |
| `email` | string (≤320 chars) | optional |  |
| `metadata` | object | optional |  |
| `phone` | string (≤50 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `tax_id` | string (≤64 chars) | optional |  |
| `vendor_code` | string (≤64 chars) | optional |  |

## POST /vendors/bulk — Bulk Upsert Vendors

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `name` | string (≤200 chars) | required |  |
  | `vendor_code` | string (≤64 chars) | required |  |
  | `contact` | string (≤200 chars) | optional |  |
  | `email` | string (≤320 chars) | optional |  |
  | `metadata` | object | optional |  |
  | `phone` | string (≤50 chars) | optional |  |
  | `status` | `active` | `archived` | optional |  |
  | `tax_id` | string (≤64 chars) | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |
