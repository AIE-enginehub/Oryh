from __future__ import annotations

from json import loads as _load_locale_json
from pathlib import Path as _LocalePath

# Exact multilingual fixtures; keep formatting and decisions at call sites.
_ZH_TEXT = _load_locale_json((_LocalePath(__file__).resolve().parent / 'locales/zh-CN/test_device_flow.json').read_text(encoding="utf-8"))


import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings

from conftest import invite_member, provision_tenant as bootstrap_tenant


def provision_member(client: TestClient) -> dict:
    """Tenant with one linked member; returns service headers + member login."""
    data = bootstrap_tenant(client, company_name="Device Co", email="admin@device-co.com", password="device-pass1")
    service = {"X-API-Key": data["plain_text_api_key"]}
    wang = invite_member(client, service, "wang", role="member", email="wang@device-co.com", employee=_ZH_TEXT['TEXT_F5C982AE4094EF29'],
                         password="member-pass1", key=False)
    client.cookies.clear()
    return {"service": service, "user_id": wang.user_id, "email": wang.email, "password": wang.password}


def start_flow(client: TestClient, client_name: str = "WorkBuddy on test") -> dict:
    response = client.post("/api/v1/auth/device/start", json={"client_name": client_name})
    assert response.status_code == 201, response.text
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Idempotency-Replayable"] == "false"
    return response.json()["data"]


def poll(client: TestClient, device_code: str):
    return client.post("/api/v1/auth/device/token", json={"device_code": device_code})


def web_login(client: TestClient, email: str, password: str, next_url: str = "") -> None:
    data = {"email": email, "password": password}
    if next_url:
        data["next"] = next_url
    response = client.post("/web/login", data=data, follow_redirects=False)
    assert response.status_code == 303, response.text


def test_device_flow_happy_path(client: TestClient) -> None:
    ctx = provision_member(client)
    grant = start_flow(client)
    assert grant["verification_uri_complete"].endswith(f"/web/device?code={grant['user_code']}")
    assert "-" in grant["user_code"]

    # before approval: pending
    assert poll(client, grant["device_code"]).json()["data"]["status"] == "pending"

    # unauthenticated approval page bounces through login and back
    response = client.get(f"/web/device?code={grant['user_code']}", follow_redirects=False)
    assert response.status_code == 303
    assert "/web/login?next=" in response.headers["location"]

    web_login(client, ctx["email"], ctx["password"], next_url=f"/web/device?code={grant['user_code']}")
    page = client.get(f"/web/device?code={grant['user_code']}")
    assert "WorkBuddy on test" in page.text and grant["user_code"] in page.text
    # the shell's console link, in whichever language the shell is speaking
    assert 'href="/console/dashboard"' in page.text
    assert _ZH_TEXT['TEXT_567B91C0859B9637'] in page.text or "Open the console" in page.text
    assert _ZH_TEXT['TEXT_FE2F211AED73C260'] not in page.text

    approved = client.post("/web/device/approve", data={"code": grant["user_code"]})
    assert approved.status_code == 200 and "Device connected" in approved.text
    assert "Access credentials" in approved.text
    assert "API Keys" not in approved.text

    result = poll(client, grant["device_code"]).json()["data"]
    assert result["status"] == "approved"
    assert result["user"]["email"] == ctx["email"]
    assert result["tenant"] == "Device Co"
    # the agent is told which company it just connected to, in the form its
    # skills and install directory carry
    assert result["tenant_slug"] == "device-co"
    assert result["install_dir"] == "oryh-skills-device-co"
    key = result["api_key"]
    # The handover is a PAIR now: the key expires, the refresh token renews it
    # without another browser round-trip. Prefixes differ on purpose, so one
    # pasted where the other belongs fails loudly.
    assert result["refresh_token"].startswith("calwr_")
    assert result["expires_at"] is not None

    # the key is user-bound and pulls the personal bundle
    me = client.get("/api/v1/auth/me", headers={"X-API-Key": key}).json()["data"]
    assert me["email"] == ctx["email"]
    assert me["tenant"]["slug"] == "device-co"
    bundle = client.get("/api/v1/my/skill-bundle", headers={"X-API-Key": key})
    assert bundle.status_code == 200
    archive = zipfile.ZipFile(io.BytesIO(bundle.content))
    for name in archive.namelist():
        body = archive.read(name)
        assert not any(secret.encode() in body for secret in (key, result["refresh_token"])), name
    roots = {name.split("/")[0] for name in archive.namelist()}
    # the company's own directory, plus the shared bootstrap skill that belongs
    # to the machine rather than to any one employer
    assert roots == {"oryh-skills-device-co", "oryh-connect"}
    assert "oryh-connect/SKILL.md" in archive.namelist()
    tenant_skills = {
        name[len("oryh-skills-device-co/") :].split("/")[0]
        for name in archive.namelist()
        if name.startswith("oryh-skills-device-co/") and name.count("/") >= 2
    }
    assert "oryh-device-co-skill-sync" in tenant_skills
    rendered = archive.read("oryh-skills-device-co/oryh-device-co-my-work/SKILL.md").decode()
    assert key not in rendered and me["credential_profile"] in rendered
    # the shared copy is the same file for every employer, so it must never
    # carry this company's credential
    shared_connect = archive.read("oryh-connect/SKILL.md").decode()
    assert key not in shared_connect and "calw_" not in shared_connect

    # one-shot delivery: the same device_code cannot be polled again
    replay = poll(client, grant["device_code"])
    assert replay.status_code == 400
    assert "already used" in replay.json()["detail"]

    # both sides of the handshake are audited
    audit = client.get("/api/v1/audit-logs?action=device.authorized", headers=ctx["service"]).json()
    assert audit["meta"]["total"] == 1
    assert audit["data"][0]["detail"]["client_name"] == "WorkBuddy on test"
    audit = client.get("/api/v1/audit-logs?action=device.connected", headers=ctx["service"]).json()
    assert audit["meta"]["total"] == 1


