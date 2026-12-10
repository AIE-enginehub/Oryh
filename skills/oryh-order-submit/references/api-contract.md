<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-order-submit: API contract

Every endpoint this skill names, with the parameters the server actually
accepts. Paths are relative to the API root. Responses are `{data, meta}` and
lists page with `page`/`size` (see the conventions in this skill).

## DELETE /business-rules/{rule_id}

Delete Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `rule_id` | path | string | yes |  |
| `reason` | query | string (≤500 chars) | no |  |

## DELETE /customer-contacts/{contact_id}

Delete Customer Contact

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `contact_id` | path | string | yes |  |

## DELETE /customer-products/{customer_product_id}

Delete Customer Product

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_product_id` | path | string | yes |  |

## DELETE /customers/{customer_id}

Delete Customer

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_id` | path | string | yes |  |

## DELETE /external-document-links/{link_id}

Delete External Document Link

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `link_id` | path | string | yes |  |

## DELETE /external-product-maps/{map_id}

Delete External Product Map

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `map_id` | path | string | yes |  |

## DELETE /product-skus/{sku_id}

Delete Product Sku

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `sku_id` | path | string | yes |  |

## DELETE /sales-order-adjustments/{adjustment_id}

Delete Sales Order Adjustment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `adjustment_id` | path | string | yes |  |

## DELETE /sales-order-items/{item_id}

Delete Sales Order Item

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `item_id` | path | string | yes |  |

## DELETE /sales-orders/{order_id}

Delete Sales Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /sales-quotations/{quotation_id}

Delete Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `delete_reason` | string (≤2000 chars) | optional |  |
| `deleted_by` | string (≤100 chars) | optional |  |

## DELETE /shipments/{shipment_id}

Delete Shipment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `shipment_id` | path | string | yes |  |

## DELETE /stores/{store_id}

Delete Store

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `store_id` | path | string | yes |  |

## GET /business-rules

List Business Rules

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `kind` | query | string | no |  |
| `entity_kind` | query | string | no |  |
| `object_type` | query | string | no |  |
| `name` | query | string | no |  |
| `code` | query | string | no |  |
| `category` | query | string | no |  |
| `status` | query | string | no |  |
| `visibility` | query | string | no |  |
| `in_force_on` | query | date | no |  |
| `keyword` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `effective_from_from` | query | date | no | rows whose effective_from is on or after this |
| `effective_from_thru` | query | date | no | rows whose effective_from is on or before this |
| `effective_thru_from` | query | date | no | rows whose effective_thru is on or after this |
| `effective_thru_thru` | query | date | no | rows whose effective_thru is on or before this |
| `published_at_from` | query | date-time | no | rows whose published_at is at or after this |
| `published_at_thru` | query | date-time | no | rows whose published_at is at or before this |
| `attachment_id` | query | string | no |  |
| `owner_employee_id` | query | string | no |  |
| `supersedes_id` | query | string | no |  |
| `origin` | query | string | no |  |

## GET /business-rules/{rule_id}

Get Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `rule_id` | path | string | yes |  |

## GET /business-rules/{rule_id}/attachments/{attachment_id}/content

Get Business Rule Attachment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `rule_id` | path | string | yes |  |
| `attachment_id` | path | string | yes |  |

## GET /customer-contacts

List Customer Contacts

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_id` | query | string | no |  |
| `phone` | query | string | no |  |
| `status` | query | string | no |  |
| `keyword` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |

## GET /customer-contacts/{contact_id}

Get Customer Contact

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `contact_id` | path | string | yes |  |

## GET /customer-products

List Customer Products

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `product_id` | query | string | no |  |
| `customer_id` | query | string | no |  |
| `customer_product_code` | query | string | no |  |
| `status` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `currency` | query | string | no |  |

## GET /customer-products/{customer_product_id}

Get Customer Product

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_product_id` | path | string | yes |  |

## GET /customers

