"""The tenant's own skill bundle, on disk, where the agent can load it.

The hosted runner installs exactly what the customer's own agent would install:
`GET /my/skill-bundle` with the hosted key, rendered for that principal. Nobody
maintains a second copy of the flow skills for hosted tenants — if they could
drift, the promise that hosted and self-hosted are the same agent would be a
claim rather than a fact.

Bundles land in a per-tenant directory. The namespacing that lets one laptop
hold two employers' bundles (`oryh-skills-<slug>/`, public profile references)
does the same job here, and the directory split is a second fence behind it.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import shutil
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from flow_runner.client import OryhClient, Transport, UrllibTransport

log = logging.getLogger("flow_runner.bundles")


class BundleError(RuntimeError):
    pass


@dataclass
class InstalledBundle:
    root: Path
    install_dir: str
    # registry name -> directory name on disk. The subscription names the
    # canonical skill (`oryh-timesheet-approval-flow`); on disk it is the
    # tenant-scoped `oryh-<slug>-timesheet-approval-flow`.
    installed_as: dict[str, str]
    fetched_at: datetime
    source_fingerprint: bytes

    def skill_path(self, skill_name: str) -> Path:
        directory = self.installed_as.get(skill_name)
        if directory is None:
            raise BundleError(
                f"skill {skill_name!r} is not in this tenant's bundle "
                f"(have: {sorted(self.installed_as)})"
            )
        path = self.root / self.install_dir / directory
        if not (path / "SKILL.md").is_file():
            raise BundleError(f"{path}/SKILL.md missing from the downloaded bundle")
        return path


@dataclass
class BundleStore:
    """Downloads and caches bundles, one directory per tenant.

    Re-downloads on a TTL rather than comparing hashes because
    `/my/skills/manifest` only serves user-bound keys — a service principal
    cannot do the cheap comparison. Wasteful at scale and worth fixing there;
    at one download per tenant per hour it is not worth working around here.
    """

    workspace: Path
    ttl: timedelta = timedelta(hours=1)
    transport: Transport = field(default_factory=UrllibTransport)
    installed: dict[str, InstalledBundle] = field(default_factory=dict)

    def ensure(
        self, base_url: str, api_key: str, tenant_id: str, *, refresh: bool = False
    ) -> InstalledBundle:
        cached = self.installed.get(tenant_id)
        if cached is not None:
            if (not refresh and _utc_now() - cached.fetched_at < self.ttl
                    and cached.source_fingerprint == _source_fingerprint(base_url, api_key)):
                try:
                    _service_manifest((cached.root / cached.install_dir / "manifest.json").read_bytes(), tenant_id)
                except (OSError, BundleError):
                    log.warning("Discarding invalid cached service bundle")
                else:
                    return cached
            self.installed.pop(tenant_id)
        bundle = self.download(base_url, api_key, tenant_id)
        self.installed[tenant_id] = bundle
        return bundle

    def download(self, base_url: str, api_key: str, tenant_id: str) -> InstalledBundle:
        client = OryhClient(base_url=base_url, api_key=api_key, transport=self.transport)
        raw = client.call_raw("GET", "/my/skill-bundle")
        root = self.workspace / tenant_id
        # Replace rather than merge: a skill the tenant's role no longer covers
        # must disappear from disk too, or the agent keeps a capability the
        # record layer has already taken away.
        if root.exists():
            shutil.rmtree(root)
        root.mkdir(parents=True, exist_ok=True)
        # Keep private tenant content out of other users’ workspaces.
        root.chmod(0o700)
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            # A previous API can still answer during a rollout. Its skills may
            # contain plaintext keys: never unpack them, even for one run.
            manifests = [p for p in archive.namelist() if p.count("/") == 1 and p.endswith("/manifest.json")]
            if len(manifests) != 1:
                raise BundleError("expected exactly one service manifest.json")
            install_dir = manifests[0].split("/")[0]
            manifest = _service_manifest(archive.read(manifests[0]), tenant_id)
            if not install_dir or install_dir != manifest.get("install_dir"):
                raise BundleError("incorrect service bundle directory")
            _extract_safely(archive, root)
        installed_as = {
            entry["name"]: entry["installed_as"] for entry in manifest.get("skills", [])
        }
        log.info(
            "tenant %s: installed %d skill(s) under %s", tenant_id, len(installed_as), install_dir
        )
        return InstalledBundle(
            root=root,
            install_dir=install_dir,
            installed_as=installed_as,
            fetched_at=_utc_now(),
            source_fingerprint=_source_fingerprint(base_url, api_key),
        )


def _service_manifest(raw: bytes, tenant_id: str) -> dict:
    try:
        meta = json.loads(raw)
        principal = meta["principal_id"]
        tenant = meta["tenant"]
        binding = [meta["api_base_url"].rstrip("/"), meta["environment_id"], tenant_id, principal]
        profile = hashlib.sha256(json.dumps(binding).encode()).hexdigest()
        if (meta["bundle_format"] == 2 and tenant["id"] == tenant_id and tenant["slug"]
                and principal.startswith("service:") and principal != "service:"
                and binding[0] and profile == meta["credential_profile"]):
            return meta
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    raise BundleError("incompatible service bundle; expected format 2 and a matching credential profile")


def _source_fingerprint(base_url: str, api_key: str) -> bytes:
    """Invalidate tenant cache entries on service key or deployment changes."""
    return hashlib.sha256(f"{base_url}\0{api_key}".encode()).digest()


def _extract_safely(archive: zipfile.ZipFile, destination: Path) -> None:
    """Refuse entries that escape the destination.

    The archive comes from our own API, so this is not the defence that matters
    — but an unpacker that trusts its input is the wrong thing to have in a
    process that runs an agent, and the check costs nothing.
    """
    destination = destination.resolve()
    for member in archive.infolist():
        target = (destination / member.filename).resolve()
        if not target.is_relative_to(destination):
            raise BundleError(f"refusing archive entry outside the bundle root: {member.filename!r}")
    archive.extractall(destination)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)
