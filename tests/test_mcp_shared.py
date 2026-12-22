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


def rpc(workspace, method, *, endpoint=PATH, **params):
    client, headers = workspace
    response = client.post(endpoint, headers=headers, json={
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
    client, headers = workspace
    assert client.get("/.well-known/oauth-protected-resource/mcp").json()["resource"] == "http://testserver/mcp"
    for path in (PATH, "/mcp/v2"):
        compatibility = legacy and path == PATH
        assert client.get("/.well-known/oauth-protected-resource" + path).json()["resource"] == "http://testserver" + path
        assert client.get(path).status_code == 405
        for name in ("Claude Code", "Codex", "WorkBuddy"):
            init = rpc(workspace, "initialize", endpoint=path, clientInfo={"name": name})
            assert set(init["capabilities"]) == {"tools", "prompts", "resources"}
            assert ("oryh_request" in init["instructions"]) is compatibility
            names = {tool["name"] for tool in rpc(workspace, "tools/list", endpoint=path)["tools"]}
            if compatibility:
                assert names == {
                    "oryh_request", "oryh_get", "oryh_list", "oryh_detail", "builtin_object_types",
                    "object_directory", "setup_report", "upload_attachment",
                }
            else:
                assert len(names) == 12 and "oryh_request" not in names
                assert {"oryh_skill", "oryh_skills", "oryh_read", "oryh_write", "oryh_contract"} <= names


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
    denied = client.post("/mcp/v2", headers=headers, json=messages).json()
    assert all(item["error"]["code"] == -32602 for item in denied)
    assert tool(workspace, "oryh_request", **read) == before
    messages[1]["params"]["name"] = "oryh_write"
    messages[0]["params"]["name"] = "oryh_read"
    refused = client.post(PATH, headers=headers, json=messages).json()
    assert [item["error"]["code"] for item in refused] == [-32602, -32602]
    assert tool(workspace, "oryh_request", **write)["name"] == "Legacy customer"


def test_one_skill_catalog_with_endpoint_specific_examples(workspace, monkeypatch):
    monkeypatch.setattr(settings, "mcp_legacy_request_enabled", True)
    for method in ("prompts/list", "resources/list"):
        assert rpc(workspace, method) == rpc(workspace, method, endpoint="/mcp/v2")
    for endpoint in (PATH, "/mcp/v2"):
        prompt = rpc(workspace, "prompts/get", endpoint=endpoint, name="oryh-expense-submit")
        guide = prompt["messages"][0]["content"]["text"]
        resource = rpc(workspace, "resources/read", endpoint=endpoint,
                       uri="oryh://skills/oryh-expense-submit/references/api.md")
        reference = resource["contents"][0]["text"]
        assert "upload_attachment" in guide
        assert ("oryh_request" in reference) == (endpoint == PATH)
        for name in ("oryh_read", "oryh_write"):
            assert (name in reference) == (endpoint != PATH)
        unavailable = "oryh_write" if endpoint == PATH else "oryh_request"
        assert unavailable not in guide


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
