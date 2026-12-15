<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-crm: API contract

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
| `campaign_id` | query | string | no |  |
| `contact_id` | query | string | no |  |
| `created_at_from` | query | date-time | no | rows whose created_at is at or after this |
| `created_at_thru` | query | date-time | no | rows whose created_at is at or before this |
| `customer_id` | query | string | no |  |
| `employee_id` | query | string | no |  |
| `entity_id` | query | string | no |  |
| `entity_type` | query | string | no |  |
| `include_deleted` | query | boolean | no |  |
| `keyword` | query | string | no |  |
| `lead_id` | query | string | no |  |
| `opportunity_id` | query | string | no |  |
| `order_by` | query | string | no | Sort order: a column name, `-` prefix for descending, comma-separated for several (e.g. -created_at,order_no). Any column of the row may be named; an unknown name answers 422 listing the sortable columns. Omit for the collection's own order (newest first for documents). |
| `page` | query | integer (≥1) | no |  |
| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |
| `status` | query | string | no |  |

## DELETE /activities/{activity_id} — Delete Activity

## DELETE /business-rules/{rule_id} — Delete Business Rule

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `reason` | query | string (≤500 chars) | no |  |

## DELETE /campaign-members/{member_id} — Delete Campaign Member

## DELETE /campaigns/{campaign_id} — Delete Campaign

## DELETE /communication-events/{row_id} — Delete Communication Event

## DELETE /customers/{customer_id} — Delete Customer

## DELETE /document-parties/{party_id} — Delete Document Party

## DELETE /event-participants/{row_id} — Delete Event Participant

## DELETE /events/{event_id} — Delete Event

## DELETE /leads/{lead_id} — Delete Lead

## DELETE /opportunities/{opportunity_id} — Delete Opportunity

## DELETE /opportunity-contacts/{row_id} — Delete Opportunity Contact

## DELETE /opportunity-items/{item_id} — Delete Opportunity Item

## DELETE /type-options/{type_option_id} — Archive Type Option

## GET /activities — List Activities
Shared query: `customer_id`, `lead_id`, `opportunity_id`, `contact_id`, `employee_id`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `event_id`, `activity_type`, `outcome`, `communication_event_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `occurred_from` | query | date-time | no | Activities at or after this moment |
| `occurred_thru` | query | date-time | no | Activities at or before this moment |
| `next_action_at_from` | query | date-time | no | rows whose next_action_at is at or after this |
| `next_action_at_thru` | query | date-time | no | rows whose next_action_at is at or before this |

## GET /activities/{activity_id} — Get Activity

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

## GET /campaign-members — List Campaign Members
Shared query: `campaign_id`, `lead_id`, `customer_id`, `contact_id`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `member_status`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `responded_at_from` | query | date-time | no | rows whose responded_at is at or after this |
| `responded_at_thru` | query | date-time | no | rows whose responded_at is at or before this |

## GET /campaign-members/{member_id} — Get Campaign Member

## GET /campaigns — List Campaigns
Shared query: `employee_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `campaign_type`, `parent_campaign_id`, `currency`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `end_date_from` | query | date | no | rows whose end_date is on or after this |
| `end_date_thru` | query | date | no | rows whose end_date is on or before this |
| `start_date_from` | query | date | no | rows whose start_date is on or after this |
| `start_date_thru` | query | date | no | rows whose start_date is on or before this |

## GET /campaigns/{campaign_id} — Get Campaign

## GET /campaigns/{campaign_id}/detail — Get Campaign Detail

## GET /communication-events — List Communication Events
Shared query: `customer_id`, `lead_id`, `opportunity_id`, `contact_id`, `employee_id`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `channel`, `direction`, `thread_id`, `message_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `occurred_from` | query | date-time | no | Messages at or after this moment |
| `occurred_thru` | query | date-time | no | Messages at or before this moment |

## GET /communication-events/{row_id} — Get Communication Event

## GET /customers — List Customers
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `tax_id`, `phone`, `customer_kind`, `customer_type`, `geo_id`, `territory_id`, `owner_employee_id`

## GET /customers/{customer_id} — Get Customer

## GET /customers/{customer_id}/detail — Get Customer Detail

## GET /customers/{customer_id}/relations — List Customer Relations Of

## GET /document-parties — List Document Parties
Shared query: `entity_type`, `entity_id`, `customer_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `party_role`