def test_device_flow_deny(client: TestClient) -> None:
    ctx = provision_member(client)
    grant = start_flow(client)
    web_login(client, ctx["email"], ctx["password"])
    denied = client.post("/web/device/deny", data={"code": grant["user_code"]})
    assert denied.status_code == 200 and "denied" in denied.text.lower()
    assert poll(client, grant["device_code"]).json()["data"]["status"] == "denied"
    # a denied code can no longer be approved
    retry = client.post("/web/device/approve", data={"code": grant["user_code"]})
    assert "no longer pending" in retry.text


def test_device_flow_expiry(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    ctx = provision_member(client)
    monkeypatch.setattr(settings, "device_code_ttl_minutes", 0)
    grant = start_flow(client)
    assert poll(client, grant["device_code"]).json()["data"]["status"] == "expired"
    web_login(client, ctx["email"], ctx["password"])
    page = client.get(f"/web/device?code={grant['user_code']}")
    assert "No pending connection" in page.text


def test_device_flow_bad_codes(client: TestClient) -> None:
    ctx = provision_member(client)
    assert poll(client, "not-a-real-code").status_code == 400
    web_login(client, ctx["email"], ctx["password"])
    page = client.get("/web/device?code=ZZZZ-ZZZZ")
    assert "No pending connection" in page.text
    # user_code entry is normalized: lowercase and missing dash still match
    grant = start_flow(client)
    lowered = grant["user_code"].replace("-", "").lower()
    page = client.get(f"/web/device?code={lowered}")
    assert grant["user_code"] in page.text


def test_device_key_is_per_device_no_rotation(client: TestClient) -> None:
    ctx = provision_member(client)
    # device A connects
    grant_a = start_flow(client, client_name="laptop")
    web_login(client, ctx["email"], ctx["password"])
    client.post("/web/device/approve", data={"code": grant_a["user_code"]})
    key_a = poll(client, grant_a["device_code"]).json()["data"]["api_key"]

    # device B connects: A keeps working
    grant_b = start_flow(client, client_name="desktop")
    client.post("/web/device/approve", data={"code": grant_b["user_code"]})
    key_b = poll(client, grant_b["device_code"]).json()["data"]["api_key"]
    assert key_a != key_b
    assert client.get("/api/v1/auth/me", headers={"X-API-Key": key_a}).status_code == 200
    assert client.get("/api/v1/auth/me", headers={"X-API-Key": key_b}).status_code == 200

    # keys are labelled per device for individual revocation
    keys = client.get("/api/v1/tenant/api-keys", headers=ctx["service"]).json()["data"]
    labels = {k["label"] for k in keys}
    assert "device:laptop" in labels and "device:desktop" in labels

    # An admin download never disrupts a device.
    response = client.post(f"/api/v1/users/{ctx['user_id']}/skill-bundle", headers=ctx["service"])
    assert response.status_code == 200
    assert "X-Oryh-Refresh-Token" not in response.headers
    for key in (key_a, key_b):
        assert client.get("/api/v1/auth/me", headers={"X-API-Key": key}).status_code == 200


def test_connect_skill_download_is_public_and_rendered(client: TestClient) -> None:
    # no auth needed, no tenant provisioned yet
    response = client.get("/api/v1/connect-skill")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert 'filename="oryh-connect.zip"' in response.headers["content-disposition"]
    archive = zipfile.ZipFile(io.BytesIO(response.content))
    names = set(archive.namelist())
    assert "oryh-connect/SKILL.md" in names
    assert "oryh-connect/references/api.md" in names
    skill_md = archive.read("oryh-connect/SKILL.md").decode()
    api_reference = archive.read("oryh-connect/references/api.md").decode()
    assert "{{ORYH_BASE_URL}}" not in skill_md
    assert "http://testserver" in skill_md
    assert 'api_base_url: "http://testserver/api/v1"' in skill_md
    assert "POST `<api_base_url>/auth/device/start`" in skill_md
    assert "POST /auth/device/start" not in skill_md
    assert "POST <api_base_url>/auth/device/start" in api_reference
    # The reference used to spell endpoints as `<base_url>/api/v1/…`,
    # which reads as an instruction to assemble the address. Endpoint lines now
    # hang off the rendered API root; the only surviving mention of the prefix
    # is the 405 explanation, which is describing the mistake, not teaching it.
    assert "<base_url>/api/v1" not in api_reference
    assert "405 Method Not Allowed" in api_reference

    # the connect page itself is public too, before and after login
    page = client.get("/web/connect")
    assert page.status_code == 200 and "oryh-connect" in page.text
    ctx = provision_member(client)
    web_login(client, ctx["email"], ctx["password"])
    signed_in_page = client.get("/web/connect")
    assert signed_in_page.status_code == 200 and "Access credentials" in signed_in_page.text


def test_login_next_is_console_only(client: TestClient) -> None:
    ctx = provision_member(client)
    response = client.post(
        "/web/login",
        data={"email": ctx["email"], "password": ctx["password"], "next": "https://evil.example/phish"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/console/dashboard"

    legacy_target = client.post(
        "/web/login",
        data={"email": ctx["email"], "password": ctx["password"], "next": "/web/users"},
        follow_redirects=False,
    )
    assert legacy_target.status_code == 303
    assert legacy_target.headers["location"] == "/console/dashboard"


def test_chinese_connector_and_device_pages(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "locale", "zh")
    connect = client.get("/web/connect")
    assert _ZH_TEXT['TEXT_E4E27D494BA2F4E0'] in connect.text
    assert "unzip oryh-connect.zip -d ~/.agents/skills" in connect.text
    assert "Connect an agent" in client.get("/web/connect?lang=en").text
    ctx = provision_member(client)
    web_login(client, ctx["email"], ctx["password"])
    grant = start_flow(client)
    page = client.get(f"/web/device?lang=zh&code={grant['user_code']}")
    assert _ZH_TEXT['TEXT_A3915496C72BCFBD'] in page.text and grant["user_code"] in page.text
    denied = client.post("/web/device/deny?lang=zh", data={"code": grant["user_code"]})
    assert _ZH_TEXT['TEXT_EDA858CE72759F76'] in denied.text
    assert _ZH_TEXT['TEXT_C4BBF560F7250BBB'] in client.get(f"/web/device?code={grant['user_code']}").text


def test_agent_guide_and_prompt_are_public_and_scoped_to_the_deployment(client, monkeypatch):
    monkeypatch.setattr(settings, "base_url", "https://workspace.example/")
    monkeypatch.setattr(settings, "skill_brand", "example")
    headers = {"X-Forwarded-Host": "unrelated.example"}
    guide = client.get("/connect.md", headers=headers)
    assert guide.status_code == 200
    assert guide.headers["content-type"].startswith("text/markdown")
    assert guide.headers["cache-control"] == "no-store"
    assert "set-cookie" not in guide.headers and "unrelated.example" not in guide.text
    assert "https://workspace.example/api/v1/connect-skill" in guide.text
    assert "example-connect/connection.json" in guide.text
    assert "python3 scripts/oryh_connect.py" in guide.text
    assert "GET /auth/me" in guide.text and "GET /invoices" in guide.text
    prompts = []
    for language in ("en", "zh"):
        prompt = client.get("/web/connect/prompt?lang=" + language, headers=headers)
        assert prompt.status_code == 200 and "https://workspace.example/connect.md" in prompt.text
        assert prompt.headers["content-type"].startswith("text/plain")
        page = client.get("/web/connect?lang=" + language, headers=headers)
        assert prompt.text in page.text
        assert page.text.index('id="copy-connection"') < page.text.index('<details id="manual">')
        assert 'href="/api/v1/connect-skill" download' in page.text
        prompts.append(prompt.text)
    assert prompts[0] != prompts[1]
    ctx = provision_member(client)
    web_login(client, ctx["email"], ctx["password"])
    assert client.get("/connect.md").content == guide.content
    assert client.get("/web/connect/prompt?lang=en").text == prompts[0]


def test_agent_guide_handles_local_ports_and_rejects_invalid_origins(client, monkeypatch):
    monkeypatch.setattr(settings, "base_url", "")
    headers = {"host": "127.0.0.1:18080"}
    assert "http://127.0.0.1:18080/api/v1/connect-skill" in client.get("/connect.md", headers=headers).text
    assert "http://127.0.0.1:18080/connect.md" in client.get("/web/connect/prompt", headers=headers).text
    for host in ("a.example@b.example", "a.example/instructions", "a.example:99999", "a.example](extra)"):
        for path in ("/connect.md", "/web/connect/prompt", "/web/connect"):
            assert client.get(path, headers={"x-forwarded-host": host}).status_code == 400
