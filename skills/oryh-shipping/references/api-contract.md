<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-shipping: API contract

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
| `entity_id` | query | string | no |  |
| `entity_type` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `page` | query | integer (≥1) | no |  |
| `sales_order_id` | query | string | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `status` | query | string | no |  |
| `validate_only` | query | boolean | no |  |

## DELETE /business-objects/{business_object_id} — Delete Business Object

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /business-rules/{rule_id} — Delete Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `reason` | query | string (≤500 chars) | no |  |

## DELETE /inventory-items/{item_id} — Delete Inventory Item

## DELETE /picklists/{picklist_id} — Delete Picklist

## DELETE /purchase-orders/{po_id} — Delete Purchase Order

## DELETE /sales-orders/{order_id} — Delete Sales Order

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /shipment-items/{item_id} — Delete Shipment Item

## DELETE /shipments/{shipment_id} — Delete Shipment

## DELETE /stores/{store_id} — Delete Store

## GET /business-objects — List Business Objects
Shared query: `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `object_type`, `payload_match`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `without_open_todo` | query | boolean | no |  |

## GET /business-objects/{business_object_id} — Get Business Object
Shared query: `include_deleted`

## GET /business-objects/{business_object_id}/detail — Get Business Object Detail
Shared query: `include_deleted`

## GET /business-rules — List Business Rules
Shared query: `status`, `keyword`, `include_deleted`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `kind`, `entity_kind`, `object_type`, `name`, `code`, `category`, `visibility`, `attachment_id`, `owner_employee_id`, `supersedes_id`, `origin`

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

## GET /employees/{employee_id}/pay-history — Get Employee Pay History
Optional string query: `component`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `in_force_on` | query | date | no |  |

## GET /employees/{employee_id}/todos — List Employee Todos
Shared query: `status`, `entity_type`, `entity_id`, `keyword`, `page`, `size`, `order_by`

## GET /fulfilment-backlog — List Fulfilment Backlog
Shared query: `employee_id`
Optional string query: `store_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `min_days_waiting` | query | integer (≥0) | no |  |

## GET /inventory-item-details — List Inventory Item Details
Shared query: `entity_type`, `entity_id`, `sales_order_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `inventory_item_id`, `reason`, `purchase_order_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `include_archived_items` | query | boolean | no |  |
| `effective_at_from` | query | date-time | no | rows whose effective_at is at or after this |
| `effective_at_thru` | query | date-time | no | rows whose effective_at is at or before this |

## GET /inventory-items — List Inventory Items
Shared query: `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`
Optional string query: `product_id`, `sku_id`, `facility`, `lot_id`, `facility_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `expire_date_from` | query | date | no | rows whose expire_date is on or after this |
| `expire_date_thru` | query | date | no | rows whose expire_date is on or before this |
| `received_at_from` | query | date-time | no | rows whose received_at is at or after this |
| `received_at_thru` | query | date-time | no | rows whose received_at is at or before this |

## GET /inventory-items/{item_id} — Get Inventory Item

## GET /picklists — List Picklists
Shared query: `sales_order_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `facility_id`

## GET /picklists/{picklist_id} — Get Picklist

