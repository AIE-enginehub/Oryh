> **How this API works — never guess a parameter.** Follow this skill's
> flow first (and `references/api.md` where it has one). When a parameter
> is uncertain, fetch only that operation's contract, not the whole list:
> every query parameter and body field with type and required/optional,
> rendered from the server's own contract. A parameter that is not in it
> does not exist. `references/api-contract.md` lists every endpoint this
> skill names; it is the fallback, not something to load before each task.
> Parameters and request bodies several endpoints share are defined once at
> its top and named under each endpoint.
> <!-- only: bundle -->
> Fetch one operation's contract with the helper:
> `python3 /absolute/skill-dir/scripts/oryh_request.py GET /api-contract method=POST path=/sales-orders`
> (`path` may be a template or a concrete path), or read only that
> endpoint's `## METHOD /path` section of `references/api-contract.md`.
> Use the local profile automatically. Never read a private file or supply a token.
> If your runtime runs shell commands, one call
> is one helper invocation, using the loaded skill's directory to resolve
> its script. Resolve the absolute path from the `SKILL.md` you just read:
> `python3 /absolute/skill-dir/scripts/oryh_request.py GET /todos status=open`.
> The shell starts in the runtime working directory, which is not necessarily
> the skill directory; a previous call's `cd` does not establish a later
> call's directory. Use the resolved absolute helper path on every request.
> <!-- /only -->
> <!-- only: mcp -->
> Every `GET` is one `oryh_read` tool call — `{"path", "query"}` — and
> every `POST`, `PATCH`, `PUT` or `DELETE` is one `oryh_write` tool call —
> `{"method", "path", "query", "body", "idempotency_key"}` — whatever the
> paths below are written as. Reading never asks the person for approval;
> writing may. Fetch one operation's contract with `oryh_contract`
> `{"method", "path"}`.
> <!-- /only -->
>
> - **Envelope.** Every response is `{"data": …, "meta": {…}}`. A list's
>   `data` is an array; one record's `data` is an object; `meta` carries
>   counts and paging. Errors are `{"detail": "…"}` with the status code
>   saying what kind (below).
> - **Ids** are UUID strings, always from a previous response — never
>   composed, never guessed. A wrong-shaped id is a 422 naming the field.
> - **What you can read.** A person's documents — timesheets, leave, expense
>   claims, purchase requests, quotations, sales orders and returns, leads,
>   opportunities and the record of contact on them — are read by the person
>   they belong to, by whoever they were routed to (a todo or an approval
>   fact on the document), and by a credential that holds the family's
>   `read_all` grant or a desk that cannot work without it (whoever advances,
>   ships, invoices or pays). Lines, approval facts, todos, attachments and
>   the audit trail follow their document. A list shows what this credential
>   may read — an empty list is not "there are none in the company" — and a
>   document it may not read is a 404, the same as one that does not exist.
>   Never tell the person a colleague's document is missing; say you cannot
>   read it and name the grant.
> - **Lists.** Filters are query parameters, exact-match unless the contract
>   says otherwise. `keyword=` is a case-insensitive word match across the
>   names the contract lists — every word must land, order and gaps do not
>   matter, so send the words the person used, once. `status=all` includes
>   archived master data; `include_deleted=true` includes soft-deleted
>   documents; the default of both is the live rows only.
> - **Ranges.** Every date or timestamp column a list carries is a range:
>   `<column>_from=` (inclusive lower bound) and `<column>_thru=`
>   (inclusive upper bound), either or both — `order_date_from=2026-09-01`,
>   `effective_at_thru=2026-09-30T23:59:59Z`. Date columns take a date,
>   timestamp columns take an ISO timestamp; a wrong-shaped value is a 422.
>   Every paged list has `created_at_from`/`created_at_thru`; the contract
>   lists the document's own dates (order, promised, due, effective,
>   signed…). References (`customer_id`, `contract_id`, `project_id`,
>   `currency`…) are exact-match filters named after the column.
> - **Paging.** `page` (from 1) or `size` (1–200; larger is clamped and
>   `meta.page_size` says so) — either one turns paging on and the response
>   then carries `meta.total`, `meta.page`, `meta.page_size`. Omit both for
>   the complete list, which on a large collection is the slow mistake. To
>   count, send `page=1&size=1` and read `meta.total`.
> - **Sorting.** `order_by=` a column name, `-` prefix for descending,
>   comma-separated for several (`-created_at,order_no`). Any column of the
>   row may be named; an unknown one answers 422 listing the sortable
>   columns. Omit it for the collection's own order.
> - **Detail.** The record's own URL (collection plus id) is the record; its
>   `/detail` sibling, where the contract lists one, is the record with its
>   lines, applications and trail in one read. Take the one that answers the
>   question.
> - **Writes.** Create the whole document in one POST with its lines inline
>   where the contract has an `items`/`entries` field; the response is the
>   read-back. `?validate_only=true` on every inline create runs every
>   server check and writes nothing — the answer is what would have landed,
>   with `meta.validate_only: true, written: false`. Where the contract lists
>   `POST …/{id}/save`, a document's lines (and adjustments) are restated in
>   one call as a diff against the live rows — a row naming an `id` is that
>   line, changed only in the fields the row states (state a field as null
>   to clear it); a row without an id is a new line and goes through the
>   create rules; a live row not listed is removed — guarded by the
>   `revision` the document's detail (or its single read) returns; a stale
>   revision is a 409, so read it first. What a line IS (its product on a
>   shipment, its document) cannot change in place: leave the row out and
>   add a new one. Every document with lines has one: timesheets, expense
>   claims (header fields too), invoices, quotations, orders, purchase
>   requests and orders, contracts, recipes, picklists, shipments, deals.
> - **Request bodies and shell results.** Use a structured body in the request
>   tool. In a shell runtime, short literal JSON is fine; for long notes or
>   comments containing quotes/newlines, serialize a data object with
>   `json.dumps` into a local UTF-8 JSON file, then invoke the existing helper
>   with `--json @/absolute/body.json` as a separate command. Use the actual
>   absolute file path for both writing the file and reading it; neither the
>   helper nor its body file is relative to the runtime working directory. Do not concatenate JSON
>   fragments or interpolate prose into shell commands. The body file holds
>   business fields only; authentication stays in the configured credential.
>   A local JSON parse error occurs before the HTTP write: fix serialization
>   and send the same intended fact, rather than adding a second decision.
>   Read API envelopes as JSON (`data`/`meta`), not through text/grep pipelines
>   whose no-match exit can mask an empty result. A nonzero shell exit with
>   no output establishes neither success nor an empty API list; inspect the
>   command/error and recover the request outcome before reporting a fact.
> - **Retries.** Every write (POST, PATCH, PUT, DELETE) takes an
>   `Idempotency-Key` header — a token you choose for that one act, a UUID
>   will do. Send it on every write; if the answer never arrives, send the
>   identical request again with the same key: the server replays the first
>   attempt's response (status, body, `Idempotency-Replayed: true`) and
>   writes nothing twice. The same key with a different request is a 422
>   (`idempotency_key_reused`) — a new act takes a new key; the same key
>   while the first attempt is still running is a 409 — wait and retry. Keys
>   are scoped to your credential and kept 24 hours. Money-moving endpoints
>   also take a body `idempotency_key` bound to their rows; send both.
> - **Computed fields.** A line's `amount` is quantity × unit_price: the
>   server computes and stores it — leave it out. A stated amount that does
>   not equal the product is a 422 with the arithmetic; a line-level discount
>   is an adjustment, not a different amount. A line without a unit price
>   keeps a stated amount as its lump sum. `tax_amount` is what the invoice
>   says (tax-inclusive practice varies), never derived. Document totals
>   (`total_amount`) are the agreed figure; null means the line sum is the
>   total, and every detail reports both.
> - **Names beside ids.** A todo, timesheet, leave, expense claim or
>   purchase request carries `employee_name` beside `employee_id`; an order
>   line carries `order_no` beside `order_id`; an inventory movement carries
>   `product_id`, `product_name` and `sku_code`. They are read live at answer
>   time, never stored — use them to say who and what, never to look anything
>   up (ids do that). Do not spend a call on `/employees/{id}` to learn a name
>   the record already states.
> - **Action routes take no body.** `/submit`, `/restore`, `/revise`,
>   `/send`, `/publish`, `/repeal`, `/convert`, `/quote` and `/release`
>   accept an empty request — send a body only when you have something to
>   put in it (a `reason`, a date).
> - **Dates and money.** Dates are `YYYY-MM-DD`; timestamps are ISO-8601
>   with a timezone; amounts are decimal numbers with at most two decimals,
>   never strings with currency signs.
> - **Status codes tell you what to do next.** `401` — the credential, not
>   the request: do not retry it (see how this skill authenticates above).
>   `403` — the detail names the missing capability: stop and say so;
>   no other route grants it. `404` — the id is not this tenant's, the
>   record is gone, or it is one you may not read (see *What you can read*):
>   say so, do not search for it elsewhere, and never call a colleague's
>   document missing. `409` — the
>   state or a uniqueness rule refuses it, and the detail names the existing
>   record or the state: read it, it usually IS the answer. `422` — a field
>   is wrong and the detail names it: fix that field, do not reshape the
>   request.
> - **One try per fact.** A call that answered — even with 404 or 409 —
>   answered. Repeating it with the parameters reshuffled does not change the
>   fact; it spends the person's time. Ask them instead.
