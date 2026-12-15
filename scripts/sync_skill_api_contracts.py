#!/usr/bin/env python3
"""Render each skill's `references/api-contract.md` from the server's contract.

A skill names the endpoints it uses in prose. Prose says what to do, not what
the parameter is called, what type it takes, or whether it is required — and
an agent that has to find out by trying spends the person's time on 422s. So
every product skill that names an endpoint carries a generated reference:
the operations it mentions, with query parameters, request-body fields (type,
required, enum, limits) and the summary, straight from the OpenAPI document.
Generated only; `tests/test_api_contracts.py` fails when a file drifts.

    python scripts/sync_skill_api_contracts.py          # write
    python scripts/sync_skill_api_contracts.py --check  # exit 1 when out of date
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.services.api_contract import (  # noqa: E402 — the repository root goes on the path first
    HEADER,
    PREFIX,
    _body_ref,
    _body_rows,
    _is_plain_path_id,
    _normalize,
    _operations,
    _param_row,
    _params,
    render_contract,
)

SKILLS = ROOT / "skills"
SPEC = ROOT / "frontend" / "openapi.json"
TARGET = "api-contract.md"
REQUEST_LINE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[A-Za-z0-9_\-/{}.]+)")

__all__ = ["HEADER", "PREFIX", "_body_ref", "_body_rows", "_is_plain_path_id", "_normalize", "_operations",
           "_param_row", "_params", "expected", "render"]


def _spec() -> dict:
    return json.loads(SPEC.read_text(encoding="utf-8"))


# A skill that names a collection at all works its whole family: the record
# routes, the verbs, the lines. The old rule kept only "METHOD /path" lines,
# so `PATCH {"status": "confirmed"}` written without its path, or a
# collection named in prose, left the very write a flow skill exists for out
# of its contract (F-10) — while api-conventions.md told the agent "what is
# not in the contract does not exist".
COLLECTION = re.compile(r"(?<![\w/])(/[a-z][a-z0-9-]*)(?=[/?`\s)\]}.,;:]|$)")
# roots whose members are named one by one, never as a family
FAMILY_NEVER_WIDENED = frozenset({"auth", "admin", "enterprise-pilot-applications", "oauth", "device", "mcp", "tenant"})
# every skill resolves people, works todos and reads option vocabularies
UNIVERSAL = (
    ("GET", "/employees"), ("GET", "/employees/{}"), ("GET", "/todos"), ("GET", "/todos/{}"),
    ("PATCH", "/todos/{}"), ("GET", "/type-options"),
)


def render(skill_dir: Path, spec: dict, ops: dict) -> str | None:
    mentioned: set[tuple[str, str]] = set()
    roots: set[str] = set()
    for md in sorted(skill_dir.rglob("*.md")):
        if md.name == TARGET:
            continue
        if skill_dir.name == "oryh-help" and md.parent.name == "references" and md.name != "faq.md":
            # the help skill's references are the user manual mirrored; the
            # endpoints they mention are the product's, not this skill's calls
            continue
        text = md.read_text(encoding="utf-8")
        for method, path in REQUEST_LINE.findall(text):
            if not path.startswith("/api/"):
                path = PREFIX + path
            mentioned.add((method, _normalize(path)))
        for match in COLLECTION.finditer(text):
            roots.add(match.group(1).strip("/"))
    if mentioned:
        # the family of every collection the skill names, plus the universal calls
        roots.update(path[len(PREFIX):].split("/")[1] for _m, path in mentioned if path.startswith(PREFIX + "/"))
        # identity and platform routes are not a family a skill "works": a
        # skill that names /auth/me must not inherit /auth/register, which
        # only the SaaS assembly serves — the open-core contract would name
        # an endpoint the open-core API does not have
        roots -= FAMILY_NEVER_WIDENED
        # a skill that quotes no write anywhere is a read-only skill: naming a
        # collection hands it the reads of the family, never the writes
        writes = any(m != "GET" for m, _p in mentioned)
        for method, path in ops:
            if path.startswith(PREFIX + "/") and path[len(PREFIX):].split("/")[1] in roots:
                if writes or method == "GET":
                    mentioned.add((method, path))
        mentioned.update((m, PREFIX + p) for m, p in UNIVERSAL if (m, PREFIX + p) in ops and (writes or m == "GET"))
    found = sorted(k for k in mentioned if k in ops)
    if not found:
        return None
    return render_contract(skill_dir.name, spec, [(m, ops[(m, p)]) for m, p in found])


def expected() -> dict[Path, str]:
    spec = _spec()
    ops = _operations(spec)
    out: dict[Path, str] = {}
    for skill_dir in sorted(p for p in SKILLS.iterdir() if p.is_dir() and not p.name.startswith("_")):
        if skill_dir.name == "oryh-help":
            # its references directory is the user manual mirrored, pinned as
            # such; the few live-fact calls it makes are documented in prose
            continue
        text = render(skill_dir, spec, ops)
        if text is not None:
            out[skill_dir / "references" / TARGET] = text
    return out


def main(argv: list[str]) -> int:
    check = "--check" in argv
    stale = []
    for path, text in expected().items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == text:
            continue
        stale.append(path)
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    if check and stale:
        for path in stale:
            print(f"out of date: {path.relative_to(ROOT)}")
        return 1
    print(f"{'stale' if check else 'wrote'} {len(stale)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
