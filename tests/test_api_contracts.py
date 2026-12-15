"""An agent should know an endpoint's parameters before its first call.

Skills say what to do with an endpoint; they cannot carry every parameter's
name, type and requiredness without drifting from the server. So each skill
that names an endpoint ships a generated `references/api-contract.md` rendered
from the OpenAPI document, and every such skill includes the one conventions
fragment (envelope, ids, lists, paging, writes, status codes). Both are pinned
here: the contract byte for byte, the fragment by presence.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from app.services.provisioning import PRODUCT_SKILLS_DIR

ROOT = Path(__file__).resolve().parents[1]
REQUEST_LINE = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/[A-Za-z0-9_\-/{}.]+)")


def _sync_module():
    spec = importlib.util.spec_from_file_location(
        "sync_skill_api_contracts", ROOT / "scripts" / "sync_skill_api_contracts.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _api_skills() -> list[Path]:
    out = []
    for d in sorted(PRODUCT_SKILLS_DIR.iterdir()):
        if not d.is_dir() or d.name.startswith("_"):
            continue
        prose = [p for p in d.rglob("*.md") if p.name != "api-contract.md"]
        if any(REQUEST_LINE.search(p.read_text(encoding="utf-8")) for p in prose):
            out.append(d)
    return out


def test_the_contract_files_are_the_openapi_document_byte_for_byte() -> None:
    expected = _sync_module().expected()
    assert expected, "no skill names an endpoint?"
    stale = [
        str(path.relative_to(ROOT))
        for path, text in expected.items()
        if not path.exists() or path.read_text(encoding="utf-8") != text
    ]
    assert not stale, (
        "api-contract.md drifted from the server's contract in: "
        + ", ".join(stale)
        + " — run `python scripts/sync_skill_api_contracts.py`"
    )
    orphans = [
        str(p.relative_to(ROOT))
        for p in PRODUCT_SKILLS_DIR.glob("*/references/api-contract.md")
        if p not in expected
    ]
    assert not orphans, f"contract files for skills that name no endpoint: {orphans}"


def test_every_skill_that_names_an_endpoint_carries_the_conventions() -> None:
    include = "{{include:_common/api-conventions.md}}"
    missing = [
        d.name for d in _api_skills()
        if not any(include in p.read_text(encoding="utf-8") for p in d.rglob("*.md"))
    ]
    assert not missing, f"skills calling the API without the conventions: {missing}"
    fragment = (PRODUCT_SKILLS_DIR / "_common" / "api-conventions.md").read_text(encoding="utf-8")
    for phrase in ("references/api-contract.md", "meta.total", "clamped", "One try per fact", "`409`"):
        assert phrase in fragment, phrase


def test_the_contract_names_what_an_agent_used_to_guess() -> None:
    contract = (PRODUCT_SKILLS_DIR / "oryh-timesheet-submit" / "references" / "api-contract.md").read_text(encoding="utf-8")
    assert "## POST /timesheet-headers" in contract
    assert "| `validate_only` | query | boolean | no |" in contract
    assert "| `entries` | array of objects (fields below) | optional |" in contract
    assert "| `employee_id` | string | required |" in contract
    assert "| `size` | query | integer (≥1) | no | paging — see the conventions in this skill |" in contract


def _expand(text: str) -> dict[str, dict[str, set[str]]]:
    """Read a compact contract back into, per operation, its parameter names
    and the body rows it accepts, resolving the shared tables and inline lists."""
    shared: dict[str, str] = {}
    bodies: dict[str, list[str]] = {}
    ops: dict[str, dict[str, set[str]]] = {}
    section = op = body_name = None
    in_body = False
    for line in text.splitlines():
        if line == "## Shared query parameters":
            section, op = "shared", None
            continue
        if line == "## Shared request bodies":
            section, op = "bodies", None
            continue
        if line.startswith("### ") and section == "bodies":
            body_name = line[4:]
            bodies[body_name] = []
            continue
        heading = re.match(r"^## (GET|POST|PUT|PATCH|DELETE) (\S+)", line)
        if heading:
            section, op, in_body = "op", f"{heading.group(1)} {heading.group(2)}", False
            ops[op] = {"params": set(), "body": set()}
            continue
        row = re.match(r"^\s*\| `([^`]+)` \|", line)
        if section == "shared" and row:
            shared[row.group(1)] = line
        elif section == "bodies" and body_name and line.lstrip().startswith("|") and not line.lstrip().startswith(("|---", "| field")):
            bodies[body_name].append(line)
        elif section == "op" and op:
            if line.startswith("Shared query: "):
                names = re.findall(r"`([^`]+)`", line)
                assert all(n in shared for n in names), (op, names)
                ops[op]["params"] |= {shared[n] for n in names}
            elif line.startswith("Optional string query: "):
                ops[op]["params"] |= {f"| `{n}` | query | string | no |  |" for n in re.findall(r"`([^`]+)`", line)}
            elif line.startswith("Body: "):
                ops[op]["body"] |= set(bodies[line[len("Body: "):]])
            elif line == "Body:":
                in_body = True
            elif line.lstrip().startswith("|") and not line.lstrip().startswith(("|---", "| field", "| parameter")):
                ops[op]["body" if in_body else "params"].add(line)
    return ops


def test_the_compact_contract_loses_no_parameter_or_field() -> None:
    """Generic parameters and repeated bodies are written once per file and
    named per operation (public issue C2). Expanded back, every operation
    must still carry every parameter row and body row the server defines —
    only a plain required string path id goes unlisted, as the header says."""
    sync = _sync_module()
    spec = sync._spec()
    ops = sync._operations(spec)
    for path, text in sync.expected().items():
        expanded = _expand(text)
        assert expanded, path
        for op_name, got in expanded.items():
            method, shown = op_name.split(" ", 1)
            _full, op = ops[(method, sync._normalize(sync.PREFIX + shown))]
            want_params = {sync._param_row(spec, p) for p in sync._params(op) if not sync._is_plain_path_id(spec, p)}
            assert got["params"] == want_params, (path.parent.parent.name, op_name)
            _ref, body = sync._body_ref(op)
            want_body = set(sync._body_rows(spec, body)) if body else set()
            assert got["body"] == want_body, (path.parent.parent.name, op_name)


def test_every_skill_with_the_conventions_ships_the_request_helper() -> None:
    """The conventions say "one call is one command — scripts/oryh_request.py in
    this skill's own directory"; a skill that says so and does not carry it
    sends the agent back to writing a script per request."""
    include = "{{include:_common/api-conventions.md}}"
    missing = [
        d.name for d in _api_skills()
        if any(include in p.read_text(encoding="utf-8") for p in d.rglob("*.md"))
        and not (d / "scripts" / "oryh_request.py").is_file()
    ]
    assert not missing, f"these carry the conventions but no scripts/oryh_request.py: {missing}"
    helper = (PRODUCT_SKILLS_DIR / "_common" / "scripts" / "oryh_request.py").read_text(encoding="utf-8")
    assert "Never retries" in helper and "credentials.from_args" in helper



def test_one_operation_is_served_on_demand_and_says_what_the_file_says() -> None:
    """An agent unsure of one parameter fetches that operation's contract, not
    the skill's whole list (public issue C3). The slice and the files are
    rendered by one module from one OpenAPI document, so for every operation
    any skill's file names, the slice carries exactly the same rows."""
    from app.services.api_contract import render_operation

    sync = _sync_module()
    spec = sync._spec()
    ops = sync._operations(spec)
    checked = set()
    for path, text in sync.expected().items():
        for op_name, rows in _expand(text).items():
            if op_name in checked:
                continue
            checked.add(op_name)
            method, shown = op_name.split(" ", 1)
            template, op = ops[(method, sync._normalize(sync.PREFIX + shown))]
            served = _expand(render_operation(spec, method, template, op))
            assert served == {op_name: rows}, (path.parent.parent.name, op_name)
    assert len(checked) > 100


