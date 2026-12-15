#!/usr/bin/env python3
"""Local sign-in, sync, and one-time migration. Never forward token responses."""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.parse
import zipfile
from pathlib import Path

from oryh_credentials import (
    Client,
    CredentialError,
    api_base,
    approved,
    exchange,
    load,
    locked,
    pair,
    private_mode,
    profile_id,
    profile_path,
    run_cli,
    save,
)


def device(base):
    label = "Local skills " + os.urandom(4).hex()
    grant = approved(exchange(base, "POST", "/auth/device/start", {"client_name": label}))
    code = grant["user_code"]
    expected = base.removesuffix("/api/v1") + "/web/device?code=" + urllib.parse.quote(code)
    if not re.fullmatch(r"[A-Z0-9]{4}-[A-Z0-9]{4}", code) or grant["verification_uri_complete"] != expected:
        raise CredentialError("Unexpected verification address. Check your deployment.")
    print("Approve in your browser:", expected, code, label, flush=True)
    deadline = time.monotonic() + grant["expires_in"]
    interval = grant["interval"]
    while time.monotonic() + interval < deadline:
        time.sleep(interval)
        data = approved(exchange(base, "POST", "/auth/device/token", {"device_code": grant["device_code"]}))
        if data["status"] == "approved":
            return pair(data)
        if data["status"] != "pending":
            break
        interval = data.get("interval", interval)
    raise CredentialError("Approval denied or expired. No installation changes.")


def manifest(directory):
    return json.loads((directory / "manifest.json").read_text(encoding="utf-8"))


def legacy_key(directory, base, reconnect):
    old = manifest(directory)
    if old.get("credential_profile") or api_base(old.get("api_base_url") or old["base_url"]) != base:
        raise CredentialError("Select a legacy installation from this deployment.")
    if reconnect:
        return device(base)
    keys = set()
    for path in directory.glob("*/SKILL.md"):
        if path.is_symlink() or path.parent.is_symlink():
            raise CredentialError("Invalid legacy installation.")
        keys.update(
            re.findall(
                r'(?m)^\s*api_key:\s*["\x27]?(calw[_][A-Za-z0-9_-]{32})(?![A-Za-z0-9_-])',
                path.read_text(encoding="utf-8"),
            )
        )
    if len(keys) != 1:
        raise CredentialError("No unique legacy key. Reconnect and retire the old key.")
    return {"api_key": keys.pop()}


def check_target(parent, meta, legacy):
    name = meta["install_dir"]
    if not re.fullmatch(r"[a-zA-Z0-9_-]+-skills-[a-zA-Z0-9_-]+", name):
        raise CredentialError("Unexpected installation directory.")
    target = parent / name
    if target.is_symlink():
        raise CredentialError("Unsafe installation directory.")
    if legacy:
        old = manifest(legacy)
        if (
            old["tenant"]["id"] != meta["tenant"]["id"]
            or legacy.parent != parent
            or old.get("environment_id") != meta.get("environment_id")
            or legacy.name not in (name, name.rsplit("-skills-", 1)[0] + "-skills")
        ):
            raise CredentialError("Legacy installation mismatch.")
    if target.exists() and target != legacy and profile_id(manifest(target)) != profile_id(meta):
        raise CredentialError("A different account is installed here. Use another skills folder.")
    if legacy and legacy != target and target.exists():
        raise CredentialError("Destination already exists.")
    return target