## GET /document-parties/{party_id} — Get Document Party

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

## GET /event-participants — List Event Participants
Shared query: `employee_id`, `contact_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `event_id`, `response`

## GET /event-participants/{row_id} — Get Event Participant

## GET /events — List Events
Shared query: `employee_id`, `customer_id`, `lead_id`, `opportunity_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `event_type`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `starts_from` | query | date-time | no | Events starting at or after this moment |
| `starts_thru` | query | date-time | no | Events starting at or before this moment |
| `ends_at_from` | query | date-time | no | rows whose ends_at is at or after this |
| `ends_at_thru` | query | date-time | no | rows whose ends_at is at or before this |

## GET /events/{event_id} — Get Event

## GET /geos — List Geos
Shared query: `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `geo_type`, `parent_geo_id`, `geo_code`

## GET /geos/{geo_id} — Get Geo

## GET /geos/{geo_id}/path — Get Geo Path

## GET /leads — List Leads
Shared query: `employee_id`, `campaign_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `source`, `geo_id`, `converted_customer_id`

## GET /leads/{lead_id} — Get Lead

## GET /opportunities — List Opportunities
Shared query: `employee_id`, `customer_id`, `lead_id`, `campaign_id`, `status`, `include_deleted`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `currency`, `source`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `closed_at_from` | query | date-time | no | rows whose closed_at is at or after this |
| `closed_at_thru` | query | date-time | no | rows whose closed_at is at or before this |
| `expected_close_date_from` | query | date | no | rows whose expected_close_date is on or after this |
| `expected_close_date_thru` | query | date | no | rows whose expected_close_date is on or before this |

## GET /opportunities/{opportunity_id} — Get Opportunity

## GET /opportunities/{opportunity_id}/detail — Get Opportunity Detail

## GET /opportunity-contacts — List Opportunity Contacts
Shared query: `opportunity_id`, `contact_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `role`

## GET /opportunity-contacts/{row_id} — Get Opportunity Contact

## GET /opportunity-items — List Opportunity Items
Shared query: `opportunity_id`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `product_id`, `sku_id`

## GET /opportunity-items/{item_id} — Get Opportunity Item

## GET /territory-resolution — Resolve

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `geo_id` | query | string | yes | The place to resolve — a customer's geo, or any geo |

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

## PATCH /activities/{activity_id} — Update Activity

Body:

| field | type | | notes |
|---|---|---|---|
| `activity_type` | string (≤50 chars) | optional |  |
| `communication_event_id` | string | optional |  |
| `contact_id` | string | optional |  |
| `content` | string (≤10000 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `event_id` | string | optional |  |
| `lead_id` | string | optional |  |
| `next_action` | string (≤500 chars) | optional |  |
| `next_action_at` | date-time | optional |  |
| `occurred_at` | date-time | optional |  |
| `opportunity_id` | string | optional |  |
| `outcome` | string (≤50 chars) | optional |  |
| `source_text` | string (≤20000 chars) | optional |  |
| `subject` | string (≤200 chars) | optional |  |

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

## PATCH /campaign-members/{member_id} — Update Campaign Member

Body:

| field | type | | notes |
|---|---|---|---|
| `contact_id` | string | optional |  |
| `member_status` | string (≤50 chars) | optional |  |
| `metadata_jsonb` | object | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `responded_at` | date-time | optional |  |

## PATCH /campaigns/{campaign_id} — Update Campaign

Body:

| field | type | | notes |
|---|---|---|---|
| `actual_cost` | number (≥0.0, ≤999999999999.99) | optional |  |
| `budget` | number (≥0.0, ≤999999999999.99) | optional |  |
| `campaign_type` | string (≤50 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `description` | string (≤4000 chars) | optional |  |
| `employee_id` | string | optional |  |
| `end_date` | date | optional |  |
| `expected_revenue` | number (≥0.0, ≤999999999999.99) | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `parent_campaign_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `start_date` | date | optional |  |
| `status` | string (≤50 chars) | optional |  |

## PATCH /communication-events/{row_id} — Update Communication Event

Body:

