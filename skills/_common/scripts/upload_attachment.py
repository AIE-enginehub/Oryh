#!/usr/bin/env python3
"""Upload evidence files as oryh attachments.

The mechanical half of "upload the receipt", done deterministically: base64,
the 10 MB pre-check, the content-type guess, and the duplicate signal the
skill asks you to watch for. Stdlib only.

Usage (from this skill's directory):

    python3 scripts/upload_attachment.py invoice1.pdf train-ticket.jpg

Connection: the installed profile or --credentials <private-file>.

Prints a JSON array on stdout, one entry per file, in input order:

    {"file", "id", "sha256", "size_bytes", "created_at", "already_existed"}
                                 — or {"file", "error"} when that file failed.

`already_existed: true` means the server already held these exact bytes and
reused the stored row (HTTP 200); `false` means it stored them for the first
time (HTTP 201). The upload is idempotent per file content, so this is the
duplicate-receipt signal — tell the principal before filing an item against a
reused attachment. It comes from the server's own response code, so it is
right regardless of how recently the original was uploaded.

Exit 0: every file uploaded. Exit 1: configuration problem (no base URL or
API key). Exit 2: at least one file failed — including connection failures,
which are reported per file; the JSON names each failure.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import sys

import oryh_credentials as credentials


MAX_BYTES = 10 * 1024 * 1024  # server limit; checked here so the principal
# hears "this file is 14 MB" instead of an HTTP 413


def _upload_one(path: str, content_type: str | None, client) -> dict:
    if not os.path.isfile(path):
        return {"file": path, "error": "file not found"}
    with open(path, "rb") as handle:
        content = handle.read()
    if not content:
        return {"file": path, "error": "file is empty"}
    if len(content) > MAX_BYTES:
        return {"file": path, "error": f"file is {len(content) / 1024 / 1024:.1f} MB; the server accepts at most 10 MB"}
    local_sha = hashlib.sha256(content).hexdigest()
    payload = {
        "filename": os.path.basename(path),
        "content_type": content_type or mimetypes.guess_type(path)[0] or "application/octet-stream",
        "content_base64": base64.b64encode(content).decode("ascii"),
    }
    try:
        http_status, data = client.post("/attachments", payload, timeout=120)
    except credentials.CredentialError as error:
        return {"file": path, "error": str(error)}
    except OSError:
        return {"file": path, "error": "connection failed"}
    if data.get("sha256") != local_sha:
        return {"file": path, "error": "server sha256 does not match the local file; do not use this attachment id"}
    return {
        "file": path,
        "id": data["id"],
        "sha256": data["sha256"],
        "size_bytes": data["size_bytes"],
        "created_at": data["created_at"],
        "already_existed": http_status == 200,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("files", nargs="+", help="receipt/evidence files to upload")
    parser.add_argument("--content-type", help="override the guessed MIME type for every file")
    credentials.arguments(parser)
    args = parser.parse_args()

    client = credentials.from_args(args)

    results = [_upload_one(path, args.content_type, client) for path in args.files]
    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 2 if any("error" in entry for entry in results) else 0


if __name__ == "__main__":
    sys.exit(credentials.run_cli(main))
