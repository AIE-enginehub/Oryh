from __future__ import annotations

import hmac
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Annotated

from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.browser_auth import CSRF_COOKIE, SESSION_COOKIE
from app.core.permissions import (
    grants_beyond,
    HOSTED_FLOW_AGENT_PERMISSIONS,
    HOSTED_FLOW_AGENT_ROLE,
    PRINCIPAL_HOSTED_FLOW_AGENT,
    PRINCIPAL_TENANT_SERVICE,
    permissions_cover,
    permissions_cover_any_scope,
)
from app.core.security import hash_token
from app.db.session import bind_tenant_context, get_db
from app.models import ApiKey, FlowSubscription, Role, Tenant, User, UserSession, hash_api_key
from app.services.interactive_keys import is_expired
from app.services.roles import permissions_of_role


@dataclass(frozen=True)
class Actor:
    tenant_id: str
    kind: str  # "user" (session or user-bound key) or "service" (tenant-level key)
    role: str  # tenant role name (system: admin/member) or "service"
    user_id: str | None = None
    employee_id: str | None = None
    credential_id: str | None = None
    # permission grants of the role; a tenant's own service key bypasses checks
    permissions: frozenset[str] = frozenset()
    # Hosted flow agents only: {entity_type: queue_filter} of the enabled
    # subscriptions this key serves. None = unconstrained (people, tenant
    # service keys). The server holds business writes to this boundary —
    # the prompt-level statement of it (flow_runner) is UX, this is the wall.
    write_scope: dict | None = None
    # service actors only: whose machine holds the key (core/permissions.py)
    principal_kind: str = PRINCIPAL_TENANT_SERVICE
    oauth_resource: str | None = None

    @property
    def label(self) -> str:
        if self.kind == "user":
            return f"user:{self.user_id}"
        return f"key:{self.credential_id}"

    @property
    def bypasses_permissions(self) -> bool:
        """A tenant's own service key has never been permission-checked: the
        tenant issued it to itself, and it is the recovery credential of last
        resort. A principal held by anyone else — today ORYH's hosted flow
        agent — carries grants like every other actor, so what it may do is
        enumerable rather than a matter of trust."""
        return self.kind == "service" and self.principal_kind == PRINCIPAL_TENANT_SERVICE


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def as_utc(value: datetime) -> datetime:
    # SQLite returns naive datetimes for DateTime(timezone=True) columns.
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


_as_utc = as_utc


def _ensure_tenant_active(db: Session, tenant_id: str) -> Tenant:
    tenant = db.get(Tenant, tenant_id)
    if tenant is None or tenant.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="tenant is suspended")
    return tenant


def _ensure_flow_runner_allowed(tenant: Tenant) -> None:
    """The platform's per-company switch on hosted flow driving, enforced where
    the hosted principal authenticates rather than only where the runner
    discovers tenants. A runner that already holds this company's credential
    keeps polling after the switch is turned off; this is what turns it away,
    on its very next request, with a reason it logs and moves on from."""
    if not tenant.flow_runner_enabled:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="hosted flow runner is switched off for this tenant",
        )


def _actor_from_user(db: Session, user: User, credential_id: str, oauth_resource: str | None = None) -> Actor:
    return Actor(
        tenant_id=user.tenant_id,
        kind="user",
        role=user.role,
        user_id=user.id,
        employee_id=user.employee_id,
        credential_id=credential_id,
        oauth_resource=oauth_resource,
        permissions=permissions_of_role(db, user.tenant_id, user.role),
    )


def _resolve_session_actor(db: Session, token: str) -> Actor:
    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_token(token),
            UserSession.revoked_at.is_(None),
        )
    )
    if session is None or _as_utc(session.expires_at) < datetime.now(timezone.utc):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid or expired session")
    user = db.get(User, session.user_id)
    if user is None or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="user is not active")
    _ensure_tenant_active(db, user.tenant_id)
    bind_tenant_context(db, user.tenant_id)
    return _actor_from_user(db, user, session.id)


def _resolve_bearer_actor(db: Session, token: str) -> Actor:
    """`Authorization: Bearer` carries either a browser session token or an
    API key — the OAuth 2.1 access token IS the interactive api key the
    device flow mints, and MCP clients present it as a bearer. A session
    wins when one matches; otherwise the token is read as a key, whose own
    refusal (invalid / expired) is the answer."""
    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == hash_token(token), UserSession.revoked_at.is_(None)
        )
    )
    if session is not None:
        return _resolve_session_actor(db, token)
    return _resolve_api_key_actor(db, token)


