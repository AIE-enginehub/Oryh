"""Synthetic OAuth client registration; no production data or network."""
import json
import re
from urllib.parse import parse_qs, urlsplit
import pytest
from pydantic import SecretStr
from conftest import make_client
from test_oauth import _person, _login, _pkce
from app.core.config import settings

CALLBACK = "workbuddy://workbuddy/mcp/connector%3Aoryh/oauth/callback"
CLOUD_CALLBACK = "https://open.workbuddy.cn/oauth/callback/connectivity"
QUALITY_CALLBACK = "https://www.workbuddy.cn/console/as/p/connector/oauth/oryh/connect"
GLAMA_INSPECTOR_CALLBACK = "https://glama.ai/mcp/inspector/oauth/callback"
GLAMA_APP_CALLBACK = "https://glama.ai/api/app/mcp/oauth/callback"
GLAMA_APP_LOOPBACK_CALLBACK = "http://localhost:6749/callback"


def test_registration_is_opt_in(monkeypatch):
    monkeypatch.setattr(settings, "oauth_dynamic_registration_enabled", False)
    monkeypatch.setattr(settings, "oauth_glama_registration_enabled", False)
    with make_client() as client:
        assert "registration_endpoint" not in client.get('/.well-known/oauth-authorization-server').json()
        assert client.post('/oauth/register', json={'redirect_uris': [CALLBACK]}).status_code == 404


