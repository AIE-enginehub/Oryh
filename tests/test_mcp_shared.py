"""Shared MCP contract tests against a synthetic workspace and the real REST dispatcher."""

import pytest

from app.core.config import settings
from conftest import make_stack
from test_routing_trial import boot

PATH = "/mcp"


@pytest.fixture
def workspace(monkeypatch):
    monkeypatch.setattr(settings, "edition", "standalone")
    monkeypatch.setattr(settings, "standalone_seed_sample", True)
    with make_stack() as (client, _):
        headers = boot(client)
        client.cookies.clear()
        yield client, headers


def rpc(workspace, method, **params):
    client, headers = workspace
    response = client.post(PATH, headers=headers, json={
        "jsonrpc": "2.0", "id": 1, "method": method, "params": params,
    })
    assert response.status_code == 200
    return response.json()["result"]


def tool(workspace, tool_name, **arguments):
    result = rpc(workspace, "tools/call", name=tool_name, arguments=arguments)
    assert not result.get("isError"), result
    return result["structuredContent"]["data"]


@pytest.mark.parametrize("legacy", [False, True])
def test_shared_discovery_uses_the_deployment_policy(workspace, monkeypatch, legacy):
    monkeypatch.setattr(settings, "mcp_legacy_request_enabled", legacy)
    for name in ("Claude Code", "Codex", "WorkBuddy"):
        init = rpc(workspace, "initialize", clientInfo={"name": name})
        assert set(init["capabilities"]) == {"tools", "prompts", "resources"}
        tools = rpc(workspace, "tools/list")["tools"]
        assert len(tools) == 12 + legacy
        assert ("oryh_request" in {tool["name"] for tool in tools}) is legacy
        assert {"oryh_skill", "oryh_skills", "oryh_write"} <= {tool["name"] for tool in tools}


def test_cached_legacy_calls_are_refused_unless_enabled(workspace, monkeypatch):
    client, headers = workspace
    read = {"method": "GET", "path": "/customers"}
    write = {"method": "POST", "path": "/customers", "body": {"name": "Legacy customer"}}
    monkeypatch.setattr(settings, "mcp_legacy_request_enabled", False)
    messages = [
        {"jsonrpc": "2.0", "id": i, "method": "tools/call",
         "params": {"name": "oryh_request", "arguments": args}}
        for i, args in enumerate((read, write))
    ]
    before = tool(workspace, "oryh_read", path="/customers")
    denied = client.post(PATH, headers={**headers, "Host": "legacy.example.org"}, json=messages).json()
    assert len(denied) == 2
    assert all(item["error"]["code"] == -32602 and "unknown tool" in item["error"]["message"]
               for item in denied)
    malformed = client.post(PATH, headers=headers, json={
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "oryh_write", "arguments": [write]},
    }).json()
    assert malformed["error"]["code"] == -32602
    assert tool(workspace, "oryh_read", path="/customers") == before
    monkeypatch.setattr(settings, "mcp_legacy_request_enabled", True)
    assert tool(workspace, "oryh_request", **read) == before
    assert tool(workspace, "oryh_request", **write)["name"] == "Legacy customer"


def test_every_default_tool_executes_on_synthetic_data(workspace, monkeypatch):
    monkeypatch.setattr(settings, "mcp_legacy_request_enabled", False)
    remaining = {t["name"] for t in rpc(workspace, "tools/list")["tools"]}

    def call(tool_name, **args):
        result = rpc(workspace, "tools/call", name=tool_name, arguments=args)
        assert not result.get("isError"), (tool_name, result)
        assert result["content"][0]["text"]
        remaining.discard(tool_name)
        return result.get("structuredContent", {}).get("data")

    for name in ("builtin_object_types", "object_directory", "setup_report", "oryh_skills"):
        call(name)
    call("oryh_skill", name="oryh-help")
    call("oryh_contract", method="POST", path="/customers")
    call("oryh_read", path="/auth/me")
    customer = call("oryh_write", method="POST", path="/customers",
                    body={"name": "Directory sample"}, idempotency_key="sample-customer")
    call("oryh_list", collection="customers", filters={"size": 1})
    for name in ("oryh_get", "oryh_detail"):
        call(name, collection="customers", id=customer["id"])
    attachment = dict(filename="sample.pdf", content_type="application/pdf", content_base64="JVBERi0xLjQgc3R1Yg==")
    first = call("upload_attachment", **attachment)
    assert call("upload_attachment", **attachment)["id"] == first["id"]
    assert not remaining
