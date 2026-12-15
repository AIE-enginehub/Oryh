"""Local credential storage and HTTP transport shared by the installed CLI tools."""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


class CredentialError(Exception):
    """Only display-safe messages belong here."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def api_base(value, *, internal=False):
    url = urllib.parse.urlsplit(value)
    if (
        not url.hostname
        or url.username is not None
        or url.query
        or url.fragment
        or url.scheme not in ("https", "http")
        or "\\" in value
    ):
        raise CredentialError("Invalid API address.")
    if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1", "::1") and not internal:
        raise CredentialError("Use HTTPS for remote credentials.")
    base = value.rstrip("/")
    return base if base.endswith("/api/v1") else base + "/api/v1"


def profile_id(meta):
    service = meta["principal_id"].startswith("service:")
    binding = [
        api_base(meta["api_base_url"], internal=service),
        meta.get("environment_id"),
        meta["tenant"]["id"],
        meta["principal_id"],
    ]
    result = hashlib.sha256(json.dumps(binding).encode()).hexdigest()
    if result != meta["credential_profile"] or meta.get("bundle_format") != 2:
        raise CredentialError("Invalid installation identity. Reconnect with the current bootstrap.")
    return result


def private_mode(path, directory=False):
    info = path.lstat()
    if not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode):
        raise CredentialError("Credential storage must not be a link or special file.")
    if os.name != "nt" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise CredentialError("Use owner-only credential storage (directory 700, file 600).")


def protect(path, directory=False):
    if os.name == "nt":
        # Invoked only for newly created paths. Remove inherited grants before use.
        who = subprocess.check_output(["whoami"], text=True, stderr=subprocess.DEVNULL).strip()
        grant = "(OI)(CI)F" if directory else "F"
        subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", f"{who}:{grant}"], check=True, capture_output=True
        )
    else:
        path.chmod(0o700 if directory else 0o600)


def profile_path(profile):
    if not re.fullmatch(r"[a-f0-9]{64}", profile or ""):
        raise CredentialError("Select an installed profile or use --credentials.")
    root = Path.home() / ".oryh"
    for folder in (root, root / "credentials"):
        try:
            folder.mkdir(mode=0o700)
        except FileExistsError:
            if folder.is_symlink():
                raise CredentialError("Invalid credential directory.")
        else:
            protect(folder, True)
    private_mode(root / "credentials", True)
    return root / "credentials" / (profile + ".json")


@contextmanager
def locked(path):
    private_mode(path.parent, True)
    lock = path.with_suffix(path.suffix + ".lock")
    if lock.is_symlink():
        raise CredentialError("Invalid credential lock.")
    with os.fdopen(os.open(lock, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600), "r+b") as stream:
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(stream, fcntl.LOCK_EX)
        yield  # closing the descriptor releases the lock, including on error


def save(path, record):
    private_mode(path.parent, True)
    if path.exists() or path.is_symlink():
        private_mode(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            protect(Path(tmp))
            json.dump(record, stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def load(path, meta=None, profile=None):
    private_mode(path.parent, True)
    private_mode(path)
    record = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(record.get("api_key"), str) or not record["api_key"]:
        raise CredentialError("Missing credentials. Reconnect this device.")
    service = record.get("principal_id", "").startswith("service:")
    if (record.get("transport_url") and not service) or (service and record.get("refresh_token")):
        raise CredentialError("Invalid private transport override.")
    if meta:
        profile = profile_id(meta)
        if (
            record["tenant_id"] != meta["tenant"]["id"]
            or record["principal_id"] != meta["principal_id"]
            or record.get("environment_id") != meta.get("environment_id")
            or api_base(record["api_base_url"], internal=service)
            != api_base(meta["api_base_url"], internal=service)
        ):
            raise CredentialError("Credentials do not match the installed skill.")
    if profile and not meta:
        profile_id({**record, "bundle_format": 2, "tenant": {"id": record["tenant_id"]}})
    if profile and profile != record["credential_profile"]:
        raise CredentialError("Credential profile mismatch.")
    return record


def exchange(base, method, path, body=None, key=None, headers=None, timeout=60, binary=False, internal=False):
    if not path.startswith("/") or path.startswith("//") or "\\" in path or "#" in path:
        raise CredentialError("Use an API-relative path.")
    request = urllib.request.Request(
        api_base(base, internal=internal) + path, method=method, headers=headers or {}
    )
    if key:
        request.add_unredirected_header("X-API-Key", key)
    if body is not None:
        request.data = json.dumps(body).encode()
        request.add_header("Content-Type", "application/json")
    try:
        response = urllib.request.build_opener(NoRedirect).open(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        raw = response.read()
        if binary and response.status == 200:
            return response.status, raw
        try:
            return response.status, json.loads(raw) if raw else {}
        except (ValueError, UnicodeError):
            raise CredentialError("Invalid API response. Check the deployment address.") from None


def approved(result):
    status, payload = result
    if not 200 <= status < 300 or "data" not in payload:
        raise CredentialError("Authorization failed. Reconnect this device.")
    return payload["data"]


def pair(data):
    values = {k: data[k] for k in ("api_key", "refresh_token", "expires_at")}
    if not all(values.values()):
        raise CredentialError("Incomplete credential response.")
    return values


def sanitized(value, record):
    if isinstance(value, dict):
        return {
            sanitized(k, record): (
                "[redacted]"
                if k.lower().replace("-", "_")
                in {
                    "api_key",
                    "plain_text_api_key",
                    "refresh_token",
                    "access_token",
                    "device_code",
                    "x_api_key",
                    "session_token",
                    "authorization",
                    "token",
                }
                else sanitized(v, record)
            )
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [sanitized(v, record) for v in value]
    if isinstance(value, str):
        for field in ("api_key", "refresh_token"):
            if record.get(field):
                value = value.replace(record[field], "[redacted]")
        return re.sub(r"calwr?_[A-Za-z0-9_-]{24,}", "[redacted]", value)
    return value


class Client:
    def __init__(self, record, path=None, meta=None):
        self.record = record
        self.path = path
        self.meta = meta
        self.internal = bool(record.get("transport_url"))
        self.base = api_base(record.get("transport_url") or record["api_base_url"], internal=self.internal)

    def renew(self, expired):
        if not self.path or not self.record.get("refresh_token"):
            return False
        with locked(self.path):
            current = load(self.path, self.meta, self.record.get("credential_profile"))
            if api_base(current["api_base_url"]) != self.base:
                raise CredentialError("Changed deployment. Reconnect this device.")
            if current["api_key"] == self.record["api_key"]:
                if not expired:
                    return False
                data = approved(
                    exchange(self.base, "POST", "/auth/token/refresh", {"refresh_token": current["refresh_token"]})
                )
                current.update(pair(data))
                save(self.path, current)
            self.record = current
            return True

    def call(self, method, path, body=None, **kwargs):
        expiry = self.record.get("expires_at")
        if expiry:
            deadline = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
            if deadline.tzinfo is None:
                deadline = deadline.replace(tzinfo=timezone.utc)
            if deadline.timestamp() <= datetime.now(timezone.utc).timestamp() + 30:
                self.renew(True)
        for attempt in range(2):
            status, data = exchange(
                self.base, method, path, body, self.record["api_key"], internal=self.internal, **kwargs
            )
            if status == 401 and attempt == 0:
                detail = str(data.get("detail", ""))
                if self.renew(detail.startswith("API key expired")):
                    continue
            return status, sanitized(data, self.record)

    def post(self, path, body, timeout):
        status, result = self.call("POST", path, body, timeout=timeout)
        if not 200 <= status < 300:
            raise CredentialError(f"HTTP {status}: {result.get('detail', 'request failed')}")
        return status, result["data"]


def arguments(parser):
    parser.add_argument("--profile", help="Public profile ID from the installed manifest")
    parser.add_argument("--credentials", type=Path)
    parser.add_argument("--base-url")
    parser.add_argument("--api-key", help="Compatibility only for standalone automation")


def from_args(args):
    manifest = Path(__file__).resolve().parents[2] / "manifest.json"
    meta = json.loads(manifest.read_text(encoding="utf-8")) if manifest.exists() else None
    profile = profile_id(meta) if meta else args.profile
    if args.profile and args.profile != profile:
        raise CredentialError("Wrong profile for this installation.")
    override = args.base_url or os.getenv("ORYH_BASE_URL")
    key = args.api_key or os.getenv("ORYH_API_KEY")
    if key:
        if not override or meta or profile:
            raise CredentialError(
                "Use a private credential file for installed skills. Standalone keys require an explicit URL."
            )
        return Client({"api_base_url": override, "api_key": key})
    path = args.credentials
    if not path and os.getenv("ORYH_CREDENTIALS"):
        path = Path(os.environ["ORYH_CREDENTIALS"])
    if not path:
        path = profile_path(profile)
    if meta and path.resolve().is_relative_to(manifest.parent.parent):
        raise CredentialError("Credentials must remain outside the skills folder.")
    try:
        record = load(path, meta, profile)
    except FileNotFoundError:
        raise CredentialError(
            "Missing private profile. Connect this device or configure service credentials."
        ) from None
    if override and api_base(override) != api_base(record["api_base_url"]):
        raise CredentialError("Refusing to send stored credentials to a different server.")
    return Client(record, path, meta)


def run_cli(main):
    try:
        return main()
    except CredentialError as error:
        print(json.dumps({"detail": str(error)}))
    except Exception:
        # No raw HTTP exceptions, headers, filenames or malformed response fragments.
        print(json.dumps({"detail": "Request failed. Check the connection and private credentials or reconnect."}))
    return 1
