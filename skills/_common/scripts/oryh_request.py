#!/usr/bin/env python3
"""One oryh API call from the command line — stdlib only, no script to write.

    python3 scripts/oryh_request.py GET /todos employee_id=... status=open
    python3 scripts/oryh_request.py GET /projects keyword="wing phase"
    python3 scripts/oryh_request.py POST /approval-records --json '{"entity_type": "...", ...}'
    python3 scripts/oryh_request.py POST /timesheet-headers --json @body.json validate_only=true

Paths are relative to the API base (`/api/v1` is added when missing); `k=v`
arguments become query parameters; `--json` takes inline JSON or `@file`.
Connection: the installed profile or --credentials <private-file>.

Prints the response body as JSON on stdout — `{"data": ..., "meta": ...}` on
success, `{"detail": ...}` on an error — and exits with the HTTP class:
0 for 2xx, 4 for 4xx, 5 for 5xx, 1 for a configuration or connection problem.
Never retries business errors. Only an expired or concurrently renewed
credential can trigger one retry.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse

import oryh_credentials as credentials


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("method", choices=["GET", "POST", "PATCH", "PUT", "DELETE"])
    parser.add_argument("path")
    parser.add_argument("params", nargs="*", help="query parameters as key=value")
    parser.add_argument("--json", dest="body", help="request body: inline JSON or @file")
    credentials.arguments(parser)
    parser.add_argument(
        "--idempotency-key",
        help="sent as Idempotency-Key on a write: one stable value per business intent, the same on every retry",
    )
    args = parser.parse_args()

    client = credentials.from_args(args)

    query = []
    for item in args.params:
        if "=" not in item:
            print(json.dumps({"detail": "query parameter must be key=value"}))
            return 1
        key, _, value = item.partition("=")
        query.append((key, value))
    path = args.path if args.path.startswith("/") else "/" + args.path
    url = path
    if query:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(query)

    data = None
    headers = {"Accept": "application/json"}
    if args.idempotency_key:
        headers["Idempotency-Key"] = args.idempotency_key
    if args.body is not None:
        raw = open(args.body[1:], encoding="utf-8").read() if args.body.startswith("@") else args.body
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            print(json.dumps({"detail": f"--json is not valid JSON: {exc}"}))
            return 1
        headers["Content-Type"] = "application/json"

    status, parsed = client.call(args.method, url, data, headers=headers)
    print(json.dumps(parsed, ensure_ascii=False))
    return 0 if status < 300 else (4 if status < 500 else 5)


if __name__ == "__main__":
    sys.exit(credentials.run_cli(main))
