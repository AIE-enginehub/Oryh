"""MCP — the second door. Stateless JSON-RPC behind the same service layer:
an unauthenticated call is refused with the discovery hint; tools are
bindings of the REST contract dispatched in process as the same principal
(so a 403 is the REST 403, and the audit stamp is the same); prompts and
resources are the caller's skills, by the caller's reach."""

from __future__ import annotations

from json import loads as _load_locale_json
from pathlib import Path as _LocalePath

# Exact multilingual fixtures; keep formatting and decisions at call sites.
_ZH_TEXT = _load_locale_json((_LocalePath(__file__).resolve().parent / 'locales/zh-CN/test_mcp.json').read_text(encoding="utf-8"))


import io
from json import loads
import zipfile

import pytest

from fastapi.testclient import TestClient

from conftest import make_client, provision_tenant, invite_member


def _rpc(client: TestClient, headers: dict, method: str, params: dict | None = None, request_id: int = 1):
    body = {"jsonrpc": "2.0", "id": request_id, "method": method}
    if params is not None:
        body["params"] = params
    return client.post("/mcp", json=body, headers=headers)


def test_an_unauthenticated_call_says_where_the_authorization_server_is() -> None:
    with make_client([]) as client:
        refused = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        assert refused.status_code == 401
        assert 'resource_metadata="' in refused.headers["www-authenticate"] and "/.well-known/oauth-protected-resource/mcp" in refused.headers["www-authenticate"]