List Customers

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `keyword` | query | string | no |  |
| `tax_id` | query | string | no |  |
| `phone` | query | string | no |  |
| `customer_kind` | query | string | no |  |
| `customer_type` | query | string | no |  |
| `geo_id` | query | string | no |  |
| `territory_id` | query | string | no |  |
| `owner_employee_id` | query | string | no |  |
| `status` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |

## GET /customers/{customer_id}

Get Customer

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_id` | path | string | yes |  |

## GET /customers/{customer_id}/detail

Get Customer Detail

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_id` | path | string | yes |  |

## GET /customers/{customer_id}/relations

List Customer Relations Of

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_id` | path | string | yes |  |

## GET /employees

List Employees

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `keyword` | query | string | no |  |
| `status` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `hire_date_from` | query | date | no | rows whose hire_date is on or after this |
| `hire_date_thru` | query | date | no | rows whose hire_date is on or before this |

## GET /employees/{employee_id}

Get Employee

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `employee_id` | path | string | yes |  |

## GET /external-document-links

List External Document Links

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `source` | query | string | no |  |
| `external_kind` | query | string | no |  |
| `external_no` | query | string | no |  |
| `entity_type` | query | string | no |  |
| `entity_id` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |

## GET /external-document-links/{link_id}

Get External Document Link

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `link_id` | path | string | yes |  |

## GET /external-product-maps

List External Product Maps

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `source` | query | string | no |  |
| `external_product_id` | query | string | no |  |
| `external_name` | query | string | no |  |
| `external_sku_id` | query | string | no |  |
| `product_id` | query | string | no |  |
| `keyword` | query | string | no |  |
| `at` | query | date | no | Resolve the map AS OF this date — rows whose [effective_from, effective_to) window covers it, null bounds open. This is THE translation query: pass the ORDER's date, because a listing that swapped products means different things on different days. Without an explicit status filter, `at` returns live rows only — an archived (withdrawn) pairing never described the listing. |
| `status` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `effective_from_from` | query | date | no | rows whose effective_from is on or after this |
| `effective_from_thru` | query | date | no | rows whose effective_from is on or before this |
| `effective_to_from` | query | date | no | rows whose effective_to is on or after this |
| `effective_to_thru` | query | date | no | rows whose effective_to is on or before this |
| `sku_id` | query | string | no |  |

## GET /external-product-maps/{map_id}

Get External Product Map

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `map_id` | path | string | yes |  |

## GET /price-candidates

Get Price Candidates

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `product_id` | query | string | yes |  |
| `sku_id` | query | string | no |  |
| `quantity` | query | number | no | the line's quantity; a return's is negative |
| `customer_id` | query | string | no |  |
| `sales_channel_id` | query | string | no |  |
| `store_id` | query | string | no | brings its sales channel when none is given |
| `currency` | query | string (≤3 chars) | no |  |
| `on` | query | date | no | default: today |

## GET /product-matches

Match Products By Title

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `title` | query | string (≤300 chars) | yes |  |
| `limit` | query | integer (≥1, ≤20) | no |  |

## GET /product-skus

List Product Skus

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `product_id` | query | string | no |  |
| `sku_code` | query | string | no |  |
| `status` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |

## GET /product-skus/{sku_id}

Get Product Sku

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `sku_id` | path | string | yes |  |

## GET /sales-order-adjustments

List Sales Order Adjustments

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | query | string | no |  |
| `order_item_id` | query | string | no |  |
| `adjustment_type` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |

## GET /sales-order-adjustments/{adjustment_id}

Get Sales Order Adjustment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `adjustment_id` | path | string | yes |  |

## GET /sales-order-items

List Sales Order Items

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | query | string | no |  |
| `product_id` | query | string | no |  |
| `sku_id` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `promised_date_from` | query | date | no | rows whose promised_date is on or after this |
| `promised_date_thru` | query | date | no | rows whose promised_date is on or before this |
| `attachment_id` | query | string | no |  |

## GET /sales-order-items/{item_id}

Get Sales Order Item

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `item_id` | path | string | yes |  |

## GET /sales-order-items/{item_id}/attributions

List Sales Order Item Attributions For Item

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `item_id` | path | string | yes |  |

## GET /sales-orders

List Sales Orders

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `store_id` | query | string | no |  |
| `employee_id` | query | string | no |  |
| `customer_id` | query | string | no |  |
| `billing_account_id` | query | string | no |  |
| `quotation_id` | query | string | no |  |
| `order_no` | query | string | no |  |
| `order_kind` | query | string | no |  |
| `original_order_id` | query | string | no |  |
| `supersedes_order_id` | query | string | no |  |
| `opportunity_id` | query | string | no |  |
| `status` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `without_open_todo` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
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
| `contract_id` | query | string | no |  |
| `currency` | query | string | no |  |
| `project_id` | query | string | no |  |

## GET /sales-orders/{order_id}

Get Sales Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |
| `include_deleted` | query | boolean | no |  |

## GET /sales-orders/{order_id}/attachments/{attachment_id}/content

Get Sales Order Attachment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |
| `attachment_id` | path | string | yes |  |

## GET /sales-orders/{order_id}/detail

Get Sales Order Detail

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |
| `include_deleted` | query | boolean | no |  |

## GET /sales-orders/{order_id}/points-redemptions

List Points Redemptions

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

## GET /sales-quotations

List Sales Quotations

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `employee_id` | query | string | no |  |
| `customer_id` | query | string | no |  |
| `opportunity_id` | query | string | no |  |
| `quote_number` | query | string | no |  |
| `valid_before` | query | date | no |  |
| `status` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `without_open_todo` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `closed_at_from` | query | date-time | no | rows whose closed_at is at or after this |
| `closed_at_thru` | query | date-time | no | rows whose closed_at is at or before this |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `quote_date_from` | query | date | no | rows whose quote_date is on or after this |
| `quote_date_thru` | query | date | no | rows whose quote_date is on or before this |
| `sent_at_from` | query | date-time | no | rows whose sent_at is at or after this |
| `sent_at_thru` | query | date-time | no | rows whose sent_at is at or before this |
| `submitted_at_from` | query | date-time | no | rows whose submitted_at is at or after this |
| `submitted_at_thru` | query | date-time | no | rows whose submitted_at is at or before this |
| `valid_until_from` | query | date | no | rows whose valid_until is on or after this |
| `valid_until_thru` | query | date | no | rows whose valid_until is on or before this |
| `currency` | query | string | no |  |
| `project_id` | query | string | no |  |
| `revision_of_id` | query | string | no |  |

## GET /sales-quotations/{quotation_id}

Get Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |
| `include_deleted` | query | boolean | no |  |

## GET /sales-quotations/{quotation_id}/attachments/{attachment_id}/content

Get Sales Quotation Attachment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |
| `attachment_id` | path | string | yes |  |

## GET /sales-quotations/{quotation_id}/detail

Get Sales Quotation Detail

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |
| `include_deleted` | query | boolean | no |  |

## GET /shipments

List Shipments

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `direction` | query | string | no |  |
| `sales_order_id` | query | string | no |  |
| `purchase_order_id` | query | string | no |  |
| `shipment_no` | query | string | no |  |
| `tracking_no` | query | string | no |  |
| `status` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `expected_date_from` | query | date | no | rows whose expected_date is on or after this |
| `expected_date_thru` | query | date | no | rows whose expected_date is on or before this |
| `received_at_from` | query | date-time | no | rows whose received_at is at or after this |
| `received_at_thru` | query | date-time | no | rows whose received_at is at or before this |
| `shipped_at_from` | query | date-time | no | rows whose shipped_at is at or after this |
| `shipped_at_thru` | query | date-time | no | rows whose shipped_at is at or before this |
| `stock_posted_at_from` | query | date-time | no | rows whose stock_posted_at is at or after this |
| `stock_posted_at_thru` | query | date-time | no | rows whose stock_posted_at is at or before this |
| `picklist_id` | query | string | no |  |

## GET /shipments/{shipment_id}

Get Shipment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `shipment_id` | path | string | yes |  |

## GET /stores

List Stores

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `channel` | query | string | no |  |
| `source` | query | string | no |  |
| `status` | query | string | no |  |
| `keyword` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `sales_channel_id` | query | string | no |  |

## GET /stores/{store_id}

Get Store

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `store_id` | path | string | yes |  |

## GET /todos

List Todos

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `employee_id` | query | string | no |  |
| `status` | query | string | no |  |
| `entity_type` | query | string | no |  |
| `entity_id` | query | string | no |  |
| `due_before` | query | date-time | no |  |
| `include` | query | string | no |  |
| `keyword` | query | string | no |  |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `completed_at_from` | query | date-time | no | rows whose completed_at is at or after this |
| `completed_at_thru` | query | date-time | no | rows whose completed_at is at or before this |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `due_at_from` | query | date-time | no | rows whose due_at is at or after this |
| `due_at_thru` | query | date-time | no | rows whose due_at is at or before this |
| `todo_type` | query | string | no |  |

## GET /todos/{todo_id}

Get Todo

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `todo_id` | path | string | yes |  |

## GET /type-options

List Type Options

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `family` | query | string | no |  |
| `status` | query | string | no |  |

## PATCH /business-rules/{rule_id}

Update Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `rule_id` | path | string | yes |  |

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

## PATCH /customer-contacts/{contact_id}

Update Customer Contact

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `contact_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `email` | string (≤320 chars) | optional |  |
| `is_primary` | boolean | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤100 chars) | optional |  |
| `phone` | string (≤50 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `title` | string (≤100 chars) | optional |  |
| `wechat` | string (≤100 chars) | optional |  |

## PATCH /customer-products/{customer_product_id}

Update Customer Product

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_product_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `agreed_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `customer_product_code` | string (≤64 chars) | optional |  |
| `customer_product_name` | string (≤200 chars) | optional |  |
| `metadata` | object | optional |  |
| `min_order_quantity` | number (≤9999999.99) | optional |  |
| `order_increment` | number (≤9999999.99) | optional |  |
| `status` | `active` | `archived` | optional |  |

## PATCH /customers/{customer_id}

Update Customer

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `customer_id` | path | string | yes |  |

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

## PATCH /external-product-maps/{map_id}

Update External Product Map

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `map_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `effective_from` | date | optional |  |
| `effective_to` | date | optional |  |
| `external_name` | string (≤200 chars) | optional |  |
| `metadata` | object | optional |  |
| `quantity` | number (≤9999999.99) | optional |  |
| `sku_id` | string | optional |  |
| `status` | `active` | `archived` | optional |  |

## PATCH /product-skus/{sku_id}

Update Product Sku

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `sku_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `list_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `metadata` | object | optional |  |
| `sku_code` | string (≤64 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `variant_attrs` | object | optional |  |

## PATCH /sales-order-adjustments/{adjustment_id}

Update Sales Order Adjustment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `adjustment_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `adjustment_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | optional |  |
| `amount` | number (≥-9999999.99, ≤9999999.99) | optional |  |
| `description` | string (≤500 chars) | optional |  |
| `metadata` | object | optional |  |
| `order_item_id` | string | optional |  |
| `source_percentage` | number (≥0.0, ≤100.0) | optional |  |

## PATCH /sales-order-items/{item_id}

Update Sales Order Item

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `item_id` | path | string | yes |  |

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

## PATCH /sales-orders/{order_id}

Update Sales Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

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

## PATCH /sales-quotations/{quotation_id}

Update Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |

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

## PATCH /shipments/{shipment_id}

Update Shipment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `shipment_id` | path | string | yes |  |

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

## PATCH /stores/{store_id}

Update Store

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `store_id` | path | string | yes |  |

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

## PATCH /todos/{todo_id}

Update Todo

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `todo_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `completed_by` | string (≤100 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `due_at` | date-time | optional |  |
| `status` | `open` | `completed` | `cancelled` | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /business-rules

Create Business Rule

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

## POST /business-rules/publish

Publish Business Rule Now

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

## POST /business-rules/{rule_id}/publish

Publish Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `rule_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `effective_from` | date | optional |  |
| `note` | string (≤2000 chars) | optional |  |

## POST /business-rules/{rule_id}/repeal

Repeal Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `rule_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `effective_thru` | date | optional |  |
| `note` | string (≤2000 chars) | optional |  |

## POST /business-rules/{rule_id}/visibility

Rescope Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `rule_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `visibility` | `internal` | `restricted` | `public` | required |  |
| `note` | string (≤2000 chars) | optional |  |
| `required_capability` | string (≤100 chars) | optional |  |

## POST /customer-contacts

Create Customer Contact

Body:

| field | type | | notes |
|---|---|---|---|
| `customer_id` | string | required |  |
| `name` | string (≤100 chars) | required |  |
| `email` | string (≤320 chars) | optional |  |
| `is_primary` | boolean | optional |  |
| `metadata` | object | optional |  |
| `phone` | string (≤50 chars) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `title` | string (≤100 chars) | optional |  |
| `wechat` | string (≤100 chars) | optional |  |

## POST /customer-products

Create Customer Product

Body:

| field | type | | notes |
|---|---|---|---|
| `customer_id` | string | required |  |
| `product_id` | string | required |  |
| `agreed_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `customer_product_code` | string (≤64 chars) | optional |  |
| `customer_product_name` | string (≤200 chars) | optional |  |
| `metadata` | object | optional |  |
| `min_order_quantity` | number (≤9999999.99) | optional |  |
| `order_increment` | number (≤9999999.99) | optional |  |
| `status` | `active` | `archived` | optional |  |

## POST /customers

Create Customer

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

## POST /customers/bulk

Bulk Upsert Customers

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

## POST /external-document-links

Create External Document Link

Body:

| field | type | | notes |
|---|---|---|---|
| `entity_id` | string | required |  |
| `entity_type` | string (≤100 chars) | required |  |
| `external_kind` | string (≤50 chars) | required |  |
| `external_no` | string (≤128 chars) | required |  |
| `source` | string (≤50 chars) | required |  |
| `metadata` | object | optional |  |
| `split` | boolean | optional |  |

## POST /external-product-maps

Create External Product Map

Body:

| field | type | | notes |
|---|---|---|---|
| `product_id` | string | required |  |
| `source` | string (≤50 chars) | required |  |
| `effective_from` | date | optional |  |
| `effective_to` | date | optional |  |
| `external_name` | string (≤200 chars) | optional |  |
| `external_product_id` | string (≤128 chars) | optional |  |
| `external_sku_id` | string (≤128 chars) | optional |  |
| `metadata` | object | optional |  |
| `quantity` | number (≤9999999.99) | optional |  |
| `sku_id` | string | optional |  |
| `status` | `active` | `archived` | optional |  |

## POST /external-product-maps/resolve

Resolve External Products

Body:

| field | type | | notes |
|---|---|---|---|
| `listings` | array of objects (fields below) | required |  |
| ↳ each `listings[]` item: | | | |
  | `at` | date | optional |  |
  | `external_name` | string (≤300 chars) | optional |  |
  | `external_product_id` | string (≤128 chars) | optional |  |
  | `external_sku_id` | string (≤128 chars) | optional |  |
| `source` | string (≤50 chars) | required |  |
| `at` | date | optional |  |
| `candidate_limit` | integer (≥1.0, ≤10.0) | optional |  |
| `with_candidates` | boolean | optional |  |

## POST /product-skus

Create Product Sku

Body:

| field | type | | notes |
|---|---|---|---|
| `product_id` | string | required |  |
| `list_price` | number (≥0.0, ≤9999999.99) | optional |  |
| `metadata` | object | optional |  |
| `sku_code` | string (≤64 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `variant_attrs` | object | optional |  |

## POST /sales-order-adjustments

Create Sales Order Adjustment

Body:

| field | type | | notes |
|---|---|---|---|
| `adjustment_type` | string (pattern `^[a-z][a-z0-9_]{0,49}$`) | required |  |
| `amount` | number (≥-9999999.99, ≤9999999.99) | required |  |
| `order_id` | string | required |  |
| `description` | string (≤500 chars) | optional |  |
| `metadata` | object | optional |  |
| `order_item_id` | string | optional |  |
| `source_percentage` | number (≥0.0, ≤100.0) | optional |  |

## POST /sales-order-items

Create Sales Order Item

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

## POST /sales-orders

Create Sales Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `validate_only` | query | boolean | no |  |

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

## POST /sales-orders/bulk

Bulk Import Sales Orders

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

## POST /sales-orders/{order_id}/redeem-points

Redeem Points

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `billing_account_id` | string | required |  |
| `discount_amount` | number (≤9999999.99) | required |  |
| `points` | number (≤999999999.99) | required |  |
| `description` | string (≤500 chars) | optional |  |
| `order_item_id` | string | optional |  |

## POST /sales-orders/{order_id}/release

Release Stock For Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `description` | string (≤500 chars) | optional |  |
| `lines` | array of objects (fields below) | optional |  |

## POST /sales-orders/{order_id}/reserve

Reserve Stock For Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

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

## POST /sales-orders/{order_id}/restore

Restore Sales Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `restored_by` | string (≤100 chars) | optional |  |

## POST /sales-orders/{order_id}/restore-points

Restore Points

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `description` | string (≤500 chars) | optional |  |
| `entry_id` | string | optional |  |
| `expires_at` | date-time | optional |  |
| `points` | number (≥0.0, ≤999999999.99) | optional |  |
| `remove_discount` | boolean | optional |  |

## POST /sales-orders/{order_id}/revise

Revise Sales Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `reason` | string (≤2000 chars) | optional |  |

## POST /sales-orders/{order_id}/save

Save Sales Order Lines

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |
| `validate_only` | query | boolean | no |  |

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

## POST /sales-orders/{order_id}/submit

Submit Sales Order

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `order_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `source` | `web` | `api` | `ai` | `system` | optional |  |
| `submitted_by` | string | optional |  |

## POST /sales-quotations

Create Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `validate_only` | query | boolean | no |  |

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

## POST /sales-quotations/bulk

Bulk Import Sales Quotations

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

## POST /sales-quotations/{quotation_id}/close

Close Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `outcome` | `accepted` | `declined` | `expired` | required |  |
| `closed_by` | string | optional |  |
| `outcome_note` | string (≤2000 chars) | optional |  |
| `source` | `web` | `api` | `ai` | `system` | optional |  |

## POST /sales-quotations/{quotation_id}/restore

Restore Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `restored_by` | string (≤100 chars) | optional |  |

## POST /sales-quotations/{quotation_id}/revise

Revise Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `reason` | string (≤2000 chars) | optional |  |
| `revised_by` | string | optional |  |
| `source` | `web` | `api` | `ai` | `system` | optional |  |

## POST /sales-quotations/{quotation_id}/save

Save Sales Quotation Lines

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |
| `validate_only` | query | boolean | no |  |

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

## POST /sales-quotations/{quotation_id}/send

Send Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `sent_at` | date-time | optional |  |
| `sent_by` | string | optional |  |
| `source` | `web` | `api` | `ai` | `system` | optional |  |

## POST /sales-quotations/{quotation_id}/submit

Submit Sales Quotation

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `quotation_id` | path | string | yes |  |

Body:

| field | type | | notes |
|---|---|---|---|
| `source` | `web` | `api` | `ai` | `system` | optional |  |
| `submitted_by` | string | optional |  |

## POST /shipments

Create Shipment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `validate_only` | query | boolean | no |  |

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

## POST /shipments/{shipment_id}/post-stock

Post Shipment Stock

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `shipment_id` | path | string | yes |  |

## POST /shipments/{shipment_id}/restore

Restore Shipment

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `shipment_id` | path | string | yes |  |

## POST /shipments/{shipment_id}/save

Save Shipment Lines

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `shipment_id` | path | string | yes |  |
| `validate_only` | query | boolean | no |  |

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

## POST /stores

Create Store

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

## POST /todos

Create Todo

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

## POST /todos/bulk

Bulk Create Todos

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

## PUT /sales-order-items/{item_id}/attributions

Put Sales Order Item Attributions

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `item_id` | path | string | yes |  |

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