def _resolve_api_key_actor(db: Session, api_key_value: str) -> Actor:
    api_key = db.scalar(
        select(ApiKey).where(ApiKey.key_hash == hash_api_key(api_key_value), ApiKey.is_active.is_(True))
    )
    if api_key is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid API key")
    if is_expired(api_key):
        # Distinguishable from "invalid" on purpose: the agent holding this key
        # is one refresh away from working, and its skills say what to do with
        # exactly this wording.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=(
                "API key expired — POST /auth/token/refresh with your refresh "
                "token, or reconnect with the oryh-connect skill"
            ),
        )
    tenant = _ensure_tenant_active(db, api_key.tenant_id)
    bind_tenant_context(db, api_key.tenant_id)
    if api_key.user_id is None:
        principal_kind = api_key.principal_kind or PRINCIPAL_TENANT_SERVICE
        write_scope = None
        if principal_kind == PRINCIPAL_HOSTED_FLOW_AGENT:
            _ensure_flow_runner_allowed(tenant)
            # the boundary the tenant actually enrolled in: writes outside it
            # are refused even if the model talks itself into them
            write_scope = {
                row.entity_type: dict(row.queue_filter or {})
                for row in db.scalars(
                    select(FlowSubscription).where(
                        FlowSubscription.tenant_id == api_key.tenant_id,
                        FlowSubscription.api_key_id == api_key.id,
                        FlowSubscription.enabled.is_(True),
                    )
                )
            }
        return Actor(
            tenant_id=api_key.tenant_id,
            kind="service",
            role=api_key.role or "service",
            credential_id=api_key.id,
            principal_kind=principal_kind,
            # A hosted principal's grants are the tenant's `hosted_flow_agent`
            # role — seeded with the platform default, edited by the tenant's
            # administrator like any other role (2026-10-07). A tenant that
            # runs its own unattended agent decides its grants; the hosted
            # one is the same decision.
            permissions=(
                hosted_agent_permissions(db, api_key.tenant_id)
                if principal_kind == PRINCIPAL_HOSTED_FLOW_AGENT
                else frozenset()
            ),
            write_scope=write_scope,
        )
    user = db.get(User, api_key.user_id)
    if user is None or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="API key owner is not active")
    return _actor_from_user(db, user, api_key.id, api_key.oauth_resource)


def hosted_agent_permissions(db: Session, tenant_id: str) -> frozenset[str]:
    """What the hosted flow agent may do here: the tenant's `hosted_flow_agent`
    role, or the shipped default until provisioning has created that role."""
    role = db.scalar(
        select(Role).where(Role.tenant_id == tenant_id, Role.name == HOSTED_FLOW_AGENT_ROLE, Role.is_system.is_(True))
    )
    if role is None:
        return frozenset(HOSTED_FLOW_AGENT_PERMISSIONS)
    return frozenset(role.permissions_jsonb or [])


def ensure_grants_within_own(actor: "Actor", grants, *, what: str) -> None:
    """A person hands out only what they hold. The system administrator
    role and a tenant's own service key are outside the rule — they hold
    everything by definition; everyone else, `users.manage` included, may
    assign or build a role only from grants they themselves carry."""
    if actor.bypasses_permissions or actor.role == "admin":
        return
    beyond = grants_beyond(actor.permissions, grants)
    if beyond:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"{what} grants what you do not hold: {', '.join(beyond)} — an administrator does that",
        )


def ensure_may_assign_role(db: Session, actor: "Actor", role_name: str) -> None:
    """Inviting or moving a person into a role is granting that role's
    permissions; the rule above, read off the role."""
    ensure_grants_within_own(actor, permissions_of_role(db, actor.tenant_id, role_name), what=f"role {role_name!r}")


def ensure_may_act_on_user(db: Session, actor: "Actor", user) -> None:
    """The same rule, read off the person acted on. Demoting, disabling or
    re-addressing someone, mailing them a reset link, or minting a key in
    their name can give their reach to whoever does it — so outside
    the administrator, only a person whose role is within the actor's own
    grants may be acted on (review 2026-10-19, F01)."""
    if actor.bypasses_permissions or actor.role == "admin":
        return
    beyond = grants_beyond(actor.permissions, permissions_of_role(db, actor.tenant_id, user.role))
    if beyond:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"{user.email} holds what you do not: {', '.join(beyond)} — "
                "changing their account or credentials is an administrator's"
            ),
        )


# What a key in someone's name would let its issuer reach past them: access
# control itself, and the workspace skills every bundle carries — the
# administrator's agent included — which are instructions, not data
# (review 2026-10-22, N2).
ACCESS_CAPABILITIES = ("users.manage", "keys.manage", "skills.manage")


def ensure_may_issue_key_for(db: Session, actor: "Actor", user) -> None:
    """A key desk issues personal keys to the people it equips — that is its
    job, and the plaintext passes through its hands. What it may not do is
    mint its way into access control: no key for an administrator, nor for
    anyone holding a users.manage, keys.manage or skills.manage grant the
    desk lacks (review 2026-10-19, F01; 2026-10-22, N2)."""
    if actor.bypasses_permissions or actor.role == "admin":
        return
    held = permissions_of_role(db, actor.tenant_id, user.role)
    access = [grant for grant in held if grant.partition(":")[0] in ACCESS_CAPABILITIES]
    beyond = grants_beyond(actor.permissions, access)
    if user.role == "admin" or beyond:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"{user.email} administers access ({', '.join(beyond) or 'admin'}) — "
                "a key in their name is an administrator's to issue"
            ),
        )


def ensure_may_issue_service_key(actor: "Actor") -> None:
    """A workspace service key is never permission-checked, so issuing one
    is handing out everything; only the administrator does that."""
    if actor.bypasses_permissions or actor.role == "admin":
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="a workspace service key holds every capability — an administrator issues it",
    )


