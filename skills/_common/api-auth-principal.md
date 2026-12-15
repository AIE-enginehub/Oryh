<!-- only: bundle -->
Use the request helper in this skill's directory with API-relative paths.
It resolves the installed profile and renews an expired credential privately.
Never read or print credentials, set authentication headers yourself or
send tokens in commands. If the helper reports a revoked credential, use
`$oryh-connect` to sign in again. Use the supplied `api_base_url` unchanged.
<!-- /only -->
<!-- only: mcp -->
Use with the connected Oryh MCP server:

- every `GET` below is the `oryh_read` tool — `{"path", "query"}` — and
  every other method is the `oryh_write` tool — `{"method", "path", "query",
  "body", "idempotency_key"}`, with a new UUID as the key for each act. Write
  `path` exactly as written here (`/todos`, not a full URL) and query
  parameters in `query`, never in the path. `oryh_list`, `oryh_get` and
  `oryh_detail` are read shortcuts. Never send a host, a key or a tenant id:
  the connection is the principal's own OAuth sign-in, and the server
  attributes every write to it.
- **A 401** means the connection's sign-in lapsed or was revoked: ask the
  person to reconnect Oryh in their client; do not retry around it.
<!-- /only -->