def test_the_contract_route_and_the_mcp_tool_answer_one_operation() -> None:
    from conftest import make_client, provision_tenant

    with make_client([]) as client:
        t = provision_tenant(client, company_name="Slice Co", email="admin@slice-co.example")
        headers = {"X-API-Key": t["plain_text_api_key"]}

        assert client.get("/api/v1/api-contract", params={"method": "POST", "path": "/sales-orders"}).status_code == 401

        by_template = client.get("/api/v1/api-contract", headers=headers,
                                 params={"method": "POST", "path": "/sales-orders/{order_id}/submit"})
        assert by_template.status_code == 200, by_template.text
        data = by_template.json()["data"]
        assert data["path"] == "/sales-orders/{order_id}/submit"
        assert data["markdown"].startswith("## POST /sales-orders/{order_id}/submit")

        concrete = client.get("/api/v1/api-contract", headers=headers,
                              params={"method": "POST", "path": "/api/v1/sales-orders/0b9c/submit"})
        assert concrete.json()["data"] == data, "a concrete path finds the template it fills"

        created = client.get("/api/v1/api-contract", headers=headers, params={"method": "POST", "path": "/sales-orders"})
        markdown = created.json()["data"]["markdown"]
        assert "| `title` | string (≤200 chars) | required |" in markdown and "Shared query" not in markdown, \
            "a slice writes every row out: it points at no table the reader has not loaded"

        missing = client.get("/api/v1/api-contract", headers=headers, params={"method": "GET", "path": "/no-such-thing"})
        assert missing.status_code == 404
        wrong_method = client.get("/api/v1/api-contract", headers=headers, params={"method": "FETCH", "path": "/customers"})
        assert wrong_method.status_code == 422

        bearer = {"Authorization": f"Bearer {t['plain_text_api_key']}"}
        rpc = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
        tool = next(x for x in client.post("/mcp", json=rpc, headers=bearer).json()["result"]["tools"] if x["name"] == "oryh_contract")
        assert tool["annotations"]["readOnlyHint"] is True
        called = client.post("/mcp", headers=bearer, json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
            "name": "oryh_contract", "arguments": {"method": "post", "path": "/sales-orders/42/submit"}}}).json()["result"]
        assert not called.get("isError") and "## POST /sales-orders/{order_id}/submit" in called["content"][0]["text"]


def test_the_conventions_send_the_agent_to_one_operation_not_the_whole_list() -> None:
    fragment = (PRODUCT_SKILLS_DIR / "_common" / "api-conventions.md").read_text(encoding="utf-8")
    assert "fetch only that operation's contract" in fragment
    assert "GET /api-contract method=" in fragment and "`oryh_contract`" in fragment
    assert "not something to load before each task" in fragment
