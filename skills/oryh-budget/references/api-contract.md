<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-budget: API contract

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
| `budget_id` | query | string | no |  |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `include_deleted` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `owner_employee_id` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `status` | query | string | no |  |

## DELETE /budget-changes/{change_id} — Delete Budget Change

## DELETE /budgets/{budget_id} — Delete Budget

## DELETE /business-rules/{rule_id} — Delete Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `reason` | query | string (≤500 chars) | no |  |

## DELETE /sales-order-items/{item_id} — Delete Sales Order Item

## DELETE /type-options/{type_option_id} — Archive Type Option

## GET /budget-cash — Budget Cash
Optional string query: `income_budget_id`, `spend_budget_id`

## GET /budget-changes — List Budget Changes
Shared query: `budget_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `change_type`, `employee_id`, `source_budget_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `submitted_at_from` | query | date-time | no | rows whose submitted_at is at or after this |
| `submitted_at_thru` | query | date-time | no | rows whose submitted_at is at or before this |
| `posted_at_from` | query | date-time | no | rows whose posted_at is at or after this |
| `posted_at_thru` | query | date-time | no | rows whose posted_at is at or before this |

## GET /budget-changes/{change_id} — Get Budget Change

## GET /budget-entries — List Budget Entries
Shared query: `budget_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `budget_line_id`, `change_id`, `entry_type`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `period_month` | query | date | no |  |
| `period_month_from` | query | date | no | rows whose period_month is on or after this |
| `period_month_thru` | query | date | no | rows whose period_month is on or before this |

## GET /budget-impact — Budget Impact

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `entity_type` | query | string | yes |  |
| `entity_id` | query | string | yes |  |

## GET /budget-lines — List Budget Lines
Shared query: `budget_id`, `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `owner_employee_id`
Optional string query: `category`

## GET /budget-lines/{line_id}/availability — Budget Line Availability

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `amount` | query | number (≥0) | no |  |

## GET /budget-lines/{line_id}/documents — Budget Line Documents
Optional string query: `stage`

## GET /budgets — List Budgets
Shared query: `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `owner_employee_id`
Optional string query: `direction`, `budget_type`, `currency`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `period_start_from` | query | date | no | rows whose period_start is on or after this |
| `period_start_thru` | query | date | no | rows whose period_start is on or before this |
| `period_end_from` | query | date | no | rows whose period_end is on or after this |
| `period_end_thru` | query | date | no | rows whose period_end is on or before this |
| `activated_at_from` | query | date-time | no | rows whose activated_at is at or after this |
| `activated_at_thru` | query | date-time | no | rows whose activated_at is at or before this |
| `closed_at_from` | query | date-time | no | rows whose closed_at is at or after this |
| `closed_at_thru` | query | date-time | no | rows whose closed_at is at or before this |

## GET /budgets/{budget_id} — Get Budget

## GET /budgets/{budget_id}/execution — Budget Execution

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `by_month` | query | boolean | no |  |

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

## GET /sales-order-items — List Sales Order Items
Shared query: `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `order_id`, `product_id`, `sku_id`, `attachment_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `promised_date_from` | query | date | no | rows whose promised_date is on or after this |
| `promised_date_thru` | query | date | no | rows whose promised_date is on or before this |

## GET /sales-order-items/{item_id} — Get Sales Order Item

## GET /sales-order-items/{item_id}/attributions — List Sales Order Item Attributions For Item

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

## PATCH /budget-changes/{change_id} — Update Budget Change

Body:

| field | type | | notes |
|---|---|---|---|
| `change_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `custom_fields` | object | optional |  |
| `reason` | string (≤4000 chars) | optional |  |
| `status` | string (≤50 chars) | optional |  |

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

## PATCH /budgets/{budget_id} — Update Budget

Body:

| field | type | | notes |
|---|---|---|---|
| `budget_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `cost_center_id` | string | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `description` | string (≤4000 chars) | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `owner_employee_id` | string | optional |  |
| `period_end` | date | optional |  |
| `period_start` | date | optional |  |
| `status` | string (≤50 chars) | optional |  |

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

## PATCH /sales-order-items/{item_id} — Update Sales Order Item

Body:

| field | type | | notes |
|---|---|---|---|
| `amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
| `attachment_id` | string | optional |  |
| `attributions` | array of objects (fields below) | optional |  |
| `custom_fields` | object | optional |  |
| `is_gift` | boolean | optional |  |
| `line_no` | integer (≥1.0) | optional |  |
| `list_price_snapshot` | number (≥0.0, ≤9999999.99) | optional |  |
| `notes` | string (≤2000 chars) | optional |  |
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

## POST /budget-changes — Create Budget Change

Body:

| field | type | | notes |
|---|---|---|---|
| `budget_id` | string | required |  |
| `employee_id` | string | required |  |
| `lines` | array of objects (fields below) | required |  |
| ↳ each `lines[]` item: | | | |
  | `amount` | number (≥-999999999999.99, ≤999999999999.99) | required |  |
  | `period_month` | date | required |  |
  | `budget_line_id` | string | optional |  |
  | `line_code` | string (≤64 chars) | optional |  |
  | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
  | `note` | string (≤2000 chars) | optional |  |
