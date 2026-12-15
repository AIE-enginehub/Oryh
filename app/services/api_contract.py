"""One renderer for the API contract an agent reads.

The skills' generated `references/api-contract.md` files
(`scripts/sync_skill_api_contracts.py`) and the single-operation contract
served on demand (`GET /api-contract`, the MCP `oryh_contract` tool) are both
rendered here from the OpenAPI document, so a slice can never say something
the whole file does not (public issues C2 and C3).
"""

from __future__ import annotations

import re
from collections import Counter

HEADER = (
    "<!-- generated from the API contract by the api-contract sync "
    "(sync_skill_api_contracts) — edit the server, not this file -->\n\n"
)
PREFIX = "/api/v1"

# CJK ideographs, CJK punctuation and full-width forms: prose in the export is English
_CJK = re.compile("[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")
_WS = re.compile(r"\s+")


def _normalize(path: str) -> str:
    return re.sub(r"\{[^}]*\}", "{}", path)


def _operations(spec: dict) -> dict[tuple[str, str], tuple[str, dict]]:
    table: dict[tuple[str, str], tuple[str, dict]] = {}
    for path, item in spec["paths"].items():
        shared = item.get("parameters", [])
        for method, op in item.items():
            if method == "parameters":
                continue
            merged = dict(op)
            merged["parameters"] = shared + op.get("parameters", [])
            table[(method.upper(), _normalize(path))] = (path, merged)
    return table


def _resolve(spec: dict, schema: dict) -> dict:
    seen = 0
    while "$ref" in schema and seen < 10:
        schema = spec["components"]["schemas"][schema["$ref"].rsplit("/", 1)[-1]]
        seen += 1
    if "allOf" in schema:
        merged: dict = {"properties": {}, "required": []}
        for part in schema["allOf"]:
            part = _resolve(spec, part)
            merged["properties"].update(part.get("properties", {}))
            merged["required"] += part.get("required", [])
        return merged
    return schema


def _english(text: str | None) -> str:
    """Prose in the export is English; a description written in Chinese is
    dropped here rather than shipped into the public tree."""
    if not text or _CJK.search(text):
        return ""
    return _WS.sub(" ", text).strip()


def _type(spec: dict, schema: dict) -> str:
    schema = _resolve(spec, schema)
    if "anyOf" in schema:
        parts = [_type(spec, s) for s in schema["anyOf"] if s.get("type") != "null"]
        parts = [p for p in parts if p]
        return " | ".join(dict.fromkeys(parts)) or "any"
    if "enum" in schema:
        return " | ".join(f"`{v}`" for v in schema["enum"])
    kind = schema.get("type", "object" if "properties" in schema else "any")
    if kind == "array":
        inner = schema.get("items", {})
        inner_r = _resolve(spec, inner)
        if "properties" in inner_r:
            return "array of objects (fields below)"
        return f"array of {_type(spec, inner)}"
    if kind == "string" and schema.get("format"):
        return schema["format"]
    limits = []
    if "maxLength" in schema:
        limits.append(f"≤{schema['maxLength']} chars")
    if "minimum" in schema:
        limits.append(f"≥{schema['minimum']}")
    if "maximum" in schema:
        limits.append(f"≤{schema['maximum']}")
    if "pattern" in schema:
        limits.append(f"pattern `{schema['pattern']}`")
    return kind + (f" ({', '.join(limits)})" if limits else "")


def _body_rows(spec: dict, schema: dict, indent: str = "") -> list[str]:
    schema = _resolve(spec, schema)
    props = schema.get("properties", {})
    required = set(schema.get("required", []))
    rows = []
    for name in sorted(props, key=lambda n: (n not in required, n)):
        prop = props[name]
        desc = _english(_resolve(spec, prop).get("description")) or _english(prop.get("description"))
        flag = "required" if name in required else "optional"
        rows.append(f"{indent}| `{name}` | {_type(spec, prop)} | {flag} | {desc} |")
        inner = _resolve(spec, prop)
        items = inner.get("items") if inner.get("type") == "array" else None
        if items and "properties" in _resolve(spec, items):
            rows.append(f"{indent}| ↳ each `{name}[]` item: | | | |")
            rows += _body_rows(spec, items, indent + "  ")
    return rows


# A parameter row the same in this many of a skill's operations is written
# once, at the top, and each operation names it; a request body schema shared
# by this many operations is written once the same way. Generic parameters
# (paging, order_by, created_at ranges) used to be repeated per endpoint and
# made up most of a contract's lines (public issue C2).
SHARED_PARAM_MIN = 3
SHARED_BODY_MIN = 2


def _param_row(spec: dict, p: dict) -> str:
    note = _english(p.get("description"))
    if "clamped to 200" in note:
        note = "paging — see the conventions in this skill"
    return (f"| `{p['name']}` | {p['in']} | {_type(spec, p.get('schema', {}))} | "
            f"{'yes' if p.get('required') else 'no'} | {note} |")


def _is_plain_path_id(spec: dict, p: dict) -> bool:
    return p.get("in") == "path" and p.get("required") and _type(spec, p.get("schema", {})) == "string" \
        and not _english(p.get("description"))


def _is_plain_optional_string(spec: dict, p: dict) -> bool:
    return p.get("in") == "query" and not p.get("required") and _type(spec, p.get("schema", {})) == "string" \
        and not _english(p.get("description"))


