"""Run downloaded scripts in a clean home, using local HTTP and the real API."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import runpy
import subprocess
import sys
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.core.config import settings
from app.models import generate_api_key, generate_refresh_token
from conftest import make_stack, provision_tenant


@pytest.fixture
def client(tmp_path):
    # The HTTP bridge forwards simultaneous /auth/me calls after rotation.
    # StaticPool would let both sessions read from the same SQLite connection.
    with make_stack(sqlite_path=tmp_path / "site.db") as (client, _):
        yield client


def test_overlapping_http_sessions_have_independent_connections(client):
    # Catch a regression to StaticPool even if the two CLI processes happen
    # to run their SELECTs one after the other on this machine.
    with client.session_factory() as first, client.session_factory() as second:
        connection = first.connection().connection.driver_connection
        assert connection is not second.connection().connection.driver_connection


@pytest.fixture
def site(client, tmp_path, monkeypatch):
    tenant = provision_tenant(client, email="person@device.example")
    client.cookies.clear()
    state = {"mode": "", "calls": [], "secrets": [], "tenant": tenant}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, status, payload):
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "/api/v1/unexpected")
            self.end_headers()
            self.wfile.write(payload if isinstance(payload, bytes) else json.dumps(payload).encode())

        def handle_api(self):
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))) or b"{}")
            key = self.headers.get("X-API-Key")
            path = self.path.removeprefix("/api/v1")
            state["calls"].append(path)
            if path == "/redirect":
                return self.reply(302, {})
            if path == "/echo" or state["mode"] == "unauthorized":
                return self.reply(401, {"detail": f"invalid API key {key}", "refresh_token": "private"})
            if state["mode"] == "bad-zip" and path == "/my/skill-bundle":
                return self.reply(200, b"invalid zip")
            if path == "/auth/device/token" and state["mode"] == "denied":
                return self.reply(200, {"data": {"status": "denied"}})
            if key and path in ("/attachments", "/products/bulk", "/payments/bulk"):
                if key != state["key"]:
                    return self.reply(403, {"detail": "wrong key"})
                if path == "/attachments":
                    raw = base64.b64decode(data["content_base64"])
                    return self.reply(
                        201,
                        {
                            "data": {
                                "id": "ok",
                                "size_bytes": len(raw),
                                "created_at": "today",
                                "sha256": hashlib.sha256(raw).hexdigest(),
                            }
                        },
                    )
                return self.reply(
                    200, {"data": {"summary": {"new": len(data["rows"])}, "results": [], "applied": False}}
                )
            if path == "/tenant" and state["mode"] == "expired" and key != state["key"]:
                return self.reply(401, {"detail": "API key expired"})
            headers = {"X-API-Key": key} if key else {}
            if self.headers.get("X-Oryh-Migrate"):
                headers["X-Oryh-Migrate"] = self.headers["X-Oryh-Migrate"]
            response = client.request(self.command, self.path, headers=headers, json=data, follow_redirects=False)
            if path == "/auth/device/start":
                grant = response.json()["data"]
                state["secrets"].append(grant["device_code"])
                client.post("/web/login", data={"email": "person@device.example", "password": "admin-pass1"})
                client.post("/web/device/approve", data={"code": grant["user_code"]})
                client.cookies.clear()
                grant["interval"] = 0
                return self.reply(201, {"data": grant})
            if path in ("/auth/device/token", "/auth/token/refresh") and response.status_code == 200:
                pair = response.json()["data"]
                if pair.get("matched"):
                    return self.reply(200, response.content)
                state["key"] = pair["api_key"]
                state["secrets"].extend([pair["api_key"], pair["refresh_token"]])
            return self.reply(response.status_code, response.content)

        do_POST = do_GET = handle_api

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        monkeypatch.setattr(settings, "base_url", f"http://127.0.0.1:{server.server_port}")
        root = tmp_path / "skills"
        with zipfile.ZipFile(io.BytesIO(client.get("/api/v1/connect-skill").content)) as archive:
            archive.extractall(root)
        state.update(root=root, home=tmp_path, bootstrap=root / "oryh-connect/scripts/oryh_connect.py")
        yield state
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def run(site, script, *args, code=0, **env):
    result = subprocess.run(
        [sys.executable, "-B", str(script), *args],
        capture_output=True,
        text=True,
        env={"HOME": str(site["home"]), "PATH": os.environ["PATH"], "NO_PROXY": "*", **env},
        cwd=site["home"],
        timeout=20,
    )
    assert not any(secret in result.stdout + result.stderr for secret in site["secrets"])
    assert result.returncode == code, (result.stdout, result.stderr)
    return result.stdout


def installed(site):
    root = next(site["root"].glob("*-skills-*"))
    manifest = json.loads((root / "manifest.json").read_text())
    path = site["home"] / ".oryh/credentials" / (manifest["credential_profile"] + ".json")
    return root, path


def test_device_install_request_import_upload_sync_and_failures(site):
    site["mode"] = "denied"
    run(site, site["bootstrap"], code=1)
    assert not (site["home"] / ".oryh").exists()
    site["mode"] = ""
    assert "/web/device?code=" in run(site, site["bootstrap"])
    root, path = installed(site)
    profile = json.loads(path.read_text())["credential_profile"]
    assert json.loads((root / "manifest.json").read_text())["credential_file"] == path.name
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    assert json.loads(path.read_text())["api_key"] == site["key"]
    assert not any(
        secret.encode() in p.read_bytes()
        for p in site["root"].rglob("*")
        if p.is_file()
        for secret in site["secrets"]
    )
    request = next(root.glob("*-my-work/scripts/oryh_request.py"))
    assert (
        json.loads(run(site, request, "GET", "/auth/me", "--credentials", path))["data"]["id"]
        == site["tenant"]["user"]["id"]
    )
    run(site, request, "GET", "/tenant", "--profile", profile)
    rows = site["home"] / "input.json"
    rows.write_text('[{"id":"one"}]')
    calls = [
        (next(root.glob("*-master-data/scripts/bulk_import.py")), "--kind", "products", rows),
        (next(root.glob("*-data-migration/scripts/import_documents.py")), "--kind", "payments", rows),
        (next(root.glob("*-expense-submit/scripts/upload_attachment.py")), rows),
    ]
    for call in calls:
        run(site, *call)
    assert set(site["calls"]) >= {"/attachments", "/products/bulk", "/payments/bulk"}
    assert "private" not in run(site, request, "GET", "/echo", code=4)
    run(site, request, "GET", "/redirect", code=4)
    assert "/unexpected" not in site["calls"]
    before = len(site["calls"])
    run(site, request, "GET", "/tenant", "--base-url", "https://other.invalid", code=1)
    run(site, request, "GET", "/tenant", "--profile", "0" * 64, code=1)
    run(site, request, "GET", "/tenant", code=1, ORYH_API_KEY=site["key"])
    linked = path.with_name("link.json")
    linked.symlink_to(path)
    run(site, request, "GET", "/tenant", "--credentials", linked, code=1)
    linked.unlink()
    path.chmod(0o644)
    run(site, request, "GET", "/tenant", code=1)
    path.chmod(0o600)
    assert len(site["calls"]) == before
    site["mode"] = "unauthorized"
    for call in calls:
        run(site, *call, code=2)
    site["mode"] = ""
    marker = root / "obsolete"
    marker.touch()
    before = path.read_bytes()
    run(site, next(root.glob("*-skill-sync/scripts/oryh_connect.py")), "--sync")
    assert not marker.exists() and path.read_bytes() == before


def test_concurrent_refresh_rotates_once_and_retries_only_expiry(site):
    run(site, site["bootstrap"])
    root, path = installed(site)
    request = next(root.glob("*-my-work/scripts/oryh_request.py"))
    record = json.loads(path.read_text())
    record["expires_at"] = "2001-01-01T00:00:00Z"
    path.write_text(json.dumps(record))
    site["calls"].clear()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: run(site, request, "GET", "/auth/me"), range(2)))
    assert site["calls"] == ["/auth/token/refresh", "/auth/me", "/auth/me"]
    updated = json.loads(path.read_text())
    assert all(record[k] != updated[k] for k in ("api_key", "refresh_token", "expires_at"))
    assert path.stat().st_mode & 0o777 == 0o600
    site["mode"] = "expired"
    site["key"] = None
    run(site, request, "GET", "/tenant")
    assert site["calls"][-3:] == ["/tenant", "/auth/token/refresh", "/tenant"]
    run(site, request, "GET", "/echo", code=4)
    assert site["calls"].count("/auth/token/refresh") == 2


def test_migration_retains_legacy_on_failure_and_retires_key_after_install(site, client):
    run(site, site["bootstrap"])
    root, path = installed(site)
    record = json.loads(path.read_text())
    path.unlink()
    refresh = site["home"] / ".oryh/device.refresh-token"
    refresh.write_text(record["refresh_token"])
    refresh.chmod(0o600)
    old = root / "manifest.json"
    info = json.loads(old.read_text())
    for field in ("credential_profile", "principal_id", "bundle_format"):
        del info[field]
    old.write_text(json.dumps(info))
    legacy = next(root.glob("*-my-work/SKILL.md"))
    legacy.write_text(f'  api_key: "{record["api_key"]}"  # old device\n')
    args = [site["bootstrap"], "--migrate", root, "--legacy-refresh-file", refresh]
    site["mode"] = "bad-zip"
    run(site, *args, code=1)
    assert legacy.exists() and refresh.exists() and not path.exists()
    site["mode"] = ""
    refresh.write_text(generate_refresh_token())
    run(site, *args, code=1)
    assert legacy.read_text().startswith("  api_key:") and not path.exists()
    refresh.write_text(record["refresh_token"])
    assert "rotated" in run(site, *args)
    assert not refresh.exists()
    assert not any(record["api_key"].encode() in p.read_bytes() for p in site["root"].rglob("*") if p.is_file())
    assert client.get("/api/v1/auth/me", headers={"X-API-Key": record["api_key"]}).status_code == 401
    run(site, next(root.glob("*-my-work/scripts/oryh_request.py")), "GET", "/auth/me")


def test_service_automation_uses_only_the_selected_private_profile(site, client):
    key = site["tenant"]["plain_text_api_key"]
    site["secrets"].append(key)
    raw = client.get("/api/v1/my/skill-bundle", headers={"X-API-Key": key})
    with zipfile.ZipFile(io.BytesIO(raw.content)) as bundle:
        bundle.extractall(site["root"])
    root, path = installed(site)
    meta = json.loads((root / "manifest.json").read_text())
    record = {k: meta[k] for k in ("api_base_url", "environment_id", "credential_profile", "principal_id")}
    record.update(tenant_id=meta["tenant"]["id"], api_key=key)
    path.parent.mkdir(mode=0o700, parents=True)
    path.write_text(json.dumps(record))
    path.chmod(0o600)
    request = next(root.glob("*-my-work/scripts/oryh_request.py"))
    run(site, request, "GET", "/tenant", ORYH_CREDENTIALS=str(path))
    record["principal_id"] = "service:someone-else"
    path.write_text(json.dumps(record))
    run(site, request, "GET", "/tenant", code=1)
    assert site["calls"] == ["/tenant"]


def test_profile_scope_and_legacy_custom_skill_warning(client, monkeypatch, caplog):
    tenant = provision_tenant(client)
    headers = {"X-API-Key": tenant["plain_text_api_key"]}
    secret = generate_api_key()
    token = generate_refresh_token()
    content = "---\nname: custom\ndescription: Test\n---\n" + "{{ORYH_API_KEY}} " + secret
    response = client.post(
        "/api/v1/skills",
        headers=headers,
        json={
            "name": "custom",
            "title": "Custom",
            "files": {"SKILL.md": content, "references/file.md": token},
        },
    )
    assert response.status_code == 201
    response = client.patch(
        "/api/v1/skills/oryh-my-work", headers=headers, json={"calibration": "Legacy " + secret + " " + token}
    )
    assert response.status_code == 200
    profiles = set()
    for environment, host in (("qa", "one.example"), ("prod", "one.example"), ("prod", "two.example")):
        monkeypatch.setattr(settings, "environment_id", environment)
        monkeypatch.setattr(settings, "base_url", "https://" + host)
        for result in (
            client.get("/api/v1/my/skill-bundle", headers=headers),
            client.post(f"/api/v1/users/{tenant['user']['id']}/skill-bundle", headers=headers),
        ):
            with zipfile.ZipFile(io.BytesIO(result.content)) as bundle:
                profiles.add(
                    json.loads(bundle.read(next(p for p in bundle.namelist() if p.endswith("/manifest.json"))))[
                        "credential_profile"
                    ]
                )
                custom = bundle.read(next(p for p in bundle.namelist() if p.endswith("-custom/SKILL.md")))
                assert b"Legacy credential placeholder removed" in custom
                for name in bundle.namelist():
                    data = bundle.read(name)
                    assert all(value.encode() not in data for value in (secret, token, "{{ORYH_API_KEY}}"))
    assert len(profiles) == 6
    assert "Deprecated credential placeholder" in caplog.text
    assert secret not in caplog.text and token not in caplog.text


def test_revoked_legacy_installation_reconnects_without_reading_an_old_key(site):
    run(site, site["bootstrap"])
    root, path = installed(site)
    old = json.loads((root / "manifest.json").read_text())
    del old["credential_profile"]
    (root / "manifest.json").write_text(json.dumps(old))
    legacy = root.rename(root.parent / "oryh-skills")
    previous = path.read_bytes()
    run(site, site["bootstrap"], "--migrate", legacy, "--reconnect")
    assert path.read_bytes() != previous
    assert not legacy.exists() and root.is_dir()
    run(site, next(root.glob("*-my-work/scripts/oryh_request.py")), "GET", "/auth/me")


def test_standalone_helper_prefers_explicit_credentials_and_never_echoes_keys(site):
    script = Path(__file__).resolve().parents[1] / "skills/_common/scripts/oryh_request.py"
    key = site["tenant"]["plain_text_api_key"]
    other = generate_api_key()
    site["secrets"].extend((key, other))
    url = settings.base_url
    run(site, script, "GET", "/tenant", "--api-key", key, "--base-url", url, ORYH_API_KEY=other)
    run(site, script, "GET", "/tenant", ORYH_BASE_URL=url, ORYH_API_KEY=key)
    run(site, script, "GET", "/echo", "--api-key", key, "--base-url", url, code=4)
    run(site, script, "GET", "/tenant", "--api-key", key, code=1)
    run(site, script, "GET", "/tenant", code=1)
    assert site["calls"] == ["/tenant", "/tenant", "/echo"]


def test_migration_without_a_refresh_file_supports_a_key_ending_in_a_dash(site, client):
    from sqlalchemy import select
    from app.models import ApiKey, hash_api_key

    run(site, site["bootstrap"])
    root, path = installed(site)
    key = json.loads(path.read_text())["api_key"]
    legacy_key = key[:-1] + "-"
    with client.session_factory() as db:
        row = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_api_key(key)))
        row.key_hash = hash_api_key(legacy_key)
        db.commit()
    site["secrets"].append(legacy_key)
    path.unlink()
    old = json.loads((root / "manifest.json").read_text())
    del old["credential_profile"]
    (root / "manifest.json").write_text(json.dumps(old))
    legacy = next(root.glob("*-my-work/SKILL.md"))
    legacy.write_text(f'  api_key: "{legacy_key}"\n')
    site["calls"].clear()
    assert "Retire" in run(site, site["bootstrap"], "--migrate", root)
    assert site["calls"] == ["/auth/me", "/my/skill-bundle"]
    assert not any(legacy_key.encode() in p.read_bytes() for p in root.rglob("*") if p.is_file())
    run(site, next(root.glob("*-my-work/scripts/oryh_request.py")), "GET", "/auth/me")


def test_failed_directory_switch_restores_the_prior_install_and_profile(site, monkeypatch):
    run(site, site["bootstrap"])
    root, path = installed(site)
    previous = path.read_bytes()
    marker = root / "untouched"
    marker.touch()
    monkeypatch.setenv("HOME", str(site["home"]))
    monkeypatch.setenv("NO_PROXY", "*")
    monkeypatch.syspath_prepend(str(site["bootstrap"].parent))
    monkeypatch.setattr(sys, "argv", [str(site["bootstrap"])])
    monkeypatch.delitem(sys.modules, "oryh_credentials", raising=False)
    module = runpy.run_path(str(site["bootstrap"]))
    rename = Path.rename

    def fail_switch(self, dest):
        if self.name == root.name and dest == root:
            raise OSError("simulated switch failure")
        return rename(self, dest)

    monkeypatch.setattr(Path, "rename", fail_switch)
    with pytest.raises(OSError, match="simulated switch failure"):
        module["main"]()
    assert marker.exists()
    assert path.read_bytes() == previous
    assert not list(site["root"].glob(".skill-backup-*"))
    run(site, next(root.glob("*-my-work/scripts/oryh_request.py")), "GET", "/auth/me")
