<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-resource-booking: API contract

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

## DELETE /resource-bookings/{booking_id} — Delete Resource Booking

Body:

| field | type | | notes |
|---|---|---|---|
| `cancel_reason` | string (≤2000 chars) | optional |  |
| `cancelled_by` | string (≤100 chars) | optional |  |

## DELETE /resources/{resource_id} — Delete Resource

## GET /employees — List Employees
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `hire_date_from` | query | date | no | rows whose hire_date is on or after this |
| `hire_date_thru` | query | date | no | rows whose hire_date is on or before this |

## GET /employees/{employee_id} — Get Employee

## GET /resource-bookings — List Resource Bookings
Shared query: `status`, `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `resource_id`, `booked_by_employee_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `cancelled_at_from` | query | date-time | no | rows whose cancelled_at is at or after this |
| `cancelled_at_thru` | query | date-time | no | rows whose cancelled_at is at or before this |
| `end_at_from` | query | date-time | no | rows whose end_at is at or after this |
| `end_at_thru` | query | date-time | no | rows whose end_at is at or before this |
| `start_at_from` | query | date-time | no | rows whose start_at is at or after this |
| `start_at_thru` | query | date-time | no | rows whose start_at is at or before this |

## GET /resource-bookings/{booking_id} — Get Resource Booking

## GET /resources — List Resources
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `resource_type`, `booking_mode`

## GET /resources/{resource_id} — Get Resource

## GET /resources/{resource_id}/availability — Get Resource Availability

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `start_at` | query | date-time | yes |  |
| `end_at` | query | date-time | yes |  |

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

## PATCH /resource-bookings/{booking_id} — Update Resource Booking

Body:

| field | type | | notes |
|---|---|---|---|
| `booking_type` | string (≤100 chars) | optional |  |
| `end_at` | date-time | optional |  |
| `metadata` | object | optional |  |
| `notes` | string (≤2000 chars) | optional |  |
| `quantity` | integer (≥1.0) | optional |  |
| `source_text` | string (≤10000 chars) | optional |  |
| `start_at` | date-time | optional |  |
| `title` | string (≤200 chars) | optional |  |

## PATCH /resources/{resource_id} — Update Resource

Body:

| field | type | | notes |
|---|---|---|---|
| `booking_mode` | `exclusive` | `shared` | optional |  |
| `capacity` | integer (≥1.0) | optional |  |
| `code` | string (≤64 chars) | optional |  |
| `location` | string (≤200 chars) | optional |  |
| `max_quantity` | integer (≥1.0) | optional |  |
| `metadata` | object | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `resource_type` | string (≤100 chars) | optional |  |
| `status` | `active` | `inactive` | `archived` | optional |  |

## PATCH /todos/{todo_id} — Update Todo

Body:

| field | type | | notes |
|---|---|---|---|
| `completed_by` | string (≤100 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `due_at` | date-time | optional |  |
| `status` | `open` | `completed` | `cancelled` | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /resource-bookings — Create Resource Booking

Body:

| field | type | | notes |
|---|---|---|---|
| `booked_by_employee_id` | string | required |  |
| `end_at` | date-time | required |  |
| `resource_id` | string | required |  |
| `start_at` | date-time | required |  |
| `title` | string (≤200 chars) | required |  |
| `booking_type` | string (≤100 chars) | optional |  |
| `metadata` | object | optional |  |
| `notes` | string (≤2000 chars) | optional |  |
| `quantity` | integer (≥1.0) | optional |  |
| `source_text` | string (≤10000 chars) | optional |  |
| `status` | `confirmed` | `cancelled` | optional |  |

## POST /resources — Create Resource

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤200 chars) | required |  |
| `resource_type` | string (≤100 chars) | required |  |
| `booking_mode` | `exclusive` | `shared` | optional |  |
| `capacity` | integer (≥1.0) | optional |  |
| `code` | string (≤64 chars) | optional |  |
| `location` | string (≤200 chars) | optional |  |
| `max_quantity` | integer (≥1.0) | optional |  |
| `metadata` | object | optional |  |
| `status` | `active` | `inactive` | `archived` | optional |  |