| field | type | | notes |
|---|---|---|---|
| `body` | string (≤100000 chars) | optional |  |
| `contact_id` | string | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `lead_id` | string | optional |  |
| `opportunity_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `subject` | string (≤500 chars) | optional |  |
| `thread_id` | string (≤255 chars) | optional |  |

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

## PATCH /event-participants/{row_id} — Update Event Participant

Body:

| field | type | | notes |
|---|---|---|---|
| `metadata_jsonb` | object | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `response` | string (≤50 chars) | optional |  |

## PATCH /events/{event_id} — Update Event

Body:

| field | type | | notes |
|---|---|---|---|
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `description` | string (≤4000 chars) | optional |  |
| `ends_at` | date-time | optional |  |
| `event_type` | string (≤50 chars) | optional |  |
| `lead_id` | string | optional |  |
| `location` | string (≤300 chars) | optional |  |
| `opportunity_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `starts_at` | date-time | optional |  |
| `status` | string (≤50 chars) | optional |  |
| `subject` | string (≤200 chars) | optional |  |

## PATCH /geos/{geo_id} — Update Geo

Body:

| field | type | | notes |
|---|---|---|---|
| `abbreviation` | string (≤50 chars) | optional |  |
| `geo_type` | string (≤50 chars) | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `parent_geo_id` | string | optional |  |
| `status` | `active` | `archived` | optional |  |

## PATCH /leads/{lead_id} — Update Lead

Body:

