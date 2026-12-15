<!-- generated from the API contract by the api-contract sync (sync_skill_api_contracts) — edit the server, not this file -->

# oryh-access-admin: API contract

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

## DELETE /capabilities/{name} — Delete Capability

## DELETE /roles/{role_ref} — Delete Role

## DELETE /skills/{skill_ref} — Archive Skill

## DELETE /skills/{skill_ref}/assignments/{assignment_id} — Remove Skill Assignment

## GET /audit-logs — List Audit Logs
Optional string query: `action`, `entity_type`, `entity_id`, `actor`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `before` | query | integer | no |  |
| `limit` | query | integer | no |  |

## GET /auth/users — List Users
Shared query: `keyword`, `page`, `size`
Optional string query: `role`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `status` | query | `invited` | `active` | `disabled` | no |  |

## GET /capabilities — List Capabilities

## GET /employees — List Employees
Shared query: `keyword`, `status`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `hire_date_from` | query | date | no | rows whose hire_date is on or after this |
| `hire_date_thru` | query | date | no | rows whose hire_date is on or before this |

## GET /employees/{employee_id} — Get Employee

## GET /roles — List Roles

## GET /roles/{role_ref}/skills — Role Skill Reach

## GET /skills — List Skills
Shared query: `keyword`, `page`, `size`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `status` | query | `active` | `archived` | `all` | no |  |
| `kind` | query | `product` | `custom` | no |  |

## GET /skills/{skill_ref} — Get Skill

## GET /skills/{skill_ref}/assignments — List Skill Assignments

## GET /skills/{skill_ref}/files/{file_path} — Get Skill File

## GET /tenant/api-keys — List Api Keys
Shared query: `keyword`, `page`, `size`, `order_by`, `created_at_from`, `created_at_thru`
Optional string query: `user_id`

| parameter | in | type | required | notes |
|---|---|---|---|---|
| `status` | query | `active` | `inactive` | `all` | no |  |
| `is_active` | query | boolean | no |  |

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

## GET /users/{user_id}/skills — User Skill Reach

## PATCH /auth/users/{user_id} — Update User

Body:

| field | type | | notes |
|---|---|---|---|
| `email` | string (≤320 chars) | optional |  |
| `employee_id` | string | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `role` | string | optional |  |
| `status` | `active` | `disabled` | optional |  |

## PATCH /roles/{role_ref} — Update Role

Body:

| field | type | | notes |
|---|---|---|---|
| `description` | string (≤2000 chars) | optional |  |
| `permissions` | array of string | optional |  |
| `title` | string (≤200 chars) | optional |  |

## PATCH /skills/{skill_ref} — Update Skill

Body:

| field | type | | notes |
|---|---|---|---|
| `calibration` | string (≤4000 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `distribution_mode` | `capability` | `targeted` | optional |  |
| `files` | object | optional |  |
| `required_capability` | string (≤100 chars) | optional |  |
| `status` | `active` | `archived` | optional |  |
| `title` | string (≤200 chars) | optional |  |

## PATCH /todos/{todo_id} — Update Todo

Body:

| field | type | | notes |
|---|---|---|---|
| `completed_by` | string (≤100 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `due_at` | date-time | optional |  |
| `status` | `open` | `completed` | `cancelled` | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /auth/invitations — Invite User

Body:

| field | type | | notes |
|---|---|---|---|
| `email` | string (≤320 chars) | required |  |
| `employee_id` | string | optional |  |
| `name` | string (≤200 chars) | optional |  |
| `role` | string | optional |  |

## POST /auth/users/{user_id}/password-reset-email — Request Password Reset Email

## POST /auth/users/{user_id}/resend-invitation — Resend Invitation

## POST /capabilities — Create Capability

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤100 chars, pattern `^[a-z0-9_.]+$`) | required |  |
| `description` | string (≤2000 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /roles — Create Role

Body:

| field | type | | notes |
|---|---|---|---|
| `name` | string (≤50 chars, pattern `^[a-z0-9_]+$`) | required |  |
| `description` | string (≤2000 chars) | optional |  |
| `permissions` | array of string | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /skills — Create Skill

Body:

| field | type | | notes |
|---|---|---|---|
| `files` | object | required |  |
| `name` | string (≤100 chars, pattern `^[a-z0-9]+(-[a-z0-9]+)*$`) | required |  |
| `created_by` | string (≤100 chars) | optional |  |
| `description` | string (≤2000 chars) | optional |  |
| `distribution_mode` | `capability` | `targeted` | optional |  |
| `required_capability` | string (≤100 chars) | optional |  |
| `title` | string (≤200 chars) | optional |  |

## POST /skills/{skill_ref}/assignments — Add Skill Assignment

Body:

| field | type | | notes |
|---|---|---|---|
| `subject_id` | string (≤100 chars) | required |  |
| `subject_type` | `user` | `role` | required |  |

## POST /users/{user_id}/skill-bundle — Generate Skill Bundle
