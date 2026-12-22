"""OAuth 2.1 — the second door's lock.

The device flow (`/auth/device/*`) is already OAuth's device grant in
everything but its endpoint names; what MCP clients (Claude, Codex, …) add
is discovery and the authorization-code grant with PKCE, run in the person's
browser. Both grants mint the SAME interactive key pair the device flow does
— an expiring api key plus a rotating refresh token — so nothing downstream
(capabilities, RLS, audit) learns a new credential shape. Tokens are opaque;
the resource server is this same service, so there is nothing a JWT would
tell it that the row does not.

Deliberately absent: scopes (the token carries the person, permissions are
their role's), third-party clients (every client acts as its own user),
unrestricted client registration. URL clients retain the existing same-host
or loopback policy; opt-in desktop registration binds callbacks exactly.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated
from urllib.parse import urlencode, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.api import auth as auth_api
from app.api import device as device_api
from app.web.routes import get_web_actor, render
from app.core.browser_auth import SESSION_COOKIE
from app.core.config import settings
from app.core.mcp_endpoints import DEFAULT_PATH, STANDARD_PATH, ResourceMismatch, oauth_target, resource_url
from app.core.request_context import resolved_base_url
from app.core.security import generate_token, hash_token
from app.db.session import bind_tenant_context, get_db
from app.models import ApiKey, OAuthPublicClient, OAuthAuthorizationCode, User, generate_api_key, hash_api_key
from app.schemas import DeviceStartRequest, DeviceTokenRequest, TokenRefreshRequest
from app.services import interactive_keys
from app.services.audit import record_audit

router = APIRouter(include_in_schema=False)
logger = logging.getLogger("oryh.oauth")

CODE_TTL = timedelta(minutes=10)
CONSENT_TTL = timedelta(minutes=10)
CONSENT_PARAMS = ("response_type", "client_id", "redirect_uri", "code_challenge",
                  "code_challenge_method", "state", "scope", "resource")
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def issuer() -> str:
    return resolved_base_url().rstrip("/")


def _dynamic_registration_available() -> bool:
    return settings.oauth_dynamic_registration_enabled or settings.oauth_glama_registration_enabled


# --- discovery (RFC 8414, RFC 9728) -----------------------------------------


@router.get("/.well-known/oauth-authorization-server")
def authorization_server_metadata():
    base = issuer()
    return {
        **({"registration_endpoint": f"{base}/oauth/register"}
           if _dynamic_registration_available() else {}),
        "issuer": base,
        "authorization_endpoint": f"{base}/oauth/authorize",
        "token_endpoint": f"{base}/oauth/token",
        "device_authorization_endpoint": f"{base}/oauth/device_authorization",
        "revocation_endpoint": f"{base}/oauth/revoke",
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token", DEVICE_GRANT],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "revocation_endpoint_auth_methods_supported": ["none"],
        "scopes_supported": [],
        "service_documentation": f"{base}/docs",
    }


def _protected_resource_document(path: str = DEFAULT_PATH) -> dict:
    return {
        "resource": resource_url(path),
        "authorization_servers": [issuer()],
        "bearer_methods_supported": ["header"],
        "resource_name": "oryh MCP",
    }


@router.get("/.well-known/oauth-protected-resource")
def protected_resource_metadata():
    return _protected_resource_document()


@router.get("/.well-known/oauth-protected-resource/mcp")
def protected_resource_metadata_for_mcp():
    return _protected_resource_document()


@router.get("/.well-known/oauth-protected-resource/mcp/v2")
def protected_resource_metadata_for_standard_mcp():
    return _protected_resource_document(STANDARD_PATH)


REGISTERED_CLIENT_PREFIX = "urn:oryh:oauth-client:"
WORKBUDDY_CONNECTIVITY_CALLBACK = "https://open.workbuddy.cn/oauth/callback/connectivity"
WORKBUDDY_QUALITY_EVALUATION_CALLBACK = "https://www.workbuddy.cn/console/as/p/connector/oauth/oryh/connect"
GLAMA_APP_CALLBACK = "https://glama.ai/api/app/mcp/oauth/callback"
GLAMA_APP_LOOPBACK_CALLBACK = "http://localhost:6749/callback"
GLAMA_CALLBACKS = frozenset({
    "https://glama.ai/mcp/inspector/oauth/callback",
    GLAMA_APP_CALLBACK,
})


def _registration_redirect_allowed(uri: str) -> bool:
    if len(uri) > 1000 or any(ord(c) < 33 for c in uri) or "\\" in uri:
        return False
    try:
        p = urlsplit(uri)
        port = p.port
    except ValueError:
        return False
    if p.fragment or p.username or p.password:
        return False
    if settings.oauth_glama_registration_enabled and uri in GLAMA_CALLBACKS:
        return True
    if not settings.oauth_dynamic_registration_enabled:
        return False
    if p.scheme == "https":
        return (
            settings.oauth_workbuddy_connectivity_callback_enabled
            and uri == WORKBUDDY_CONNECTIVITY_CALLBACK
        ) or (
            settings.oauth_workbuddy_quality_evaluation_callback_enabled
            and uri == WORKBUDDY_QUALITY_EVALUATION_CALLBACK
        )
    if p.scheme == "http" and p.hostname in {"127.0.0.1", "::1"}:
        return port is not None and 0 < port < 65536 and p.path == "/oauth/callback" and not p.query
    return (p.scheme == "workbuddy" and p.netloc == "workbuddy" and not p.query
            and p.path.startswith("/mcp/") and p.path.endswith("/oauth/callback"))


@router.post("/oauth/register", status_code=201)
async def register_public_client(request: Request, db: Annotated[Session, Depends(get_db)]):
    # Registration only records metadata. Login, consent and S256 remain mandatory.
    if not _dynamic_registration_available():
        raise HTTPException(404, "Dynamic client registration is disabled")
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 16384:
            return _oauth_error(400, "invalid_client_metadata", "Registration body is too large")
    try:
        data = json.loads(body)
    except (ValueError, UnicodeDecodeError):
        return _oauth_error(400, "invalid_client_metadata", "Expected a JSON object")
    if not isinstance(data, dict):
        return _oauth_error(400, "invalid_client_metadata", "Expected a JSON object")
    uris = data.get("redirect_uris")
    # The hosted Test Profile registers its HTTPS callback with a fixed
    # localhost fallback, even when it uses the HTTPS callback to authorize.
    glama_callback_pair = (
        settings.oauth_glama_registration_enabled
        and isinstance(uris, list) and len(uris) == 2 and GLAMA_APP_CALLBACK in uris
    )
    if (not isinstance(uris, list) or not 1 <= len(uris) <= 10
            or any(not isinstance(u, str) or not (
                _registration_redirect_allowed(u) or (glama_callback_pair and u == GLAMA_APP_LOOPBACK_CALLBACK)
            ) for u in uris)):
        if isinstance(uris, list) and all(isinstance(uri, str) for uri in uris):
            # Redirect URIs are public client metadata. Log only this rejected
            # field so an operator can approve an exact callback without
            # exposing any other registration metadata or request headers.
            logger.warning("OAuth client registration rejected redirect_uris=%r", uris)
        else:
            logger.warning("OAuth client registration rejected malformed redirect_uris")
        return _oauth_error(400, "invalid_redirect_uri", "Use an approved client callback")
    if (data.get("token_endpoint_auth_method", "none") != "none"
            or data.get("response_types", ["code"]) != ["code"]
            or not isinstance(data.get("grant_types", ["authorization_code"]), list)
            or "authorization_code" not in data.get("grant_types", ["authorization_code"])
            or any(g not in ("authorization_code", "refresh_token") for g in data.get("grant_types", []))
            or data.get("scope")):
        return _oauth_error(400, "invalid_client_metadata", "Only public authorization-code clients with PKCE are supported")
    name = data.get("client_name", "Desktop MCP client")
    if not isinstance(name, str) or not 1 <= len(name) <= 200 or any(ord(c) < 32 for c in name):
        return _oauth_error(400, "invalid_client_metadata", "Invalid client_name")
    row = OAuthPublicClient(redirect_uris=list(dict.fromkeys(uris)), client_name=name)
    db.add(row)
    db.commit()
    return JSONResponse(status_code=201, headers={"Cache-Control": "no-store"}, content={
        "client_id": REGISTERED_CLIENT_PREFIX + row.id,
        "client_name": row.client_name, "redirect_uris": row.redirect_uris,
        "token_endpoint_auth_method": "none", "response_types": ["code"],
        "grant_types": data.get("grant_types", ["authorization_code"]),
    })


# --- helpers ------------------------------------------------------------------


def _oauth_error(code: int, error: str, description: str) -> JSONResponse:
    return JSONResponse(
        status_code=code,
        content={"error": error, "error_description": description},
        headers={"Cache-Control": "no-store"},
    )


def _client_host(client_id: str) -> str | None:
    parts = urlsplit(client_id)
    if parts.scheme not in {"https", "http"} or not parts.netloc:
        return None
    return parts.hostname.lower() if parts.hostname else None


def _redirect_allowed(client_id: str, redirect_uri: str, db: Session | None = None) -> bool:
    """CIMD-lite: the client is a URL, and it may only be sent back to its
    own host over https — or to a loopback address on any port, which is
    how desktop and CLI agents receive a code."""
    if client_id.startswith(REGISTERED_CLIENT_PREFIX):
        from uuid import UUID
        try:
            client_key = str(UUID(client_id[len(REGISTERED_CLIENT_PREFIX):]))
        except ValueError:
            return False
        row = db.get(OAuthPublicClient, client_key) if db is not None else None
        return row is not None and redirect_uri in row.redirect_uris
    host = _client_host(client_id)
    parts = urlsplit(redirect_uri)
    if host is None or parts.fragment or not parts.hostname:
        return False
    if parts.scheme == "http" and parts.hostname.lower() in LOOPBACK_HOSTS:
        return True
    return parts.scheme == "https" and parts.hostname.lower() == host


def _redirect_with(redirect_uri: str, params: dict[str, str]) -> RedirectResponse:
    joiner = "&" if urlsplit(redirect_uri).query else "?"
    return RedirectResponse(
        f"{redirect_uri}{joiner}{urlencode(params)}", status_code=status.HTTP_303_SEE_OTHER
    )


def _same_origin(request: Request) -> bool:
    """A consent POST must come from this site: an Origin (or Referer) that
    names another origin is refused before the cookie is even read."""
    origin = request.headers.get("origin") or request.headers.get("referer")
    if not origin:
        return True
    parts = urlsplit(origin)
    here = urlsplit(issuer())
    return (parts.scheme, parts.netloc) == (here.scheme, here.netloc)


def _consent_fingerprint(p: dict[str, str]) -> str:
    return "|".join(p.get(key, "") for key in CONSENT_PARAMS)


def _pkce_matches(verifier: str, challenge: str) -> bool:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii") == challenge


def _as_utc(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def _token_response(api_key_plain: str, refresh_plain: str, expires_at: datetime | str | None) -> JSONResponse:
    expires_in = None
    expires_at = _as_utc(expires_at)
    if expires_at is not None:
        expires_in = max(0, int((expires_at - datetime.now(timezone.utc)).total_seconds()))
    return JSONResponse(
        {
            "access_token": api_key_plain,
            "token_type": "Bearer",
            "expires_in": expires_in,
            "refresh_token": refresh_plain,
            "scope": "",
        },
        headers={"Cache-Control": "no-store", "Pragma": "no-cache"},
    )


# --- authorization endpoint (browser) -----------------------------------------


def _authorize_context(request: Request) -> dict[str, str]:
    q = request.query_params
    return {
        "response_type": q.get("response_type", ""),
        "client_id": q.get("client_id", ""),
        "redirect_uri": q.get("redirect_uri", ""),
        "code_challenge": q.get("code_challenge", ""),
        "code_challenge_method": q.get("code_challenge_method", "S256"),
        "state": q.get("state", ""),
        "scope": q.get("scope", ""),
        "resource": q.get("resource", ""),
    }


def _validate_authorize(p: dict[str, str], db: Session):
    """The client and its redirect are checked BEFORE anything is sent back
    to them; every other problem is reported to the redirect, as the spec
    has it. Returns a redirect response for reportable errors, None when
    the request is sound."""
    if not _redirect_allowed(p["client_id"], p["redirect_uri"], db):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="client_id must be an https URL and redirect_uri its own https host or a loopback address",
        )
    if p["response_type"] != "code":
        return _redirect_with(p["redirect_uri"], {"error": "unsupported_response_type", "state": p["state"]})
    if not p["code_challenge"] or p["code_challenge_method"] != "S256":
        return _redirect_with(p["redirect_uri"], {
            "error": "invalid_request", "error_description": "PKCE S256 code_challenge is required",
            "state": p["state"],
        })
    if not oauth_target(p["resource"]):
        return _redirect_with(p["redirect_uri"], {
            "error": "invalid_target", "error_description": "Unknown MCP resource",
            "state": p["state"],
        })
    return None


@router.get("/oauth/authorize", response_class=HTMLResponse)
def authorize_page(request: Request, db: Annotated[Session, Depends(get_db)]):

    p = _authorize_context(request)
    problem = _validate_authorize(p, db)
    if problem is not None:
        return problem
    actor = get_web_actor(db, request.cookies.get(SESSION_COOKIE))
    if actor is None:
        target = f"/oauth/authorize?{urlencode(p)}"
        return RedirectResponse(f"/web/login?next={urlencode({'': target})[1:]}", status_code=status.HTTP_303_SEE_OTHER)
    user = db.get(User, actor.user_id)
    nonce = generate_token()
    db.add(OAuthAuthorizationCode(
        code_hash=hash_token(nonce),
        stage="consent",
        session_id=actor.credential_id,
        client_id=p["client_id"],
        redirect_uri=p["redirect_uri"],
        code_challenge=_consent_fingerprint(p),
        resource=oauth_target(p["resource"]),
        scope=p["scope"] or None,
        tenant_id=actor.tenant_id,
        user_id=actor.user_id,
        expires_at=datetime.now(timezone.utc) + CONSENT_TTL,
    ))
    db.commit()
    return render(
        "oauth_authorize.html", request, actor, db,
        user=user, params=p, consent=nonce, client_host=_client_host(p["client_id"]) or "Registered desktop client (unverified publisher)",
        redirect_host=urlsplit(p["redirect_uri"]).hostname,
    )


@router.post("/oauth/authorize", response_class=HTMLResponse)
async def authorize_decide(request: Request, db: Annotated[Session, Depends(get_db)]):

    form = await request.form()
    p = {key: str(form.get(key, "")) for key in (
        "response_type", "client_id", "redirect_uri", "code_challenge",
        "code_challenge_method", "state", "scope", "resource",
    )}
    p["code_challenge_method"] = p["code_challenge_method"] or "S256"
    problem = _validate_authorize(p, db)
    if problem is not None:
        return problem
    if not _same_origin(request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="consent must be posted from this site")
    actor = get_web_actor(db, request.cookies.get(SESSION_COOKIE))
    if actor is None:
        return RedirectResponse(f"/web/login?next={urlencode({'': '/oauth/authorize?' + urlencode(p)})[1:]}", status_code=status.HTTP_303_SEE_OTHER)
    # the consent token: minted when THIS session saw THIS request, spent once
    spent = db.execute(
        update(OAuthAuthorizationCode)
        .where(
            OAuthAuthorizationCode.code_hash == hash_token(str(form.get("consent", ""))),
            OAuthAuthorizationCode.stage == "consent",
            OAuthAuthorizationCode.session_id == actor.credential_id,
            OAuthAuthorizationCode.code_challenge == _consent_fingerprint(p),
            OAuthAuthorizationCode.consumed_at.is_(None),
            OAuthAuthorizationCode.expires_at > datetime.now(timezone.utc),
        )
        .values(consumed_at=datetime.now(timezone.utc))
    ).rowcount
    if spent != 1:
        # a person, not a client, is reading this: the consent page was left
        # open past its life or its button pressed twice. Say so on a page
        # with the way back, not in a JSON body they must decode themselves.
        db.rollback()
        joiner = "&" if urlsplit(p["redirect_uri"]).query else "?"
        page = render(
            "oauth_consent_expired.html", request, actor, db,
            client_host=_client_host(p["client_id"]) or "Registered desktop client (unverified publisher)",
            reopen_url=f"/oauth/authorize?{urlencode(p)}",
            client_url=p["redirect_uri"] + joiner + urlencode({
                "error": "access_denied", "error_description": "the consent expired", "state": p["state"],
            }),
        )
        page.status_code = status.HTTP_403_FORBIDDEN
        return page
    if str(form.get("decision", "")) != "approve":
        db.commit()
        return _redirect_with(p["redirect_uri"], {"error": "access_denied", "state": p["state"]})
    code = generate_token()
    db.add(OAuthAuthorizationCode(
        code_hash=hash_token(code),
        client_id=p["client_id"],
        redirect_uri=p["redirect_uri"],
        code_challenge=p["code_challenge"],
        resource=oauth_target(p["resource"]),
        scope=p["scope"] or None,
        tenant_id=actor.tenant_id,
        user_id=actor.user_id,
        stage="code",
        session_id=actor.credential_id,
        expires_at=datetime.now(timezone.utc) + CODE_TTL,
    ))
    db.commit()
    return _redirect_with(p["redirect_uri"], {"code": code, "state": p["state"], "iss": issuer()})


# --- token endpoint ------------------------------------------------------------


async def _grant_params(request: Request) -> dict[str, str]:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        data = await request.json()
    else:
        data = await request.form()
    return {key: str(value) for key, value in dict(data).items()}


def _redeem_code(db: Session, p: dict[str, str]) -> JSONResponse:
    code, verifier = p.get("code", ""), p.get("code_verifier", "")
    if not code or not verifier:
        return _oauth_error(400, "invalid_request", "code and code_verifier are required")
    row = db.scalar(select(OAuthAuthorizationCode).where(
        OAuthAuthorizationCode.code_hash == hash_token(code), OAuthAuthorizationCode.stage == "code",
    ))
    if row is None or row.consumed_at is not None or _as_utc(row.expires_at) < datetime.now(timezone.utc):
        return _oauth_error(400, "invalid_grant", "authorization code is unknown, spent or expired")
    if p.get("client_id", "") != row.client_id or p.get("redirect_uri", "") != row.redirect_uri:
        return _oauth_error(400, "invalid_grant", "client_id and redirect_uri must match the authorization request")
    if not _pkce_matches(verifier, row.code_challenge):
        return _oauth_error(400, "invalid_grant", "PKCE verification failed")
    target = oauth_target(row.resource)
    if not target or (p.get("resource") and oauth_target(p["resource"]) != target):
        return _oauth_error(400, "invalid_target", "Resource does not match the approved MCP endpoint")
    user = db.get(User, row.user_id)
    if user is None or user.status != "active":
        return _oauth_error(400, "invalid_grant", "the authorizing user is no longer active")
    # spend the code with a conditional UPDATE: two redemptions that both read
    # "unspent" cannot both mint a key — exactly one wins (review R08)
    spent = db.execute(
        update(OAuthAuthorizationCode)
        .where(OAuthAuthorizationCode.id == row.id, OAuthAuthorizationCode.consumed_at.is_(None))
        .values(consumed_at=datetime.now(timezone.utc))
    ).rowcount
    if spent != 1:
        db.rollback()
        return _oauth_error(400, "invalid_grant", "authorization code already redeemed")
    bind_tenant_context(db, row.tenant_id)
    db.info["audit_actor"] = f"user:{user.id}"
    plaintext = generate_api_key()
    api_key = ApiKey(
        tenant_id=row.tenant_id,
        key_hash=hash_api_key(plaintext),
        label=f"oauth:{_client_host(row.client_id)}",
        oauth_resource=target,
        user_id=user.id,
        role=user.role,
        is_active=True,
    )
    refresh_plain = interactive_keys.make_interactive(api_key)
    db.add(api_key)
    db.flush()
    record_audit(
        db,
        tenant_id=row.tenant_id,
        action="oauth.authorized",
        entity_type="user",
        entity_id=user.id,
        actor=f"user:{user.id}",
        detail={"key_id": api_key.id, "client_id": row.client_id, "resource": row.resource},
    )
    db.commit()
    return _token_response(plaintext, refresh_plain, api_key.expires_at)


def _refresh(db: Session, p: dict[str, str]) -> JSONResponse:
    token = p.get("refresh_token", "")
    if not token:
        return _oauth_error(400, "invalid_request", "refresh_token is required")
    try:
        target = oauth_target(p["resource"]) if p.get("resource") else None
        if p.get("resource") and not target:
            return _oauth_error(400, "invalid_target", "Unknown MCP resource")
        data = auth_api.refresh_interactive_key(
            TokenRefreshRequest(refresh_token=token), db, oauth_resource=target
        )["data"]
    except ResourceMismatch:
        return _oauth_error(400, "invalid_target", "Resource does not match the approved MCP endpoint")
    except HTTPException as exc:
        return _oauth_error(400, "invalid_grant", str(exc.detail))
    return _token_response(data["api_key"], data["refresh_token"], data.get("expires_at"))


def _device(db: Session, p: dict[str, str]) -> JSONResponse:
    device_code = p.get("device_code", "")
    if not device_code:
        return _oauth_error(400, "invalid_request", "device_code is required")
    try:
        target = oauth_target(p["resource"]) if p.get("resource") else None
        if p.get("resource") and not target:
            return _oauth_error(400, "invalid_target", "Unknown MCP resource")
        data = device_api.poll_device(DeviceTokenRequest(device_code=device_code), db, oauth_resource=target)["data"]
    except ResourceMismatch:
        return _oauth_error(400, "invalid_target", "Resource does not match the approved MCP endpoint")
    except HTTPException as exc:
        return _oauth_error(400, "invalid_grant", str(exc.detail))
    outcome = data.get("status")
    if outcome == "pending":
        return _oauth_error(400, "authorization_pending", "the person has not approved this device yet")
    if outcome == "expired":
        return _oauth_error(400, "expired_token", "the device code expired; start again")
    if outcome == "denied":
        return _oauth_error(400, "access_denied", "the person denied this device")
    return _token_response(data["api_key"], data["refresh_token"], data.get("expires_at"))


@router.post("/oauth/token")
async def token_endpoint(request: Request, db: Annotated[Session, Depends(get_db)]):
    p = await _grant_params(request)
    grant = p.get("grant_type", "")
    if grant == "authorization_code":
        return _redeem_code(db, p)
    if grant == "refresh_token":
        return _refresh(db, p)
    if grant == DEVICE_GRANT:
        return _device(db, p)
    return _oauth_error(400, "unsupported_grant_type", f"grant_type must be one of authorization_code, refresh_token, {DEVICE_GRANT}")


@router.post("/oauth/revoke")
async def revoke_endpoint(request: Request, db: Annotated[Session, Depends(get_db)]):
    """RFC 7009 — "Disconnect" in the client is a revocation on the server.

    Without this the client only forgot its copy: the key stayed live until
    its 24-hour expiry, the refresh token stayed good until first use, and
    Access credentials kept showing a device that no longer existed. Now a
    client that advertises disconnect calls here, and the row is deactivated
    the same way the person would have from the console.

    Either half of the pair revokes the whole pair — the access token, the
    current refresh token, or the one just rotated out (a lost-response
    retry may hold only that). Only the interactive pairs this door mints
    are reachable: a company service key is not an OAuth token and is not
    revocable by whoever holds it. The client is public (no secret), so
    proof of possession is the token itself; that is the safe direction,
    since holding it already means full use and revoking only narrows.
    Unknown or already-dead tokens answer 200 like live ones (§2.2): the
    endpoint does not confirm what exists.
    """
    p = await _grant_params(request)
    token = p.get("token", "")
    if not token:
        return _oauth_error(400, "invalid_request", "token is required")
    hint = p.get("token_type_hint", "")
    if hint and hint not in ("access_token", "refresh_token"):
        return _oauth_error(400, "unsupported_token_type", "token_type_hint must be access_token or refresh_token")
    presented = hash_api_key(token)
    api_key = db.scalar(
        select(ApiKey).where(
            ApiKey.is_active.is_(True),
            ApiKey.refresh_token_hash.is_not(None),
            or_(
                ApiKey.key_hash == presented,
                ApiKey.refresh_token_hash == presented,
                ApiKey.prior_refresh_token_hash == presented,
            ),
        )
    )
    if api_key is not None:
        bind_tenant_context(db, api_key.tenant_id)
        actor = f"user:{api_key.user_id}" if api_key.user_id else f"key:{api_key.id}"
        db.info["audit_actor"] = actor
        api_key.is_active = False
        record_audit(
            db,
            tenant_id=api_key.tenant_id,
            action="oauth.revoked",
            entity_type="api_key",
            entity_id=api_key.id,
            actor=actor,
            detail={"label": api_key.label, "presented": "refresh_token" if presented != api_key.key_hash else "access_token"},
        )
        db.commit()
    return Response(status_code=200, headers={"Cache-Control": "no-store", "Pragma": "no-cache"})


@router.post("/oauth/device_authorization")
async def device_authorization(request: Request, db: Annotated[Session, Depends(get_db)]):
    """RFC 8628's shape over the existing device flow: the client_id (a URL)
    or a client_name labels the device the person approves."""
    p = await _grant_params(request)
    client_name = p.get("client_name") or (_client_host(p.get("client_id", "")) or "agent")
    target = oauth_target(p.get("resource"))
    if not target:
        return _oauth_error(400, "invalid_target", "Unknown MCP resource")
    data = device_api.start_device(DeviceStartRequest(client_name=client_name), db, oauth_resource=target)["data"]
    return JSONResponse(data, headers={"Cache-Control": "no-store"})