def stage(raw, directory, meta):
    root = meta["install_dir"]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        for entry in archive.infolist():
            parts = entry.filename.split("/")
            if parts[0] != root:
                continue  # keep the shared bootstrap independent of sync
            if any(part in ("", ".", "..") or "\\" in part or ":" in part for part in parts):
                raise CredentialError("Unsafe archive path.")
            if (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise CredentialError("Archived links are not allowed.")
            data = archive.read(entry)
            if re.search(rb"calwr?_[A-Za-z0-9_-]{24,}", data) or re.search(
                r"calwr?_[A-Za-z0-9_-]{24,}", entry.filename
            ):
                raise CredentialError("This server still embeds credentials. Upgrade it first.")
            file = directory.joinpath(*parts)
            file.parent.mkdir(parents=True, exist_ok=True)
            with file.open("xb") as stream:
                stream.write(data)
    installed = manifest(directory / root)
    if (
        profile_id(installed) != profile_id(meta)
        or installed["install_dir"] != root
        or installed["tenant"]["slug"] != meta["tenant"]["slug"]
    ):
        raise CredentialError("Downloaded bundle belongs to another account.")
    for item in installed["skills"]:
        name = item["installed_as"]
        files = directory / root / name
        expected = ("SKILL.md", "scripts/oryh_request.py", "scripts/oryh_credentials.py")
        if (
            not re.fullmatch(r"[a-zA-Z0-9_.-]+", name)
            or name in (".", "..")
            or not all((files / file).is_file() for file in expected)
        ):
            raise CredentialError("Incomplete skill download.")


def install(client, meta, parent, legacy, sync):
    profile = profile_id(meta)
    path = profile_path(profile)
    if path.resolve().is_relative_to(parent):
        raise CredentialError("Credentials must remain outside the skills folder.")
    target = check_target(parent, meta, legacy)
    status, raw = client.call("GET", "/my/skill-bundle", binary=True)
    if status != 200:
        raise CredentialError("Could not download skills.")
    parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage(raw, Path(tmp), meta)
        with locked(path):
            check_target(parent, meta, legacy)
            previous = load(path, meta) if path.exists() else None
            if (
                legacy
                and previous
                and "refresh_token" not in client.record
                and previous["api_key"] != client.record["api_key"]
            ):
                raise CredentialError("A different device profile already exists. Reconnect it instead.")
            old = legacy or target
            # Keep rollback material outside TemporaryDirectory. If even a
            # restore fails, automatic staging cleanup must not erase the old tree.
            recovery = Path(tempfile.mkdtemp(prefix=".skill-backup-", dir=parent))
            backup = recovery / "previous"
            saved = False
            try:
                if not sync:
                    save(path, client.record)
                    saved = True
                    if load(path, meta) != client.record:
                        raise CredentialError("Credential verification failed.")
                elif previous is None:
                    raise CredentialError("Missing private profile. Reconnect this device.")
                if old.exists():
                    old.rename(backup)
                (Path(tmp) / target.name).rename(target)
            except BaseException:
                if backup.exists():
                    backup.rename(old)
                recovery.rmdir()
                if saved:
                    if previous is None:
                        path.unlink(missing_ok=True)
                    else:
                        save(path, previous)
                raise
            shutil.rmtree(recovery)
    print("Installed", target.name, flush=True)
    return path


def verify_refresh(record, token_file):
    private_mode(token_file)
    token = token_file.read_text(encoding="utf-8").strip()
    result = exchange(
        record["api_base_url"],
        "POST",
        "/auth/token/refresh",
        {"refresh_token": token},
        key=record["api_key"],
        headers={"X-Oryh-Migrate": "verify"},
    )
    if approved(result).get("matched") is not True:
        raise CredentialError("Incorrect legacy refresh file.")
    return token


def migrate_refresh(path, meta, token_file, token):
    # A legacy slug alone cannot prove provenance. Only use an explicitly selected
    # file and ask the issuer to match both halves before rotating either one.
    with locked(path):
        current = load(path, meta)
        result = exchange(
            current["api_base_url"],
            "POST",
            "/auth/token/refresh",
            {"refresh_token": token},
            key=current["api_key"],
            headers={"X-Oryh-Migrate": "1"},
        )
        current.update(pair(approved(result)))
        save(path, current)
        if load(path, meta) == current and token_file.read_text(encoding="utf-8").strip() == token:
            token_file.unlink()
    print("Legacy device key rotated. Remove any old bundle backups.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sync", action="store_true")
    mode.add_argument("--migrate", type=Path)
    migrate = parser.add_mutually_exclusive_group()
    migrate.add_argument("--legacy-refresh-file", type=Path)
    migrate.add_argument("--reconnect", action="store_true", help="Replace a legacy device via browser approval")
    parser.add_argument("--install-dir", type=Path)
    args = parser.parse_args()
    if (args.reconnect or args.legacy_refresh_file) and not args.migrate:
        parser.error("Legacy options require --migrate")
    skill = Path(__file__).resolve().parents[1]
    if args.sync:
        if args.install_dir:
            parser.error("Sync uses the current installation directory")
        parent = skill.parent.parent
        meta = manifest(skill.parent)
        if not meta.get("credential_profile"):
            raise CredentialError("Legacy installation. Run the latest bootstrap with --migrate first.")
        path = profile_path(profile_id(meta))
        client = Client(load(path, meta), path, meta)
        remote = approved(client.call("GET", "/auth/me"))
        if profile_id(remote) != profile_id(meta) or remote["install_dir"] != skill.parent.name:
            raise CredentialError("Wrong account for this installation.")
        install(client, remote, parent, None, True)
        return 0

    config = json.loads((skill / "connection.json").read_text(encoding="utf-8"))
    base = api_base(config["api_base_url"])
    legacy = args.migrate.absolute() if args.migrate else None
    if legacy and legacy.is_symlink():
        raise CredentialError("Use the actual legacy installation directory.")
    if legacy:
        legacy = legacy.resolve()
    parent = (args.install_dir or (legacy.parent if legacy else skill.parent)).resolve()
    record = legacy_key(legacy, base, args.reconnect) if legacy else device(base)
    meta = approved(exchange(base, "GET", "/auth/me", key=record["api_key"]))
    if api_base(meta["api_base_url"]) != base or meta["principal_id"] != "user:" + meta["id"]:
        raise CredentialError("Unexpected sign-in identity.")
    record.update(
        api_base_url=base,
        credential_profile=profile_id(meta),
        environment_id=meta.get("environment_id"),
        tenant_id=meta["tenant"]["id"],
        tenant_slug=meta["tenant"]["slug"],
        principal_id=meta["principal_id"],
    )
    if args.legacy_refresh_file:
        if args.legacy_refresh_file.resolve().is_relative_to(parent):
            raise CredentialError("Keep the legacy refresh file outside all skills directories.")
        token = verify_refresh(record, args.legacy_refresh_file)
    path = install(Client(record), meta, parent, legacy, False)
    if legacy:
        print("Old skills contained a key. Retire this device key in the console or rotate it now.")
        if args.legacy_refresh_file:
            try:
                migrate_refresh(path, meta, args.legacy_refresh_file, token)
            except Exception:
                raise CredentialError(
                    "Installed, but rotation could not be confirmed. Reconnect and revoke the old device."
                ) from None
    return 0


if __name__ == "__main__":
    sys.exit(run_cli(main))
