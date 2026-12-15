#!/usr/bin/env python3
"""Import historical quotations, orders, purchase orders or payments in chunks.

The mechanical half of a migration, done deterministically: chunking at the
server's 500-document cap, keeping every reported index global to YOUR file,
progress you can watch for twenty minutes, and ONE list of problem documents
at the end grouped by cause. The judgment half — which column meant what,
whether an unmatched customer should be created first or accepted as
historical text — happened in the conversation. Stdlib only.

Usage (from this skill's directory):

    python3 scripts/import_documents.py --kind quotations rows.json           # dry run
    python3 scripts/import_documents.py --kind quotations rows.json --apply
    python3 scripts/import_documents.py --kind orders rows.json --apply \
        --on-missing-reference snapshot

rows.json is a JSON array of document rows exactly as references/api.md
gives. Connection: the installed profile or --credentials <private-file>.

Prints progress per chunk to stderr and one JSON report on stdout:

    {"dry_run", "kind", "total_documents", "chunks_sent", "chunks_applied",
     "summary": {"total", "created", "updated", "unchanged", "failed"},
     "problems": {"unknown customer_code": ["QT-…", …], …},
     "stopped_at_row": N | null}

Re-running the same file is safe and is how an interrupted migration
resumes: already-imported documents come back `unchanged` in seconds.

Exit 0: every document imported. Exit 1: configuration or input problem.
Exit 2: some documents failed or the run stopped early — the report says
which, by document number.
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
import time
from contextlib import ExitStack
from pathlib import Path

if not (Path(__file__).parent / "oryh_credentials.py").exists():
    # The source checkout keeps the shared runtime one level above this skill.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_common" / "scripts"))
import oryh_credentials as credentials  # noqa: E402


SERVER_MAX_ROWS = 500
KINDS = {
    "quotations": "sales-quotations",
    "orders": "sales-orders",
    "purchase-orders": "purchase-orders",
    "payments": "payments",
}


def _post_chunk(client, path, payload):
    return client.post(f"/{path}/bulk", payload, timeout=600)[1]


def _cause(error: str) -> str:
    """Group problems by what the person must DO about them, not by the exact
    code that was missing — 1,240 documents citing 43 customers is one work
    item, and listing it 1,240 times helps nobody."""
    for pattern, cause in (
        (r"unknown customer_code", "unknown customer_code"),
        (r"unknown product_code", "unknown product_code"),
        (r"unknown sku_code", "unknown sku_code"),
        (r"unknown project_code", "unknown project_code"),
        (r"employee_code", "missing salesperson"),
        (r"vendor_code", "missing vendor"),
        (r"duplicate", "duplicate document number in the file"),
        (r"not a state", "status not in the tenant's state machine"),
        (r"adjustment pinned", "adjustment pinned to a line the document lacks"),
    ):
        if re.search(pattern, error):
            return cause
    return "other"


def main() -> int:
    with ExitStack() as files:
        return run(files)


def run(files: ExitStack) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("rows_file", help="JSON array of document rows")
    parser.add_argument("--kind", required=True, choices=sorted(KINDS))
    parser.add_argument("--apply", action="store_true", help="write for real (default is a dry run)")
    parser.add_argument("--on-error", choices=("skip", "abort"), default="skip")
    parser.add_argument("--on-existing", choices=("skip", "update"),
                        help="orders/payments: reuse matching source numbers, or apply corrections")
    parser.add_argument("--results-file", help="create a new JSONL file of indexed row receipts for downstream links")
    parser.add_argument(
        "--on-missing-reference", choices=("error", "snapshot"), default="error",
        help="error: report documents whose codes match nothing; snapshot: import them as text",
    )
    parser.add_argument("--chunk-size", type=int, default=SERVER_MAX_ROWS)
    credentials.arguments(parser)
    args = parser.parse_args()

    client = credentials.from_args(args)
    if not 1 <= args.chunk_size <= SERVER_MAX_ROWS:
        print(f"--chunk-size must be 1..{SERVER_MAX_ROWS}", file=sys.stderr)
        return 1

    try:
        with open(args.rows_file, encoding="utf-8") as handle:
            rows = json.load(handle)
    except (OSError, json.JSONDecodeError) as error:
        print(f"cannot read {args.rows_file}: {error}", file=sys.stderr)
        return 1
    if not isinstance(rows, list) or not rows:
        print(f"{args.rows_file} must be a non-empty JSON array of document rows", file=sys.stderr)
        return 1

    path = KINDS[args.kind]
    if args.on_existing and args.kind not in ("payments", "orders"):
        parser.error("--on-existing applies to orders and payments only")
    receipts = None
    if args.results_file:
        try:
            receipts = files.enter_context(open(args.results_file, "x", encoding="utf-8",
                                                opener=lambda path, flags: os.open(path, flags, 0o600)))
        except OSError as error:
            print(f"cannot create results file: {error}", file=sys.stderr)
            return 1
    summary = collections.Counter()
    problems: dict[str, list[str]] = collections.defaultdict(list)
    chunks_sent = chunks_applied = 0
    api_seconds = receipt_seconds = 0.0
    stopped_at_row = None
    total_chunks = (len(rows) + args.chunk_size - 1) // args.chunk_size

    for offset in range(0, len(rows), args.chunk_size):
        chunk = rows[offset : offset + args.chunk_size]
        started = time.monotonic()
        try:
            data = _post_chunk(client, path, {
                "rows": chunk,
                "dry_run": not args.apply,
                "on_error": args.on_error,
                "on_missing_reference": args.on_missing_reference,
                **({"on_existing": args.on_existing} if args.on_existing else {}),
            })
        except (credentials.CredentialError, OSError) as error:
            detail = str(error) if isinstance(error, credentials.CredentialError) else "connection failed"
            print(f"Stopped on rows {offset}..{offset + len(chunk) - 1}: {detail}", file=sys.stderr)
            stopped_at_row = offset
            break

        received = time.monotonic()
        api_seconds += received - started
        chunks_sent += 1
        chunks_applied += bool(data.get("applied"))
        summary.update(data["summary"])
        for result in data["results"]:
            if receipts:
                receipt = dict(result, index=offset + result["index"], applied=data["applied"])
                if not data["applied"]:
                    receipt.pop("id", None)
                print(json.dumps(receipt, ensure_ascii=False), file=receipts)
            if result.get("outcome") == "error":
                problems[_cause(result.get("error") or "")].append(result.get("number") or f"row {offset + result['index']}")
        if receipts:
            receipts.flush()
        receipt_seconds += time.monotonic() - received
        print(
            f"chunk {chunks_sent}/{total_chunks} "
            f"(rows {offset}..{offset + len(chunk) - 1}): {dict(data['summary'])}",
            file=sys.stderr,
        )

        if data["summary"].get("failed") and args.on_error == "abort":
            after = offset + len(chunk)
            stopped_at_row = after if after < len(rows) else None
            break

    report = {
        "dry_run": not args.apply,
        "kind": args.kind,
        "total_documents": len(rows),
        "chunks_sent": chunks_sent,
        "chunks_applied": chunks_applied,
        "api_seconds": round(api_seconds, 3),
        "receipt_processing_seconds": round(receipt_seconds, 3),
        "summary": dict(summary),
        "problems": {cause: numbers for cause, numbers in sorted(problems.items())},
        "stopped_at_row": stopped_at_row,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 2 if problems or stopped_at_row is not None else 0


if __name__ == "__main__":
    sys.exit(credentials.run_cli(main))