| `reason` | string (≤4000 chars) | required |  |
| `change_no` | string (≤64 chars) | optional |  |
| `change_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `custom_fields` | object | optional |  |
| `source_budget_id` | string | optional |  |
| `status` | string (≤50 chars) | optional |  |

## POST /budget-changes/{change_id}/restore — Restore Budget Change

## POST /budget-changes/{change_id}/save — Save Budget Change Lines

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
  | `budget_line_id` | string | optional |  |
  | `id` | string | optional | a live row to keep; absent = a new row |
  | `line_code` | string | optional |  |
  | `line_no` | integer | optional |  |
  | `note` | string | optional |  |
  | `period_month` | date | optional |  |

## POST /budget-changes/{change_id}/submit — Submit Budget Change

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

## POST /budgets — Create Budget

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤200 chars) | required |  |
| `period_end` | date | required |  |
| `period_start` | date | required |  |
| `budget_no` | string (≤64 chars) | optional |  |
| `budget_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `cost_center_id` | string | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `description` | string (≤4000 chars) | optional |  |
| `direction` | `spend` | `income` | optional |  |
| `lines` | array of objects (fields below) | optional |  |
| ↳ each `lines[]` item: | | | |
  | `line_code` | string (≤64 chars) | required |  |
  | `name` | string (≤200 chars) | required |  |
  | `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
  | `description` | string (≤2000 chars) | optional |  |
  | `metadata` | object | optional |  |
  | `owner_employee_id` | string | optional |  |
  | `sort_order` | integer (≥0.0, ≤9999.0) | optional |  |
| `owner_employee_id` | string | optional |  |
| `status` | string (≤50 chars) | optional |  |

## POST /budgets/{budget_id}/close — Close Budget

## POST /budgets/{budget_id}/import — Import Budget Plan

Body:

| field | type | | notes |
|---|---|---|---|
| `employee_id` | string | required |  |
| `reason` | string (≤4000 chars) | required |  |
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `amount` | number (≤999999999999.99) | required |  |
  | `line_code` | string (≤64 chars) | required |  |
  | `period_month` | date | required |  |
  | `category` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
  | `name` | string (≤200 chars) | optional |  |
| `dry_run` | boolean | optional |  |
| `post` | boolean | optional |  |

## POST /budgets/{budget_id}/restore — Restore Budget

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

## POST /sales-order-items — Create Sales Order Item

Body:

| field | type | | notes |
|---|---|---|---|
| `order_id` | string | required |  |
| `quantity` | number (≥-9999999.99, ≤9999999.99) | required |  |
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
| `original_order_item_id` | string | optional |  |
| `preserve_amount_variance` | boolean | optional |  |
| `price_rule_id` | string | optional |  |
| `product_id` | string | optional |  |
| `product_name_snapshot` | string (≤200 chars) | optional |  |
| `promised_date` | date | optional |  |
| `sku_id` | string | optional |  |
| `spec` | string (≤200 chars) | optional |  |
| `tax_rate` | number (≥0.0, ≤100.0) | optional |  |
| `unit` | string (≤50 chars) | optional |  |
| `unit_price` | number (≥0.0, ≤9999999.99) | optional |  |

## POST /todos — Create Todo

Body:

| field | type | | notes |
|---|---|---|---|
| `employee_id` | string | required |  |
| `entity_id` | string | required |  |
| `entity_type` | `budget` | `budget_change` | `campaign` | `contract` | `employee_leave` | `event` | `expense_claim` | `invoice` | `lead` | `opportunity` | `payment` | `picklist` | `purchase_order` | `purchase_request` | `sales_order` | `sales_quotation` | `shipment` | `timesheet_header` | `approval_target` | `business_object` | `project` | required |  |
| `title` | string (≤200 chars) | required |  |
| `created_by` | string (≤100 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `due_at` | date-time | optional |  |
| `metadata` | object | optional |  |
| `status` | `open` | `completed` | `cancelled` | optional |  |
| `todo_type` | string (≤50 chars) | optional |  |

## POST /todos/bulk — Bulk Create Todos

Body:

| field | type | | notes |
|---|---|---|---|
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `employee_id` | string | required |  |
  | `entity_id` | string | required |  |
  | `entity_type` | `budget` | `budget_change` | `campaign` | `contract` | `employee_leave` | `event` | `expense_claim` | `invoice` | `lead` | `opportunity` | `payment` | `picklist` | `purchase_order` | `purchase_request` | `sales_order` | `sales_quotation` | `shipment` | `timesheet_header` | `approval_target` | `business_object` | `project` | required |  |
  | `title` | string (≤200 chars) | required |  |
  | `created_by` | string (≤100 chars) | optional |  |
  | `description` | string (≤2000 chars) | optional |  |
  | `due_at` | date-time | optional |  |
  | `metadata` | object | optional |  |
  | `status` | `open` | `completed` | `cancelled` | optional |  |
  | `todo_type` | string (≤50 chars) | optional |  |
| `on_error` | `abort` | `skip` | optional |  |

## POST /type-options — Create Type Option

Body:

| field | type | | notes |
|---|---|---|---|
| `family` | string | required |  |
| `name` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
| `description` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

## PUT /sales-order-items/{item_id}/attributions — Put Sales Order Item Attributions

Body:

| field | type | | notes |
|---|---|---|---|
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