| field | type | | notes |
|---|---|---|---|
| `campaign_id` | string | optional |  |
| `company_name` | string (≤200 chars) | optional |  |
| `contact_name` | string (≤100 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `email` | string (≤320 chars) | optional |  |
| `geo_id` | string | optional |  |
| `phone` | string (≤50 chars) | optional |  |
| `referrer_contact_id` | string | optional |  |
| `referrer_customer_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `source` | string (≤100 chars) | optional |  |
| `status` | string (≤50 chars) | optional |  |
| `wechat` | string (≤100 chars) | optional |  |

## PATCH /opportunities/{opportunity_id} — Update Opportunity

Body:

| field | type | | notes |
|---|---|---|---|
| `campaign_id` | string | optional |  |
| `competitor` | string (≤200 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `customer_name_snapshot` | string (≤200 chars) | optional |  |
| `expected_amount` | number (≥0.0, ≤999999999999.99) | optional |  |
| `expected_close_date` | date | optional |  |
| `lead_id` | string | optional |  |
| `lost_reason` | string (≤50 chars) | optional |  |
| `probability` | integer (≥0.0, ≤100.0) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `source` | string (≤100 chars) | optional |  |
| `status` | string (≤50 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

## PATCH /opportunity-contacts/{row_id} — Update Opportunity Contact

Body:

| field | type | | notes |
|---|---|---|---|
| `is_primary` | boolean | optional |  |
| `metadata_jsonb` | object | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `role` | string (≤50 chars) | optional |  |

## PATCH /opportunity-items/{item_id} — Update Opportunity Item

Body:

| field | type | | notes |
|---|---|---|---|
| `amount` | number (≥0.0, ≤9999999999.99) | optional |  |
| `custom_fields` | object | optional |  |
| `line_no` | integer (≥1.0) | optional |  |
| `notes` | string (≤2000 chars) | optional |  |
| `product_id` | string | optional |  |
| `product_name_snapshot` | string (≤200 chars) | optional |  |
| `quantity` | number (≤9999999.99) | optional |  |
| `sku_id` | string | optional |  |
| `spec` | string (≤200 chars) | optional |  |
| `unit` | string (≤50 chars) | optional |  |
| `unit_price` | number (≥0.0, ≤9999999999.99) | optional |  |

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

## POST /activities — Create Activity

Body:

| field | type | | notes |
|---|---|---|---|
| `activity_type` | string (≤50 chars) | required |  |
| `occurred_at` | date-time | required |  |
| `subject` | string (≤200 chars) | required |  |
| `communication_event_id` | string | optional |  |
| `contact_id` | string | optional |  |
| `content` | string (≤10000 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `employee_id` | string | optional |  |
| `event_id` | string | optional |  |
| `lead_id` | string | optional |  |
| `next_action` | string (≤500 chars) | optional |  |
| `next_action_at` | date-time | optional |  |
| `opportunity_id` | string | optional |  |
| `outcome` | string (≤50 chars) | optional |  |
| `source_text` | string (≤20000 chars) | optional |  |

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

## POST /campaign-members — Create Campaign Member

Body:

| field | type | | notes |
|---|---|---|---|
| `campaign_id` | string | required |  |
| `contact_id` | string | optional |  |
| `customer_id` | string | optional |  |
| `lead_id` | string | optional |  |
| `member_status` | string (≤50 chars) | optional |  |
| `metadata_jsonb` | object | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `responded_at` | date-time | optional |  |

## POST /campaigns — Create Campaign

Body:

| field | type | | notes |
|---|---|---|---|
| `employee_id` | string | required |  |
| `name` | string (≤200 chars) | required |  |
| `actual_cost` | number (≥0.0, ≤999999999999.99) | optional |  |
| `budget` | number (≥0.0, ≤999999999999.99) | optional |  |
| `campaign_no` | string (≤64 chars) | optional |  |
| `campaign_type` | string (≤50 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `description` | string (≤4000 chars) | optional |  |
| `end_date` | date | optional |  |
| `expected_revenue` | number (≥0.0, ≤999999999999.99) | optional |  |
| `parent_campaign_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `start_date` | date | optional |  |
| `status` | string (≤50 chars) | optional |  |

## POST /campaigns/{campaign_id}/restore — Restore Campaign

## POST /communication-events — Create Communication Event

Body:

| field | type | | notes |
|---|---|---|---|
| `channel` | string (≤50 chars) | required |  |
| `direction` | `inbound` | `outbound` | required |  |
| `occurred_at` | date-time | required |  |
| `body` | string (≤100000 chars) | optional |  |
| `cc_addresses` | array of string | optional |  |
| `contact_id` | string | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `employee_id` | string | optional |  |
| `from_address` | string (≤320 chars) | optional |  |
| `lead_id` | string | optional |  |
| `message_id` | string (≤255 chars) | optional |  |
| `opportunity_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `subject` | string (≤500 chars) | optional |  |
| `thread_id` | string (≤255 chars) | optional |  |
| `to_addresses` | array of string | optional |  |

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

## POST /event-participants — Create Event Participant

Body:

| field | type | | notes |
|---|---|---|---|
| `event_id` | string | required |  |
| `contact_id` | string | optional |  |
| `employee_id` | string | optional |  |
| `metadata_jsonb` | object | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `response` | string (≤50 chars) | optional |  |

## POST /events — Create Event

Body:

| field | type | | notes |
|---|---|---|---|
| `starts_at` | date-time | required |  |
| `subject` | string (≤200 chars) | required |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `description` | string (≤4000 chars) | optional |  |
| `employee_id` | string | optional |  |
| `ends_at` | date-time | optional |  |
| `event_no` | string (≤64 chars) | optional |  |
| `event_type` | string (≤50 chars) | optional |  |
| `lead_id` | string | optional |  |
| `location` | string (≤300 chars) | optional |  |
| `opportunity_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `status` | string (≤50 chars) | optional |  |

## POST /events/{event_id}/log — Log Event

Body:

| field | type | | notes |
|---|---|---|---|
| `content` | string (≤10000 chars) | optional |  |
| `next_action` | string (≤500 chars) | optional |  |
| `next_action_at` | date-time | optional |  |
| `outcome` | string (≤50 chars) | optional |  |
| `source_text` | string (≤20000 chars) | optional |  |
| `subject` | string (≤200 chars) | optional |  |

## POST /events/{event_id}/restore — Restore Event

## POST /geos — Create Geo

Body:

| field | type | | notes |
|---|---|---|---|
| `geo_code` | string (≤64 chars) | required |  |
| `geo_type` | string (≤50 chars) | required |  |
| `name` | string (≤200 chars) | required |  |
| `abbreviation` | string (≤50 chars) | optional |  |
| `metadata` | object | optional |  |
| `parent_geo_id` | string | optional |  |
| `status` | `active` | `archived` | optional |  |

## POST /geos/seed-template — Seed Geo Template

Body:

| field | type | | notes |
|---|---|---|---|
| `template` | string | required |  |

## POST /leads — Create Lead

Body:

| field | type | | notes |
|---|---|---|---|
| `employee_id` | string | required |  |
| `campaign_id` | string | optional |  |
| `company_name` | string (≤200 chars) | optional |  |
| `contact_name` | string (≤100 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `email` | string (≤320 chars) | optional |  |
| `geo_id` | string | optional |  |
| `lead_no` | string (≤64 chars) | optional |  |
| `phone` | string (≤50 chars) | optional |  |
| `referrer_contact_id` | string | optional |  |
| `referrer_customer_id` | string | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `source` | string (≤100 chars) | optional |  |
| `status` | string (≤50 chars) | optional |  |
| `wechat` | string (≤100 chars) | optional |  |

## POST /leads/{lead_id}/convert — Convert Lead

Body:

| field | type | | notes |
|---|---|---|---|
| `customer_id` | string | optional |  |
| `customer_name` | string (≤200 chars) | optional |  |
| `expected_amount` | number (≥0.0, ≤999999999999.99) | optional |  |
| `expected_close_date` | date | optional |  |
| `opportunity_title` | string (≤200 chars) | optional |  |

## POST /leads/{lead_id}/restore — Restore Lead

## POST /opportunities — Create Opportunity

Body:

| field | type | | notes |
|---|---|---|---|
| `employee_id` | string | required |  |
| `title` | string (≤200 chars) | required |  |
| `campaign_id` | string | optional |  |
| `competitor` | string (≤200 chars) | optional |  |
| `currency` | string (≤3 chars) | optional |  |
| `custom_fields` | object | optional |  |
| `customer_id` | string | optional |  |
| `customer_name_snapshot` | string (≤200 chars) | optional |  |
| `expected_amount` | number (≥0.0, ≤999999999999.99) | optional |  |
| `expected_close_date` | date | optional |  |
| `lead_id` | string | optional |  |
| `lost_reason` | string (≤50 chars) | optional |  |
| `opportunity_no` | string (≤64 chars) | optional |  |
| `probability` | integer (≥0.0, ≤100.0) | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `source` | string (≤100 chars) | optional |  |
| `status` | string (≤50 chars) | optional |  |

## POST /opportunities/{opportunity_id}/project — Project From Opportunity

Body:

| field | type | | notes |
|---|---|---|---|
| `contract_id` | string | optional |  |
| `end_date` | date | optional |  |
| `owner_employee_id` | string | optional |  |
| `project_code` | string (≤64 chars) | optional |  |
| `project_name` | string (≤200 chars) | optional |  |
| `start_date` | date | optional |  |

## POST /opportunities/{opportunity_id}/quote — Quote Opportunity

Body:

| field | type | | notes |
|---|---|---|---|
| `delivery_terms` | string (≤2000 chars) | optional |  |
| `payment_terms` | string (≤2000 chars) | optional |  |
| `quote_date` | date | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |
| `valid_until` | date | optional |  |

## POST /opportunities/{opportunity_id}/restore — Restore Opportunity

## POST /opportunities/{opportunity_id}/save — Save Opportunity Lines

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
  | `custom_fields` | object | optional |  |
  | `id` | string | optional | a live row to keep; absent = a new row |
  | `line_no` | integer | optional |  |
  | `notes` | string | optional |  |
  | `product_id` | string | optional |  |
  | `product_name_snapshot` | string | optional |  |
  | `quantity` | number | optional |  |
  | `sku_id` | string | optional |  |
  | `spec` | string | optional |  |
  | `unit` | string | optional |  |
  | `unit_price` | number | optional |  |

## POST /opportunity-contacts — Create Opportunity Contact

Body:

| field | type | | notes |
|---|---|---|---|
| `contact_id` | string | required |  |
| `opportunity_id` | string | required |  |
| `is_primary` | boolean | optional |  |
| `metadata_jsonb` | object | optional |  |
| `remarks` | string (≤2000 chars) | optional |  |
| `role` | string (≤50 chars) | optional |  |

## POST /opportunity-items — Create Opportunity Item

Body:

| field | type | | notes |
|---|---|---|---|
| `opportunity_id` | string | required |  |
| `quantity` | number (≤9999999.99) | required |  |
| `amount` | number (≥0.0, ≤9999999999.99) | optional |  |
| `custom_fields` | object | optional |  |
| `line_no` | integer (≥1.0) | optional |  |
| `notes` | string (≤2000 chars) | optional |  |
| `product_id` | string | optional |  |
| `product_name_snapshot` | string (≤200 chars) | optional |  |
| `sku_id` | string | optional |  |
| `spec` | string (≤200 chars) | optional |  |
| `unit` | string (≤50 chars) | optional |  |
| `unit_price` | number (≥0.0, ≤9999999999.99) | optional |  |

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