def authenticate_credential(db: Session, credential: str) -> None:
    """Whether a presented credential still authenticates — the gate the
    idempotency middleware runs before it replays a stored answer. The
    string is the middleware's own `kind:value`; each kind resolves exactly
    as a fresh request with it would, and the same HTTPException says why
    not. CSRF is not re-checked: the stored answer was produced by a request
    that passed it, and nothing is written on a replay."""
    kind, _, value = credential.partition(":")
    if kind == "key":
        _resolve_api_key_actor(db, value)
    elif kind == "bearer":
        _resolve_bearer_actor(db, value)
    elif kind == "session":
        _resolve_session_actor(db, value)
    else:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="unknown credential")


def get_actor(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    authorization: Annotated[str | None, Header()] = None,
    session_token: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
    csrf_cookie: Annotated[str | None, Cookie(alias=CSRF_COOKIE)] = None,
    csrf_header: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> Actor:
    actor = _authenticate(
        request, db, x_api_key, authorization, session_token, csrf_cookie, csrf_header
    )
    # The ORM audit listener reads this off the session it is flushing. Stamped
    # here because this is the one place every authenticated request passes
    # through, and stamped from the credential rather than from anything the
    # caller said about itself.
    db.info["audit_actor"] = actor.label
    # Read visibility (app/api/visibility.py) is applied where rows are
    # fetched, not where routes are declared; this is how it knows for whom.
    db.info["actor"] = actor
    return actor


def _authenticate(
    request: Request,
    db: Session,
    x_api_key: str | None,
    authorization: str | None,
    session_token: str | None,
    csrf_cookie: str | None,
    csrf_header: str | None,
) -> Actor:
    if authorization and authorization.lower().startswith("bearer "):
        return _resolve_bearer_actor(db, authorization[7:].strip())
    if x_api_key:
        return _resolve_api_key_actor(db, x_api_key)
    if session_token:
        actor = _resolve_session_actor(db, session_token)
        if request.method not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
            if csrf_cookie is None or csrf_header is None or not hmac.compare_digest(
                csrf_cookie.encode("utf-8"), csrf_header.encode("utf-8")
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="missing or invalid CSRF token",
                )
        return actor
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="X-API-Key header, Authorization bearer token, or browser session cookie is required",
    )


def get_user_key_actor(
    db: Annotated[Session, Depends(get_db)],
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> Actor:
    """Self-service endpoints for a person's local agent: only a user-bound
    API key from a private profile is accepted."""
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-API-Key header is required",
        )
    actor = _resolve_api_key_actor(db, x_api_key)
    if actor.kind != "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="a user-bound API key is required",
        )
    return actor


def get_api_key_actor(
    db: Annotated[Session, Depends(get_db)],
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> Actor:
    """Any API key — user-bound or the tenant service key — but never a
    browser session.

    The flow agent runs on the tenant service key by design: it acts for the
    company, not a person, so its audit label must stay `key:<id>` rather than
    borrowing some admin who did not do the work. That agent needs its own
    skills, and a service key holds no less than it could already read —
    `GET /skills/{ref}/files/{path}` serves full skill content to any
    authenticated actor — so refusing it a rendered bundle protected nothing
    and only broke the documented deployment."""
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-API-Key header is required",
        )
    return _resolve_api_key_actor(db, x_api_key)


def has_permission(actor: Actor, verb: str, scope: str | None = None) -> bool:
    if actor.bypasses_permissions:
        return True
    return permissions_cover(actor.permissions, verb, scope)


def has_permission_any_scope(actor: Actor, verb: str) -> bool:
    """`has_permission` for a question that does not name a scope. See
    `permissions_cover_any_scope`."""
    if actor.bypasses_permissions:
        return True
    return permissions_cover_any_scope(actor.permissions, verb)


def require_permission(actor: Actor, verb: str, scope: str | None = None) -> None:
    if not has_permission(actor, verb, scope):
        target = f"{verb}:{scope}" if scope else verb
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"requires capability {target}",
        )


def attributed(actor: Actor, provided: str | None) -> str | None:
    """Server-side actor attribution for *_by fields: user-kind actors are
    always recorded as themselves; a tenant's own service key may attribute
    explicitly (backward-compatible multi-principal agent behavior) and falls
    back to its key label.

    A hosted principal may never attribute: ORYH operates it inside a customer's
    tenant, and a supplier that can sign a write as one of the customer's people
    is not auditable. Its writes are always `key:<id>`, which resolves to the
    hosted display name."""
    if actor.kind == "user" or actor.principal_kind == PRINCIPAL_HOSTED_FLOW_AGENT:
        return actor.label
    return provided if provided is not None else actor.label


def enforce_member_employee(actor: Actor, employee_id: str | None) -> None:
    """Actors without tenant.act_for_any_employee may only act on records
    belonging to their own linked employee."""
    if actor.kind == "user" and not has_permission(actor, "tenant.act_for_any_employee"):
        if actor.employee_id is None or actor.employee_id != employee_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="this credential can only act on its own employee records",
            )