def test_tools_are_the_rest_contract_bound_and_dispatched_as_the_same_principal() -> None:
    with make_client([]) as client:
        t = provision_tenant(client, company_name="MCP Co", email="admin@mcp-co.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        nobody = invite_member(client, admin, "nobody", [])
        bearer = {"Authorization": f"Bearer {nobody['X-API-Key']}"}

        init = _rpc(client, bearer, "initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
        assert init.status_code == 200
        result = init.json()["result"]
        assert result["protocolVersion"] == "2025-06-18" and "tools" in result["capabilities"]
        assert "versioned workspace data" in result["instructions"]

        notified = client.post("/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=bearer)
        assert notified.status_code == 202, "a notification is acknowledged with nothing to say"

        tools = {tool["name"] for tool in _rpc(client, bearer, "tools/list").json()["result"]["tools"]}
        assert {"oryh_read", "oryh_write", "oryh_list", "oryh_get", "builtin_object_types", "upload_attachment"} <= tools
        assert "oryh_request" not in tools

        client.post("/api/v1/customers", json={"name": _ZH_TEXT['TEXT_85DED9E803B8D55E']}, headers=admin)
        listed = _rpc(client, bearer, "tools/call", {"name": "oryh_list", "arguments": {"collection": "customers"}}).json()["result"]
        assert not listed.get("isError") and listed["structuredContent"]["data"][0]["name"] == _ZH_TEXT['TEXT_85DED9E803B8D55E'], listed

        forbidden = _rpc(client, bearer, "tools/call", {"name": "oryh_write", "arguments": {
            "method": "POST", "path": "/customers", "body": {"name": _ZH_TEXT['TEXT_337DBF6CB6F623DF']},
            "idempotency_key": "mcp-forbidden-1"}}).json()["result"]
        assert forbidden["isError"] and forbidden["structuredContent"]["detail"].startswith("requires") or "master_data.manage" in forbidden["content"][0]["text"], \
            "the REST 403 comes through the tool unchanged — same guards, same principal"

        outside = _rpc(client, bearer, "tools/call", {"name": "oryh_read", "arguments": {"path": "/not-a-collection"}}).json()["result"]
        assert outside["isError"] and "not an operation" in outside["content"][0]["text"]

        unknown = _rpc(client, bearer, "tools/call", {"name": "make_coffee", "arguments": {}}).json()
        assert unknown["error"]["code"] == -32602

        admin_bearer = {"Authorization": f"Bearer {t['plain_text_api_key']}"}
        created = _rpc(client, admin_bearer, "tools/call", {"name": "oryh_write", "arguments": {
            "method": "POST", "path": "/customers", "body": {"name": _ZH_TEXT['TEXT_7FEB5082185D6023']},
            "idempotency_key": "mcp-created-1"}}).json()["result"]
        assert not created.get("isError") and created["structuredContent"]["data"]["name"] == _ZH_TEXT['TEXT_7FEB5082185D6023']
        audit = client.get("/api/v1/audit-logs", params={"entity_type": "customer"}, headers=admin)
        if audit.status_code == 200:
            assert any(row.get("entity_id") == created["structuredContent"]["data"]["id"] for row in audit.json()["data"]), \
                "a write through MCP leaves the same audit row a REST write does"

        # a write cut off mid-call is repeated with the same idempotency_key and lands once
        args = {"method": "POST", "path": "/customers", "body": {"name": _ZH_TEXT['TEXT_9F05995737530266']}, "idempotency_key": "mcp-paper-1"}
        first = _rpc(client, admin_bearer, "tools/call", {"name": "oryh_write", "arguments": args}).json()["result"]
        again = _rpc(client, admin_bearer, "tools/call", {"name": "oryh_write", "arguments": args}).json()["result"]
        assert again["structuredContent"] == first["structuredContent"], "the retry is answered from the first attempt"
        names = [c["name"] for c in client.get("/api/v1/customers", headers=admin).json()["data"]]
        assert names.count(_ZH_TEXT['TEXT_9F05995737530266']) == 1


def test_reads_and_writes_are_separate_tools_and_the_old_one_still_answers(monkeypatch) -> None:
    """AIE-enginehub/Oryh#13 (B1): hosts approve by tool, so a read must never
    travel through a tool marked destructive. oryh_read refuses a write,
    oryh_write refuses a read and a call with no idempotency_key — each
    refusal names the tool and argument to use — and oryh_request still
    answers in compatibility mode, with its answer first and a migration hint after it."""
    from app.core.config import settings

    monkeypatch.setattr(settings, "mcp_legacy_request_enabled", True)
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Split Co", email="admin@split-co.example")
        bearer = {"Authorization": f"Bearer {t['plain_text_api_key']}"}

        def call(name: str, arguments: dict) -> dict:
            return _rpc(client, bearer, "tools/call", {"name": name, "arguments": arguments}).json()["result"]

        tools = {tool["name"]: tool for tool in _rpc(client, bearer, "tools/list").json()["result"]["tools"]}
        assert tools["oryh_read"]["annotations"]["readOnlyHint"] is True
        assert "method" not in tools["oryh_read"]["inputSchema"]["required"]
        assert tools["oryh_write"]["inputSchema"]["required"] == ["method", "path", "idempotency_key"]
        assert "GET" not in tools["oryh_write"]["inputSchema"]["properties"]["method"]["enum"]
        assert tools["oryh_request"]["description"].startswith("DEPRECATED")

        read = call("oryh_read", {"path": "/customers", "query": {"size": 5}})
        assert not read.get("isError") and read["structuredContent"]["data"] == []

        disguised = call("oryh_read", {"method": "POST", "path": "/customers", "body": {"name": "Sneaky"}})
        assert disguised["isError"] and "oryh_write" in disguised["content"][0]["text"]

        unkeyed = call("oryh_write", {"method": "POST", "path": "/customers", "body": {"name": "Unkeyed"}})
        assert unkeyed["isError"] and "idempotency_key" in unkeyed["content"][0]["text"] \
            and "UUID" in unkeyed["content"][0]["text"], "the refusal says how to repeat the call"
        as_read = call("oryh_write", {"method": "GET", "path": "/customers", "idempotency_key": "k-1"})
        assert as_read["isError"] and "oryh_read" in as_read["content"][0]["text"]
        names = [c["name"] for c in client.get("/api/v1/customers", headers={"X-API-Key": t["plain_text_api_key"]}).json()["data"]]
        assert "Sneaky" not in names and "Unkeyed" not in names, "a refused call writes nothing"

        written = call("oryh_write", {"method": "POST", "path": "/customers", "body": {"name": "Keyed"},
                                      "idempotency_key": "split-co-1"})
        assert not written.get("isError") and written["structuredContent"]["data"]["name"] == "Keyed"

        legacy = call("oryh_request", {"method": "GET", "path": "/customers"})
        assert not legacy.get("isError")
        assert legacy["structuredContent"]["data"][0]["name"] == "Keyed", "the old tool still answers"
        assert '"data"' in legacy["content"][0]["text"], "its answer stays first"
        assert "deprecated" in legacy["content"][-1]["text"] and "oryh_read" in legacy["content"][-1]["text"]


def test_prompts_and_resources_are_the_callers_skills() -> None:
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Prompt Co", email="admin@prompt-co.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        nobody = invite_member(client, admin, "nobody", [])
        bearer = {"Authorization": f"Bearer {nobody['X-API-Key']}"}

        prompts = {p["name"] for p in _rpc(client, bearer, "prompts/list").json()["result"]["prompts"]}
        assert "oryh-help" in prompts and "oryh-my-work" in prompts, "ungated skills reach everyone"
        assert "oryh-treasury" not in prompts, "a gated skill does not reach a credential without its capability"

        got = _rpc(client, bearer, "prompts/get", {"name": "oryh-help"}).json()["result"]
        text = got["messages"][0]["content"]["text"]
        assert "Documentation first" in text and "{{ORYH_API_BASE_URL}}" not in text, "rendered, placeholders resolved"

        denied = _rpc(client, bearer, "prompts/get", {"name": "oryh-treasury"}).json()
        assert denied["error"]["code"] == -32602

        resources = _rpc(client, bearer, "resources/list").json()["result"]["resources"]
        faq = next(r for r in resources if r["uri"] == "oryh://skills/oryh-help/references/faq.md")
        read = _rpc(client, bearer, "resources/read", {"uri": faq["uri"]}).json()["result"]
        assert "make them an admin" in read["contents"][0]["text"]


def test_skills_over_mcp_carry_no_key_script_or_bundle_upkeep() -> None:
    """The connection holds the credential and serves current text, so what an
    MCP agent reads names neither a key nor a script nor a re-sync — while the
    same skill downloaded as a bundle still does (tests/test_skill_delivery.py
    holds every skill's source to it; this holds the door that serves them)."""
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Door Co", email="admin@door-co.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        bearer = {"Authorization": f"Bearer {t['plain_text_api_key']}"}

        prompts = {p["name"] for p in _rpc(client, bearer, "prompts/list").json()["result"]["prompts"]}
        assert "oryh-expense-submit" in prompts
        assert "oryh-skill-sync" not in prompts, "re-syncing installed files means nothing over a connection"

        text = _rpc(client, bearer, "prompts/get", {"name": "oryh-expense-submit"}).json()["result"]["messages"][0]["content"]["text"]
        for said in ("X-API-Key", "api_key", "python3 scripts/", "GET /my/skills/manifest", "<!-- only:"):
            assert said not in text, said
        assert "upload_attachment" in text

        uris = {r["uri"] for r in _rpc(client, bearer, "resources/list").json()["result"]["resources"]}
        api_md = "oryh://skills/oryh-expense-submit/references/api.md"
        assert api_md in uris
        reference = _rpc(client, bearer, "resources/read", {"uri": api_md}).json()["result"]["contents"][0]["text"]
        assert "oryh_read" in reference and "oryh_write" in reference and "X-API-Key" not in reference
        assert "oryh_request" not in reference, "skills point at the split tools, not the deprecated one"
        assert not any("/scripts/" in uri or "/agents/" in uri for uri in uris), "scripts and runtime config are not reading material"
        script = _rpc(client, bearer, "resources/read", {"uri": "oryh://skills/oryh-expense-submit/scripts/upload_attachment.py"}).json()
        assert script["error"]["code"] == -32602

        bundle = client.get("/api/v1/my/skill-bundle", headers=admin)
        assert bundle.status_code == 200, bundle.text
        with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
            skill_md = next(n for n in archive.namelist() if n.endswith("expense-submit/SKILL.md"))
            bundled = archive.read(skill_md).decode()
        assert "credential_profile:" in bundled and "api_key:" not in bundled and "scripts/upload_attachment.py" in bundled and "<!-- only:" not in bundled


def test_publishing_a_skill_with_an_unpaired_delivery_block_is_refused() -> None:
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Author Co", email="admin@author-co.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        refused = client.post("/api/v1/skills", headers=admin, json={
            "name": "ac-broken", "title": "Broken", "description": "Use when testing.",
            "files": {"SKILL.md": "---\nname: ac-broken\n---\n<!-- only: bundle -->\nkey\n"},
        })
        assert refused.status_code == 422 and "never closed" in refused.text, refused.text


def test_the_prompt_carries_the_workspace_calibration_like_a_bundle_does() -> None:
    """A workspace's own refinement of a shipped skill rode every bundle and no
    prompt: an MCP agent read the catalog text and never the admin's sentence
    ("pay claims directly, no invoice"). The prompt appends the same section,
    under the same boundary, so the two doors say the same thing."""
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Tune Co", email="admin@tune-co.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        bearer = {"Authorization": f"Bearer {t['plain_text_api_key']}"}
        before = _rpc(client, bearer, "prompts/get", {"name": "oryh-payables"}).json()["result"]["messages"][0]["content"]["text"]
        assert "## Workspace calibration" not in before, "nothing to append until the workspace writes one"
        r = client.patch("/api/v1/skills/oryh-payables", headers=admin, json={"calibration": "Pay claims directly; this workspace never bills an expense claim."})
        assert r.status_code == 200, r.text
        after = _rpc(client, bearer, "prompts/get", {"name": "oryh-payables"}).json()["result"]["messages"][0]["content"]["text"]
        assert after.index("## Workspace calibration") > after.index("# ")
        assert "never bills an expense claim" in after and "the skill wins" in after


@pytest.mark.parametrize("version", ["2025-11-25", "2025-06-18", "2025-03-26"])
def test_protocol_negotiation_and_tool_discovery(version):
    """Exercise a strict client handshake against an isolated synthetic tenant."""
    with make_client([]) as client:
        tenant = provision_tenant(client, company_name="Protocol Test", email="protocol@example.test")
        headers = {"Authorization": f"Bearer {tenant['plain_text_api_key']}"}
        init = _rpc(client, headers, "initialize", {
            "protocolVersion": version, "capabilities": {},
            "clientInfo": {"name": "strict-desktop-test", "version": "1"},
        })
        assert init.status_code == 200
        assert init.json()["result"]["protocolVersion"] == version
        assert "MCP-Protocol-Version" not in init.headers
        headers["MCP-Protocol-Version"] = version
        notification = client.post("/mcp", headers=headers, json={
            "jsonrpc": "2.0", "method": "notifications/initialized",
        })
        assert notification.status_code == 202 and not notification.content
        listed = _rpc(client, headers, "tools/list")
        assert listed.status_code == 200
        tools = listed.json()["result"]["tools"]
        assert len(tools) == 12
        assert {"oryh_read", "oryh_write"} <= {tool["name"] for tool in tools}
        assert "oryh_request" not in {tool["name"] for tool in tools}
        assert all(tool["inputSchema"]["type"] == "object" for tool in tools)


def test_unknown_initialize_version_falls_back_but_invalid_transport_version_is_rejected():
    with make_client([]) as client:
        tenant = provision_tenant(client, company_name="Fallback Test", email="fallback@example.test")
        headers = {"X-API-Key": tenant["plain_text_api_key"]}
        for requested in ["2026-07-28", "unknown", ""]:
            init = _rpc(client, headers, "initialize", {"protocolVersion": requested})
            assert init.status_code == 200
            assert init.json()["result"]["protocolVersion"] == "2025-11-25"
        for invalid in ["2026-07-28", "unknown", ""]:
            rejected = _rpc(client, {**headers, "MCP-Protocol-Version": invalid}, "tools/list")
            assert rejected.status_code == 400
            assert "unsupported MCP-Protocol-Version" in rejected.json()["error"]["message"]
        # Legacy clients without a version header still reach discovery.
        assert _rpc(client, headers, "tools/list").status_code == 200


def test_mcp_tool_metadata_describes_operations_without_directing_skill_execution(monkeypatch):
    from app.api.mcp import INSTRUCTIONS, _available_tools
    from app.core.config import settings

    text = INSTRUCTIONS.lower()
    assert len(text.split()) <= 150
    assert all(word in text for word in ("preview", "inferred values", "explicit user confirmation",
                                         "403", "missing capability", "404", "not visible", "idempotency key"))
    monkeypatch.setattr(settings, "mcp_legacy_request_enabled", True)
    tools = {t["name"]: t for t in _available_tools()}
    assert len(tools) == 13
    for name, tool in tools.items():
        hints = tool["annotations"]
        assert len(name) <= 64 and tool["title"].strip() == hints["title"] != ""
        assert hints["readOnlyHint"] is (name not in {"oryh_request", "oryh_write", "upload_attachment"})
        assert hints["destructiveHint"] is not hints["readOnlyHint"]
        if {"path", "collection"} & tool["inputSchema"]["properties"].keys():
            assert "https://docs.oryh.ai/reference/rest/" in tool["description"]
    descriptions = " ".join(t["description"].lower() for t in tools.values())
    for phrase in ("fetch its skill", "follow it", "no skill, no write", "wait for an explicit yes",
                   "read the skill", "fetch the relevant skill", "then fetch it"):
        assert phrase not in text and phrase not in descriptions
    assert "user-confirmed" in tools["oryh_write"]["description"]
    assert "idempotency_key" in tools["oryh_write"]["description"]


def test_a_client_that_never_loads_prompts_gets_the_skills_through_tools() -> None:
    """Many clients show the agent tools and nothing else. oryh_skills and
    oryh_skill carry the prompts' text by the prompts' reach, so tools alone
    take an agent from fetching the skill to a keyed write."""
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Toolonly Co", email="admin@toolonly-co.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        nobody = invite_member(client, admin, "nobody", [])
        member = {"Authorization": f"Bearer {nobody['X-API-Key']}"}
        owner = {"Authorization": f"Bearer {t['plain_text_api_key']}"}

        def call(headers, name, arguments):
            return _rpc(client, headers, "tools/call", {"name": name, "arguments": arguments}).json()["result"]

        tools = {tool["name"]: tool for tool in _rpc(client, member, "tools/list").json()["result"]["tools"]}
        for name in ("oryh_skills", "oryh_skill"):
            assert tools[name]["annotations"]["readOnlyHint"] is True
        assert "reference file" in tools["oryh_skill"]["description"]

        listed = loads(call(member, "oryh_skills", {})["content"][0]["text"])["skills"]
        names = {s["name"] for s in listed}
        prompts = {p["name"] for p in _rpc(client, member, "prompts/list").json()["result"]["prompts"]}
        assert names == prompts, "the tool list is the prompt list: same reach"
        assert "oryh-help" in names and "oryh-treasury" not in names
        assert all(s["purpose"] and "\n" not in s["purpose"] and len(s["purpose"]) <= 240 for s in listed)

        gated = call(member, "oryh_skill", {"name": "oryh-treasury"})
        missing = call(member, "oryh_skill", {"name": "oryh-no-such-skill"})
        assert gated["isError"] and missing["isError"]
        assert "404" in gated["content"][0]["text"]
        assert gated["content"][0]["text"].replace("oryh-treasury", "X") == missing["content"][0]["text"].replace("oryh-no-such-skill", "X"), \
            "a gated skill and a missing one answer alike, as a REST 404 does"

        help_text = call(member, "oryh_skill", {"name": "oryh-help"})["content"][0]["text"]
        prompt = _rpc(client, member, "prompts/get", {"name": "oryh-help"}).json()["result"]["messages"][0]["content"]["text"]
        assert help_text.startswith(prompt), "the same text the prompt carries"
        assert "references/faq.md" in help_text, "the skill names its reference files"
        faq = call(member, "oryh_skill", {"name": "oryh-help", "reference": "references/faq.md"})
        assert "make them an admin" in faq["content"][0]["text"]
        script = call(member, "oryh_skill", {"name": "oryh-expense-submit", "reference": "scripts/upload_attachment.py"})
        assert script["isError"] and "404" in script["content"][0]["text"]

        r = client.patch("/api/v1/skills/oryh-payables", headers=admin, json={"calibration": "Pay claims directly; this workspace never bills an expense claim."})
        assert r.status_code == 200, r.text
        payables = call(owner, "oryh_skill", {"name": "oryh-payables"})["content"][0]["text"]
        assert "## Workspace calibration" in payables and "never bills an expense claim" in payables

        skill = call(owner, "oryh_skill", {"name": "oryh-master-data"})["content"][0]["text"]
        assert "confirm" in skill.lower()
        created = call(owner, "oryh_write", {"method": "POST", "path": "/customers", "body": {"name": "Tool Only Customer"},
                                             "idempotency_key": "mcp-tool-only-1"})
        assert not created.get("isError"), created
        assert client.get("/api/v1/customers", params={"keyword": "Tool Only"}, headers=admin).json()["data"]