@pytest.mark.parametrize(('uri', 'fallback'), [
    (CALLBACK, None), ('http://127.0.0.1:53421/oauth/callback', None),
    (CLOUD_CALLBACK, None), (QUALITY_CALLBACK, None),
    (GLAMA_INSPECTOR_CALLBACK, None), (GLAMA_APP_CALLBACK, None),
    (GLAMA_APP_CALLBACK, GLAMA_APP_LOOPBACK_CALLBACK),
])
def test_registered_client_pkce_consent_and_tool_discovery(monkeypatch, uri, fallback):
    workbuddy = uri in (CALLBACK, CLOUD_CALLBACK, QUALITY_CALLBACK)
    split = workbuddy or uri == GLAMA_INSPECTOR_CALLBACK
    monkeypatch.setattr(settings, "mcp_legacy_request_enabled", split)
    path = "/mcp/v2" if split and not workbuddy else "/mcp"
    other = "/mcp" if path == "/mcp/v2" else "/mcp/v2"
    glama = uri in (GLAMA_INSPECTOR_CALLBACK, GLAMA_APP_CALLBACK)
    monkeypatch.setattr(settings, "oauth_dynamic_registration_enabled", not glama)
    monkeypatch.setattr(settings, "oauth_glama_registration_enabled", glama)
    monkeypatch.setattr(settings, "oauth_workbuddy_connectivity_callback_enabled", uri == CLOUD_CALLBACK)
    monkeypatch.setattr(settings, "oauth_workbuddy_quality_evaluation_callback_enabled", uri == QUALITY_CALLBACK)
    with make_client() as client:
        assert client.get('/.well-known/oauth-authorization-server').json()['registration_endpoint'].endswith('/oauth/register')
        redirects = [uri, fallback] if fallback else [uri]
        r = client.post('/oauth/register', json={'redirect_uris': redirects, 'client_name': 'Synthetic MCP client', 'grant_types': ['authorization_code', 'refresh_token'], 'token_endpoint_auth_method': 'none'})
        assert r.status_code == 201, r.text
        registration = r.json()
        assert registration['redirect_uris'] == redirects
        assert 'client_secret' not in registration
        person = _person(client)
        _login(client, person['email'], person['password'])
        verifier, challenge = _pkce()
        params = {'client_id': registration['client_id'], 'redirect_uri': uri, 'response_type': 'code', 'code_challenge': challenge, 'code_challenge_method': 'S256', 'state': 'synthetic', 'resource': 'http://testserver' + path}
        assert client.get('/oauth/authorize', params={**params, 'redirect_uri': uri + '?changed=true'}, follow_redirects=False).status_code == 400
        assert client.get('/oauth/authorize', params={**params, 'client_id': 'urn:oryh:oauth-client:invalid'}, follow_redirects=False).status_code == 400
        page = client.get('/oauth/authorize', params=params)
        assert page.status_code == 200, page.text
        consent = re.search(r'name="consent" value="([^"]+)"', page.text).group(1)
        approved = client.post('/oauth/authorize', data={**params, 'decision': 'approve', 'consent': consent}, follow_redirects=False)
        assert approved.status_code == 303, approved.text
        code = parse_qs(urlsplit(approved.headers['location']).query)['code'][0]
        exchange = {'grant_type': 'authorization_code', 'client_id': registration['client_id'], 'redirect_uri': uri, 'code': code, 'code_verifier': verifier}
        assert client.post('/oauth/token', data={**exchange, 'code_verifier': 'wrong'}).status_code == 400
        swapped = client.post('/oauth/token', data={**exchange, 'resource': 'http://testserver' + other})
        assert swapped.json()['error'] == 'invalid_target'
        result = client.post('/oauth/token', data=exchange)
        assert result.status_code == 200, result.text
        assert client.post('/oauth/token', data=exchange).status_code == 400
        client.cookies.clear()
        headers = {'Authorization': 'Bearer ' + result.json()['access_token']}
        for method, params in [('initialize', {'protocolVersion': '2025-11-25', 'capabilities': {}, 'clientInfo': {'name': 'synthetic', 'version': '1'}}), ('tools/list', {})]:
            response = client.post(path, headers=headers, json={'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
            assert response.status_code == 200, response.text
            assert 'error' not in response.json(), response.text
            if method == 'initialize':
                assert response.json()['result']['protocolVersion'] == '2025-11-25'
                headers['MCP-Protocol-Version'] = '2025-11-25'
            else:
                assert len(response.json()['result']['tools']) == (8 if workbuddy else 12)
        if workbuddy:
            assert approved.headers["location"].startswith(uri + "?")
            assert parse_qs(urlsplit(approved.headers["location"]).query)["state"] == ["synthetic"]
        _check_shared_tools(client, headers, path, legacy=workbuddy)
        refused = client.post('/oauth/token', data={
            'grant_type': 'refresh_token', 'resource': 'http://testserver' + other,
            'refresh_token': result.json()['refresh_token'],
        })
        assert refused.json()['error'] == 'invalid_target'
        refreshed = client.post('/oauth/token', data={
            'grant_type': 'refresh_token',
            'client_id': registration['client_id'],
            'refresh_token': result.json()['refresh_token'],
        })
        assert refreshed.status_code == 200, refreshed.text
        headers['Authorization'] = 'Bearer ' + refreshed.json()['access_token']
        response = client.post(path, headers=headers, json={
            'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list',
        })
        assert response.status_code == 200
        assert len(response.json()['result']['tools']) == (8 if workbuddy else 12)
        _check_shared_tools(client, headers, path, legacy=workbuddy)
        assert client.post(path, json={'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}).status_code == 401


def _check_shared_tools(client, headers, path, *, legacy):
    other = "/mcp" if path == "/mcp/v2" else "/mcp/v2"
    for auth in (headers, {"X-API-Key": headers["Authorization"].split()[1]}):
        denied = client.post(other, headers=auth, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert denied.status_code == 401
        assert denied.headers["www-authenticate"].endswith(other + '"')

    def rpc(method, **params):
        response = client.post(path, headers=headers, json={
            "jsonrpc": "2.0", "id": 3, "method": method, "params": params,
        })
        assert response.status_code == 200
        result = response.json()["result"]
        assert not result.get("isError")
        return result

    names = {tool["name"] for tool in rpc("tools/list")["tools"]}
    if legacy:
        assert "oryh_request" in names and "oryh_write" not in names
        response = rpc("tools/call", name="oryh_request", arguments={"method": "GET", "path": "/auth/me"})
        assert json.loads(response["content"][0]["text"])["data"]["email"] == "admin@oauth-co.example"
        return
    assert {"oryh_skills", "oryh_skill", "oryh_read", "oryh_write"} <= names
    assert "oryh_request" not in names
    assert "oryh_create_quote_draft" not in names
    listing = rpc("tools/call", name="oryh_skills", arguments={})
    assert "oryh-help" in {s["name"] for s in json.loads(listing["content"][0]["text"])["skills"]}
    skill = rpc("tools/call", name="oryh_skill", arguments={"name": "oryh-help"})
    assert "references/faq.md" in skill["content"][0]["text"]
    identity = rpc("tools/call", name="oryh_read", arguments={"path": "/auth/me"})
    assert identity["structuredContent"]["data"]["email"] == "admin@oauth-co.example"


def test_glama_only_registration_rejects_other_callbacks(monkeypatch):
    monkeypatch.setattr(settings, "oauth_dynamic_registration_enabled", False)
    monkeypatch.setattr(settings, "oauth_glama_registration_enabled", True)
    with make_client() as client:
        for uri in (
            CALLBACK, 'http://127.0.0.1:53421/oauth/callback',
            GLAMA_APP_LOOPBACK_CALLBACK,
            GLAMA_APP_CALLBACK + '/', GLAMA_APP_CALLBACK + '?alternate=true',
            GLAMA_INSPECTOR_CALLBACK.replace('glama.ai', 'glama.ai.example.test'),
        ):
            response = client.post('/oauth/register', json={'redirect_uris': [uri]})
            assert response.status_code == 400
            assert response.json()['error'] == 'invalid_redirect_uri'
        for redirects in (
            [GLAMA_APP_CALLBACK, GLAMA_APP_LOOPBACK_CALLBACK + '/'],
            [GLAMA_APP_CALLBACK, GLAMA_APP_LOOPBACK_CALLBACK.replace('6749', '6750')],
            [GLAMA_APP_CALLBACK, GLAMA_APP_LOOPBACK_CALLBACK + '?test=1'],
            [GLAMA_INSPECTOR_CALLBACK, GLAMA_APP_LOOPBACK_CALLBACK],
            [GLAMA_APP_CALLBACK, GLAMA_APP_LOOPBACK_CALLBACK, GLAMA_INSPECTOR_CALLBACK],
        ):
            response = client.post('/oauth/register', json={'redirect_uris': redirects})
            assert response.status_code == 400
            assert response.json()['error'] == 'invalid_redirect_uri'
        monkeypatch.setattr(settings, "oauth_dynamic_registration_enabled", True)
        monkeypatch.setattr(settings, "oauth_glama_registration_enabled", False)
        response = client.post('/oauth/register', json={'redirect_uris': [GLAMA_APP_CALLBACK]})
        assert response.status_code == 400


def test_glama_ownership_proof_requires_configuration(monkeypatch):
    path = '/mcp/.well-known/glama.json'
    monkeypatch.setattr(settings, "glama_connector_claim", None)
    with make_client() as client:
        assert client.get(path).status_code == 404
        monkeypatch.setattr(settings, "glama_connector_claim", SecretStr('synthetic-proof'))
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 200
        assert response.headers['Cache-Control'] == 'no-store'
        assert response.json() == {
            '$schema': 'https://glama.ai/mcp/schemas/connector.json', 'claim': 'synthetic-proof',
        }


@pytest.mark.parametrize('uri', ['https://evil.example/callback', 'http://localhost:1234/oauth/callback', 'http://127.0.0.1.evil.example:1234/oauth/callback', 'http://user@127.0.0.1:1234/oauth/callback', 'http://127.0.0.1:1234/oauth/callback#fragment', 'workbuddy://evil/mcp/a/oauth/callback', 'javascript:alert(1)', 'http://127.0.0.1:99999/oauth/callback'])
def test_unsafe_callback_rejected(monkeypatch, uri):
    monkeypatch.setattr(settings, 'oauth_dynamic_registration_enabled', True)
    with make_client() as client:
        response = client.post('/oauth/register', json={'redirect_uris': [uri]})
        assert response.status_code == 400
        assert response.json()['error'] == 'invalid_redirect_uri'


def test_rejected_callback_audit_log_contains_only_redirect_metadata(monkeypatch, caplog):
    monkeypatch.setattr(settings, 'oauth_dynamic_registration_enabled', True)
    uri = 'https://quality.example.test/oauth/callback'
    with caplog.at_level('WARNING', logger='oryh.oauth'), make_client() as client:
        response = client.post('/oauth/register', json={
            'redirect_uris': [uri],
            'client_name': 'must-not-appear-in-the-audit-log',
        })
    assert response.status_code == 400
    assert caplog.messages == [
        f"OAuth client registration rejected redirect_uris={[uri]!r}",
    ]
    assert 'must-not-appear-in-the-audit-log' not in caplog.text


@pytest.mark.parametrize(('enabled', 'uri'), [
    (False, CLOUD_CALLBACK),
    (True, CLOUD_CALLBACK + '?other=true'),
    (True, CLOUD_CALLBACK + '#fragment'),
    (True, CLOUD_CALLBACK + '/'),
    (True, CLOUD_CALLBACK.replace('open.workbuddy.cn', 'other.workbuddy.cn')),
    (True, CLOUD_CALLBACK.replace('open.workbuddy.cn', 'open.workbuddy.cn.example.test')),
])
def test_cloud_registration_requires_the_enabled_exact_callback(monkeypatch, enabled, uri):
    monkeypatch.setattr(settings, "oauth_dynamic_registration_enabled", True)
    monkeypatch.setattr(settings, "oauth_workbuddy_connectivity_callback_enabled", enabled)
    with make_client() as client:
        response = client.post('/oauth/register', json={'redirect_uris': [uri]})
        assert response.status_code == 400
        assert response.json()['error'] == 'invalid_redirect_uri'


@pytest.mark.parametrize(('enabled', 'uri'), [
    (False, QUALITY_CALLBACK),
    (True, QUALITY_CALLBACK + '?other=true'),
    (True, QUALITY_CALLBACK + '#fragment'),
    (True, QUALITY_CALLBACK + '/'),
    (True, QUALITY_CALLBACK.replace('www.workbuddy.cn', 'open.workbuddy.cn')),
    (True, QUALITY_CALLBACK.replace('www.workbuddy.cn', 'www.workbuddy.cn.example.test')),
])
def test_quality_registration_requires_the_enabled_exact_callback(monkeypatch, enabled, uri):
    monkeypatch.setattr(settings, "oauth_dynamic_registration_enabled", True)
    monkeypatch.setattr(settings, "oauth_workbuddy_quality_evaluation_callback_enabled", enabled)
    with make_client() as client:
        response = client.post('/oauth/register', json={'redirect_uris': [uri]})
        assert response.status_code == 400
        assert response.json()['error'] == 'invalid_redirect_uri'


@pytest.mark.parametrize(('connectivity_enabled', 'quality_enabled', 'rejected_uri'), [
    (True, False, QUALITY_CALLBACK),
    (False, True, CLOUD_CALLBACK),
])
def test_workbuddy_callback_switches_are_independent(
    monkeypatch, connectivity_enabled, quality_enabled, rejected_uri
):
    monkeypatch.setattr(settings, "oauth_dynamic_registration_enabled", True)
    monkeypatch.setattr(
        settings, "oauth_workbuddy_connectivity_callback_enabled", connectivity_enabled
    )
    monkeypatch.setattr(
        settings, "oauth_workbuddy_quality_evaluation_callback_enabled", quality_enabled
    )
    with make_client() as client:
        response = client.post('/oauth/register', json={'redirect_uris': [rejected_uri]})
        assert response.status_code == 400
        assert response.json()['error'] == 'invalid_redirect_uri'


@pytest.mark.parametrize('extra', [{'token_endpoint_auth_method': 'client_secret_post'}, {'grant_types': ['client_credentials']}, {'scope': 'admin'}, {'client_name': ['bad']}, {'response_types': ['token']}])
def test_unsupported_metadata_rejected(monkeypatch, extra):
    monkeypatch.setattr(settings, 'oauth_dynamic_registration_enabled', True)
    with make_client() as client:
        assert client.post('/oauth/register', json={'redirect_uris': [CALLBACK], **extra}).status_code == 400


def test_invalid_and_oversized_registration_bodies(monkeypatch):
    monkeypatch.setattr(settings, 'oauth_dynamic_registration_enabled', True)
    with make_client() as client:
        for body in [b'{', b'[]', b'x' * 16385]:
            assert client.post('/oauth/register', content=body).status_code == 400