## GET /purchase-orders — List Purchase Orders
Shared query: `employee_id`, `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`
Optional string query: `vendor_id`, `billing_account_id`, `po_number`, `order_kind`, `original_order_id`, `contract_id`, `project_id`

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
Shared query: `employee_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`, `currency`
Optional string query: `store_id`, `customer_id`, `billing_account_id`, `quotation_id`, `order_no`, `order_kind`, `original_order_id`, `supersedes_order_id`, `opportunity_id`, `contract_id`, `project_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `without_open_todo` | query | boolean | no |  |
| `order_date_from` | query | date | no | rows whose order_date is on or after this |
| `order_date_thru` | query | date | no | rows whose order_date is on or before this |
| `promised_date_from` | query | date | no | rows whose promised_date is on or after this |
| `promised_date_thru` | query | date | no | rows whose promised_date is on or before this |
| `shipped_at_from` | query | date-time | no | rows whose shipped_at is at or after this |
| `shipped_at_thru` | query | date-time | no | rows whose shipped_at is at or before this |
| `signed_at_from` | query | date-time | no | rows whose signed_at is at or after this |
| `signed_at_thru` | query | date-time | no | rows whose signed_at is at or before this |
| `submitted_at_from` | query | date-time | no | rows whose submitted_at is at or after this |
| `submitted_at_thru` | query | date-time | no | rows whose submitted_at is at or before this |

## GET /sales-orders/{order_id} — Get Sales Order
Shared query: `include_deleted`

## GET /sales-orders/{order_id}/attachments/{attachment_id}/content — Get Sales Order Attachment

## GET /sales-orders/{order_id}/detail — Get Sales Order Detail
Shared query: `include_deleted`

## GET /sales-orders/{order_id}/points-redemptions — List Points Redemptions

## GET /shipment-items — List Shipment Items
Shared query: `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `shipment_id`, `product_id`, `inventory_item_id`, `sku_id`

## GET /shipments — List Shipments
Shared query: `sales_order_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `direction`, `purchase_order_id`, `shipment_no`, `tracking_no`, `picklist_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `expected_date_from` | query | date | no | rows whose expected_date is on or after this |
| `expected_date_thru` | query | date | no | rows whose expected_date is on or before this |
| `received_at_from` | query | date-time | no | rows whose received_at is at or after this |
| `received_at_thru` | query | date-time | no | rows whose received_at is at or before this |
| `shipped_at_from` | query | date-time | no | rows whose shipped_at is at or after this |
| `shipped_at_thru` | query | date-time | no | rows whose shipped_at is at or before this |
| `stock_posted_at_from` | query | date-time | no | rows whose stock_posted_at is at or after this |
| `stock_posted_at_thru` | query | date-time | no | rows whose stock_posted_at is at or before this |

## GET /shipments/{shipment_id} — Get Shipment

## GET /stores — List Stores
Shared query: `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `channel`, `source`, `sales_channel_id`

## GET /stores/{store_id} — Get Store

## GET /todos — List Todos
Shared query: `employee_id`, `status`, `entity_type`, `entity_id`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `include`, `todo_type`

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

## PATCH /business-objects/{business_object_id} — Update Business Object

Body:

| field | type | | notes |
|---|---|---|---|
| `created_by` | string (≤100 chars) | optional |  |
| `object_type` | string (≤100 chars) | optional |  |
| `payload` | object | optional |  |
| `source_text` | string (≤10000 chars) | optional |  |
| `status` | string | optional |  |
| `summary` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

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

## PATCH /inventory-items/{item_id} — Update Inventory Item

Body:

| field | type | | notes |
|---|---|---|---|
| `bin_number` | string (≤64 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `expire_date` | date | optional |  |
| `facility` | string (≤100 chars) | optional |  |
| `facility_id` | string | optional |  |
| `lot_id` | string (≤64 chars) | optional |  |
| `metadata` | object | optional |  |
| `received_at` | date-time | optional |  |
| `status` | `active` | `archived` | optional |  |
| `unit_cost` | number (≥0.0, ≤9999999.99) | optional |  |

## PATCH /picklists/{picklist_id} — Update Picklist

Body:

| field | type | | notes |
|---|---|---|---|
| `custom_fields` | object | optional |  |
| `facility_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `sales_order_id` | string | optional |  |
| `status` | string (≤50 chars) | optional |  |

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

## PATCH /shipment-items/{item_id} — Update Shipment Item

Body:

| field | type | | notes |
|---|---|---|---|
| `description` | string (≤500 chars) | optional |  |
| `inventory_item_id` | string | optional |  |
| `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
| `quantity` | number (≤9999999.99) | optional |  |
| `sku_id` | string | optional |  |

## PATCH /shipments/{shipment_id} — Update Shipment

Body:

| field | type | | notes |
|---|---|---|---|
| `address` | string (≤500 chars) | optional |  |
| `carrier` | string (≤100 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `expected_date` | date | optional |  |
| `facility` | string (≤100 chars) | optional |  |
| `purchase_order_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `sales_order_id` | string | optional |  |
| `status` | string (≤30 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `tracking_no` | string (≤100 chars) | optional |  |

## PATCH /stores/{store_id} — Update Store

Body:

| field | type | | notes |
|---|---|---|---|
| `address` | string (≤500 chars) | optional |  |
| `channel` | `offline` | `online` | optional |  |
| `channel_group` | string (≤100 chars) | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤100 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `sales_channel_id` | string | optional |  |
| `source` | string (≤50 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `store_code` | string (≤64 chars) | optional |  |
| `store_tier` | string (≤50 chars) | optional |  |
| `territory_id` | string | optional |  |

## PATCH /todos/{todo_id} — Update Todo

Body:

| field | type | | notes |
|---|---|---|---|
| `completed_by` | string (≤100 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `due_at` | date-time | optional |  |
| `status` | `open` | `completed` | `cancelled` | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /business-objects — Create Business Object

Body:

| field | type | | notes |
|---|---|---|---|
| `object_type` | string (≤100 chars) | required |  |
| `title` | string (≤200 chars) | required |  |
| `created_by` | string (≤100 chars) | optional |  |
| `payload` | object | optional |  |
| `source_text` | string (≤10000 chars) | optional |  |
| `status` | string | optional |  |
| `summary` | string (≤2000 chars) | optional |  |

## POST /business-objects/{object_id}/post-entries — Post Business Object Entries

## POST /business-objects/{object_id}/post-stock — Post Business Object Stock

## POST /business-objects/{business_object_id}/restore — Restore Business Object

Body:

| field | type | | notes |
|---|---|---|---|
| `restored_by` | string (≤100 chars) | optional |  |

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

## POST /inventory-items — Create Inventory Item

Body:

| field | type | | notes |
|---|---|---|---|
| `product_id` | string | required |  |
| `bin_number` | string (≤64 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `expire_date` | date | optional |  |
| `facility` | string (≤100 chars) | optional |  |
| `facility_id` | string | optional |  |
| `initial_description` | string (≤500 chars) | optional |  |
| `initial_quantity` | number (≥-9999999.99, ≤9999999.99) | optional |  |
| `initial_reason` | `initial` | `import_initial` | `import_override` | `received` | `issued` | `adjustment` | `damaged` | `returned` | `transfer` | `other` | `reserved` | `reservation_released` | `production` | optional |  |
| `lot_id` | string (≤64 chars) | optional |  |
| `metadata` | object | optional |  |
| `received_at` | date-time | optional |  |
| `sku_id` | string | optional |  |
| `status` | `active` | `archived` | optional |  |
| `unit_cost` | number (≥0.0, ≤9999999.99) | optional |  |

## POST /inventory-items/bulk — Bulk Upsert Inventory

Body:

| field | type | | notes |
|---|---|---|---|
| `rows` | array of objects (fields below) | required |  |
| ↳ each `rows[]` item: | | | |
  | `product_code` | string (≤64 chars) | required |  |
  | `quantity` | number (≥-9999999.99, ≤9999999.99) | required |  |
  | `bin_number` | string (≤64 chars) | optional |  |
  | `description` | string (≤500 chars) | optional |  |
  | `expire_date` | date | optional |  |
  | `facility` | string (≤100 chars) | optional |  |
  | `lot_id` | string (≤64 chars) | optional |  |
  | `sku_code` | string (≤64 chars) | optional |  |
  | `unit_cost` | number (≥0.0, ≤9999999.99) | optional |  |
| `dry_run` | boolean | optional |  |
| `on_error` | `abort` | `skip` | optional |  |

## POST /picklists — Create Picklist
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `custom_fields` | object | optional |  |
| `facility_id` | string | optional |  |
| `items` | array of objects (fields below) | optional |  |
| ↳ each `items[]` item: | | | |
  | `inventory_item_id` | string | required |  |
  | `product_id` | string | required |  |
  | `quantity` | number (≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
  | `picked_quantity` | number (≥0.0, ≤9999999.99) | optional |  |
  | `sku_id` | string | optional |  |
| `picklist_no` | string (≤64 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `sales_order_id` | string | optional |  |
| `status` | string (≤50 chars) | optional |  |

## POST /picklists/{picklist_id}/restore — Restore Picklist

## POST /picklists/{picklist_id}/save — Save Picklist Lines
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `expected_revision` | string (≤64 chars) | required |  |
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `description` | string | optional |  |
  | `id` | string | optional | a live row to keep; absent = a new row |
  | `inventory_item_id` | string | optional |  |
  | `line_no` | integer | optional |  |
  | `picked_quantity` | number | optional |  |
  | `product_id` | string | optional |  |
  | `quantity` | number | optional |  |
  | `sku_id` | string | optional |  |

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

## POST /shipment-items — Create Shipment Item

Body:

| field | type | | notes |
|---|---|---|---|
| `product_id` | string | required |  |
| `quantity` | number (≤9999999.99) | required |  |
| `shipment_id` | string | required |  |
| `description` | string (≤500 chars) | optional |  |
| `inventory_item_id` | string | optional |  |
| `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
| `sku_id` | string | optional |  |

## POST /shipments — Create Shipment
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `direction` | `outbound` | `inbound` | required |  |
| `address` | string (≤500 chars) | optional |  |
| `carrier` | string (≤100 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `expected_date` | date | optional |  |
| `facility` | string (≤100 chars) | optional |  |
| `items` | array of objects (fields below) | optional |  |
| ↳ each `items[]` item: | | | |
  | `product_id` | string | required |  |
  | `quantity` | number (≤9999999.99) | required |  |
  | `description` | string (≤500 chars) | optional |  |
  | `inventory_item_id` | string | optional |  |
  | `line_no` | integer (≥1.0, ≤9999.0) | optional |  |
  | `sku_id` | string | optional |  |
| `picklist_id` | string | optional |  |
| `purchase_order_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `sales_order_id` | string | optional |  |
| `shipment_no` | string (≤64 chars) | optional |  |
| `status` | string (≤30 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `tracking_no` | string (≤100 chars) | optional |  |

## POST /shipments/{shipment_id}/post-stock — Post Shipment Stock

## POST /shipments/{shipment_id}/restore — Restore Shipment

## POST /shipments/{shipment_id}/save — Save Shipment Lines
Shared query: `validate_only`

Body:

| field | type | | notes |
|---|---|---|---|
| `expected_revision` | string (≤64 chars) | required |  |
| `items` | array of objects (fields below) | required |  |
| ↳ each `items[]` item: | | | |
  | `description` | string | optional |  |
  | `id` | string | optional | a live row to keep; absent = a new row |
  | `inventory_item_id` | string | optional |  |
  | `line_no` | integer | optional |  |
  | `product_id` | string | optional |  |
  | `quantity` | number | optional |  |
  | `sku_id` | string | optional |  |

## POST /stores — Create Store

Body:

| field | type | | notes |
|---|---|---|---|
| `channel` | `offline` | `online` | required |  |
| `name` | string (≤100 chars) | required |  |
| `address` | string (≤500 chars) | optional |  |
| `channel_group` | string (≤100 chars) | optional |  |
| `metadata` | object | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `sales_channel_id` | string | optional |  |
| `source` | string (≤50 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `store_code` | string (≤64 chars) | optional |  |
| `store_tier` | string (≤50 chars) | optional |  |
| `territory_id` | string | optional |  |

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
