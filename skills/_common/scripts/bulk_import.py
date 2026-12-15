#!/usr/bin/env python3
"""Send normalised rows through a bulk upsert — master data or a stock take.

The mechanical half of an import, done deterministically: chunking at the
server's 500-row cap, keeping every reported index global to YOUR file, and
honest reporting when a run stops halfway. The judgment half — reading the
spreadsheet, mapping columns, confirming with the person — happened before
this script and stays in the conversation. Stdlib only.

Usage (from this skill's directory):

    python3 scripts/bulk_import.py --kind products rows.json             # dry run
    python3 scripts/bulk_import.py --kind products rows.json --apply
    python3 scripts/bulk_import.py --kind vendors rows.json --apply --on-error skip
    python3 scripts/bulk_import.py --kind inventory rows.json --expected-rows 1000

rows.json is a JSON array of row objects exactly as references/api.md gives
for the family. Connection: the installed profile or --credentials <private-file>.

`--expected-rows N` is the number of data rows the SHEET has — read off its
last row number, not counted from what you extracted. A file reader that stops
at 1,000 lines hands you 999 rows and says nothing; a stock take of 999
positions out of 1,000 then lands cleanly and reports success. With the count
given, a shortfall is reported before anything is sent and the run stops.
Always pass it for a stock take; pass it for master data too when the sheet
is large enough for a reader to truncate.

Prints one JSON report on stdout:

    {"dry_run", "kind", "total_rows", "expected_rows", "chunks_sent", "chunks_applied",
     "summary": {"total", "created", "updated", "unchanged", "failed"},
     "changed_fields": {"list_price": 12, ...},
     "failures": [{"index", "code", "error"}, ...],
     "stopped_at_row": N | null}

- `failures[].index` and `stopped_at_row` are positions in rows.json — map
  them back to spreadsheet lines for the person.
- `changed_fields` counts which fields updates actually moved; every row
  moving the same odd field is the classic bad-mapping smell.
- Chunks go in order. In abort mode (the default) the first chunk with a bad
  row stops the run: with --apply, EARLIER chunks are already committed — the
  report says how many — and rows from `stopped_at_row` on were never sent.

Exit 0: clean. Exit 1: configuration or input problem (bad flags, missing
credentials, unreadable rows file). Exit 2: some rows failed or the run
stopped early — including a transport failure mid-run; the report has the
details.
"""

from __future__ import annotations

import argparse
import collections
import json
import sys


SERVER_MAX_ROWS = 500
# kind → the bulk route. Master data lives at /{kind}/bulk; the stock take is
# the one whose path does not follow from its name.
ENDPOINTS = {
    "products": "/products/bulk",
    "vendors": "/vendors/bulk",
    "customers": "/customers/bulk",
    "inventory": "/inventory-items/bulk",
}
KINDS = tuple(ENDPOINTS)


def _post_chunk(client, kind, payload):
    return client.post(ENDPOINTS[kind], payload, timeout=300)[1]


def main() -> int:
    import oryh_credentials as credentials

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("rows_file", help="JSON array of normalised row objects")
    parser.add_argument("--kind", required=True, choices=KINDS)
    parser.add_argument("--apply", action="store_true", help="write for real (default is a dry run)")
    parser.add_argument("--on-error", choices=("abort", "skip"), default="abort")
    parser.add_argument("--chunk-size", type=int, default=SERVER_MAX_ROWS)
    parser.add_argument("--expected-rows", type=int, help="data rows the sheet has, from its last row number")
    credentials.arguments(parser)
    args = parser.parse_args()

    client = credentials.from_args(args)
    if not 1 <= args.chunk_size <= SERVER_MAX_ROWS:
        print(f"--chunk-size must be 1..{SERVER_MAX_ROWS}", file=sys.stderr)
        return 1

    try:
        rows = json.loads(open(args.rows_file, encoding="utf-8").read())
    except (OSError, json.JSONDecodeError) as error:
        print(f"cannot read {args.rows_file}: {error}", file=sys.stderr)
        return 1
    if not isinstance(rows, list) or not rows:
        print(f"{args.rows_file} must be a non-empty JSON array of row objects", file=sys.stderr)
        return 1
    if args.expected_rows is not None and args.expected_rows != len(rows):
        # Nothing is sent: a file that lost rows between the sheet and here is
        # the person's problem to see now, not a clean import to discover later.
        print(json.dumps({
            "dry_run": not args.apply, "kind": args.kind,
            "total_rows": len(rows), "expected_rows": args.expected_rows,
            "rows_missing_before_send": args.expected_rows - len(rows),
            "chunks_sent": 0, "chunks_applied": 0, "summary": {}, "changed_fields": {},
            "failures": [], "stopped_at_row": 0,
            "error": f"the sheet has {args.expected_rows} data rows but only {len(rows)} reached this "
                     f"script — re-read the sheet in parts (a file reader that stops at 1,000 lines "
                     f"is the usual cause) before importing anything",
        }, ensure_ascii=False, indent=2))
        return 2

    summary = collections.Counter()
    changed_fields = collections.Counter()
    failures: list[dict] = []
    chunks_sent = chunks_applied = 0
    stopped_at_row = None

    for offset in range(0, len(rows), args.chunk_size):
        chunk = rows[offset : offset + args.chunk_size]
        try:
            data = _post_chunk(
                client, args.kind,
                {"rows": chunk, "dry_run": not args.apply, "on_error": args.on_error},
            )
        except (credentials.CredentialError, OSError) as error:
            detail = str(error) if isinstance(error, credentials.CredentialError) else "connection failed"
            print(f"Stopped on rows {offset}..{offset + len(chunk) - 1}: {detail}", file=sys.stderr)
            stopped_at_row = offset
            break

        chunks_sent += 1
        chunks_applied += bool(data.get("applied"))
        summary.update(data["summary"])
        for result in data["results"]:
            if result.get("outcome") == "error":
                failures.append({
                    "index": offset + result["index"],
                    "code": result.get("code"),
                    "error": result.get("error"),
                })
            else:
                changed_fields.update(result.get("changed") or [])

        # A bad row under abort semantics: this chunk wrote nothing, and a
        # mapping error found in chunk 1 should not be repeated over the rest.
        if data["summary"].get("failed") and args.on_error == "abort":
            after = offset + len(chunk)
            stopped_at_row = after if after < len(rows) else None
            break

    report = {
        "dry_run": not args.apply,
        "kind": args.kind,
        "total_rows": len(rows),
        "expected_rows": args.expected_rows,
        "chunks_sent": chunks_sent,
        "chunks_applied": chunks_applied,
        "summary": dict(summary),
        "changed_fields": dict(changed_fields.most_common()),
        "failures": failures,
        "stopped_at_row": stopped_at_row,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if failures or stopped_at_row is not None else 0


if __name__ == "__main__":
    import oryh_credentials as credentials

    sys.exit(credentials.run_cli(main))