def _params(op: dict) -> list[dict]:
    return [p for p in op["parameters"] if p.get("in") in ("query", "path") and p["name"] != "X-API-Key"]


def _body_ref(op: dict) -> tuple[str | None, dict | None]:
    schema = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
    if not schema:
        return None, None
    ref = schema.get("$ref")
    return (ref.rsplit("/", 1)[-1] if ref else None), schema


def render_contract(skill: str, spec: dict, operations: list[tuple[str, tuple[str, dict]]]) -> str:
    # one definition per shared parameter name: its most common row
    by_name: dict[str, Counter] = {}
    for _method, (_path, op) in operations:
        for p in _params(op):
            if p["in"] == "query":
                by_name.setdefault(p["name"], Counter())[_param_row(spec, p)] += 1
    shared = {name: rows.most_common(1)[0][0] for name, rows in by_name.items()
              if rows.most_common(1)[0][1] >= SHARED_PARAM_MIN}
    bodies = Counter(ref for _m, (_p, op) in operations for ref in [_body_ref(op)[0]] if ref)
    shared_bodies = sorted(ref for ref, count in bodies.items() if count >= SHARED_BODY_MIN)

    lines = [HEADER.rstrip("\n"), "", f"# {skill}: API contract", "",
             "Every endpoint this skill names, with the parameters the server actually",
             "accepts. Paths are relative to the API root. Responses are `{data, meta}` and",
             "lists page with `page`/`size` (see the conventions in this skill).",
             "A `{name}` in a path is a required string id unless the endpoint lists it.",
             "`Shared query:` names parameters defined once in the table below;",
             "`Optional string query:` names optional string parameters with no notes;",
             "`Body: Name` names a request body defined once under Shared request bodies.", ""]
    if shared:
        lines += ["## Shared query parameters", "",
                  "| parameter | in | type | required | notes |", "|---|---|---|---|---|"]
        lines += [shared[name] for name in sorted(shared)]
        lines.append("")
    if shared_bodies:
        lines += ["## Shared request bodies", ""]
        for ref in shared_bodies:
            lines += [f"### {ref}", "", "| field | type | | notes |", "|---|---|---|---|"]
            lines += _body_rows(spec, {"$ref": f"#/components/schemas/{ref}"})
            lines.append("")

    for method, (path, op) in operations:
        shown = path[len(PREFIX):] if path.startswith(PREFIX) else path
        summary = _english(op.get("summary"))
        lines.append(f"## {method} {shown}" + (f" — {summary}" if summary else ""))
        params = _params(op)
        named = [p["name"] for p in params if p["in"] == "query" and shared.get(p["name"]) == _param_row(spec, p)]
        local = [p for p in params if p["name"] not in named and not _is_plain_path_id(spec, p)]
        plain = [p["name"] for p in local if _is_plain_optional_string(spec, p)]
        local = [p for p in local if p["name"] not in plain]
        said = []
        if named:
            said.append("Shared query: " + ", ".join(f"`{n}`" for n in named))
        if plain:
            said.append("Optional string query: " + ", ".join(f"`{n}`" for n in plain))
        if said:
            lines += said
        if local:
            lines += ["", "| parameter | in | type | required | notes |", "|---|---|---|---|---|"]
            lines += [_param_row(spec, p) for p in local]
        ref, body = _body_ref(op)
        if ref in shared_bodies:
            lines += ["", f"Body: {ref}"]
        elif body:
            lines += ["", "Body:", "", "| field | type | | notes |", "|---|---|---|---|"]
            lines += _body_rows(spec, body)
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def find_operation(ops: dict, method: str, path: str) -> tuple[str, dict] | None:
    """The operation a method and path name. The path may be the template
    (`/sales-orders/{order_id}/submit`) or a concrete one
    (`/sales-orders/42/submit`), with or without the API prefix."""
    method = method.upper()
    path = "/" + path.strip().lstrip("/").split("?", 1)[0].rstrip("/")
    if not path.startswith(PREFIX + "/") and path != PREFIX:
        path = PREFIX + path
    hit = ops.get((method, _normalize(path)))
    if hit:
        return hit
    segments = path.split("/")
    for (m, template), found in ops.items():
        if m != method:
            continue
        parts = template.split("/")
        if len(parts) == len(segments) and all(p == "{}" or p == s for p, s in zip(parts, segments)):
            return found
    return None


def render_operation(spec: dict, method: str, path: str, op: dict) -> str:
    """One operation's contract, every parameter and body row written out:
    nothing points at a shared table the reader has not loaded."""
    shown = path[len(PREFIX):] if path.startswith(PREFIX) else path
    summary = _english(op.get("summary"))
    lines = [f"## {method.upper()} {shown}" + (f" — {summary}" if summary else "")]
    params = [p for p in _params(op) if not _is_plain_path_id(spec, p)]
    if params:
        lines += ["", "| parameter | in | type | required | notes |", "|---|---|---|---|---|"]
        lines += [_param_row(spec, p) for p in params]
    _ref, body = _body_ref(op)
    if body:
        lines += ["", "Body:", "", "| field | type | | notes |", "|---|---|---|---|"]
        lines += _body_rows(spec, body)
    lines += ["", "A `{name}` in the path is a required string id unless listed above."]
    return "\n".join(lines) + "\n"
