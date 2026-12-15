"""MCP — the second door.

One stateless JSON-RPC endpoint, `POST /mcp` (Streamable HTTP, no session,
no server-initiated stream), behind the same service layer as REST: the
bearer is the OAuth access token (an interactive api key) or an api key,
resolved by the same `get_actor`, so capabilities, RLS and the audit stamp
are exactly what a REST call would get. Tool calls are dispatched IN
PROCESS through the ASGI app, never re-implemented — a tool is a binding
of the REST contract, not a second API.

What stays out of tools: judgement. Skills — the reading before a write,
the read-back, the iron rules — are delivered as MCP prompts and their
reference files as resources, filtered by the caller's role exactly as a
bundle would be. An MCP client gets the same three layers a skills-only
agent gets: mechanics (tools), judgement (prompts), reference (resources).
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.api.deps import Actor, _authenticate
from app.api.oauth import issuer
from app.core.browser_auth import CSRF_COOKIE, SESSION_COOKIE
from app.core.config import settings
from app.core.request_context import resolved_api_base_url, resolved_base_url
from app.db.session import get_db
from app.models import Tenant, User
from app.services.bundles import (
    apply_brand,
    calibration_section,
    clean_skill_text,
    eligible_skills,
    render_content,
    service_permissions,
    tenant_slug,
)
from app.services.delivery import for_delivery

router = APIRouter(include_in_schema=False)

# Only advertise implemented, published protocol revisions. Unknown clients
# negotiate the preferred revision instead of an invented future version.
PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
SERVER_INFO = {"name": "oryh", "version": "1"}
# Many clients never load prompts: an agent may see only the tools and this
# string. So the rules every skill shares live here too, compressed. Keep it
# within about 150 words (clients truncate); tests/test_mcp.py pins each rule.
INSTRUCTIONS = (
    "oryh is an AI-native ERP/CRM. Tools are the mechanics; the judgement lives "
    "in the skills. Before acting at a desk, fetch its skill (oryh_skills lists "
    "them, oryh_skill returns one) and follow it. If you cannot, stay read-only "
    "and tell the person. Five rules hold everywhere: "
    "1. Confirm before writing: show the facts about to be written and wait for "
    "an explicit yes. "
    "2. Label every value you supplied yourself (a date, amount or match not "
    "stated). "
    "3. On 403, stop and name the missing capability the detail gives; no other "
    "route grants it. "
    "4. A 404 does not mean it does not exist: it may be a record you may not "
    "read. Say so; do not search elsewhere. "
    "5. Every write carries an idempotency key: a new UUID per act, the same "
    "one on a retry. "
    "Answer the person's question first and only what was asked."
)

READ = "GET"
API = "/api/v1"


def _mcp_actor(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> Actor:
    """The REST authenticator, with RFC 9728's discovery hint on refusal so
    an MCP client can find the authorization server on its own."""
    try:
        return _authenticate(
            request, db,
            request.headers.get("x-api-key"),
            request.headers.get("authorization"),
            request.cookies.get(SESSION_COOKIE),
            request.cookies.get(CSRF_COOKIE),
            request.headers.get("x-csrf-token"),
        )
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            raise HTTPException(
                status_code=401,
                detail=exc.detail,
                headers={
                    "WWW-Authenticate": (
                        f'Bearer resource_metadata="{issuer()}/.well-known/oauth-protected-resource/mcp"'
                    )
                },
            )
        raise


# --- the tool surface ---------------------------------------------------------


def _tool(
    name: str,
    description: str,
    properties: dict,
    required: list[str],
    *,
    read_only: bool,
    destructive: bool = False,
    idempotent: bool = False,
) -> dict:
    """One MCP tool descriptor. The annotations are the standard hints a host
    reads before calling: a client that treated `oryh_get` as a possible write
    once dragged a person's screen to a sales order for asking a question.
    Hosts decide approval by tool, not by argument, so reads and writes are
    separate tools: `oryh_read` (GET, read-only) and `oryh_write` (every other
    method, destructive, keyed). `oryh_request` carried both and so had to
    carry the writer's hints, which made every read look like a write."""
    return {
        "name": name,
        "description": description,
        "inputSchema": {"type": "object", "properties": properties, "required": required},
        "annotations": {
            "readOnlyHint": read_only,
            "destructiveHint": False if read_only else destructive,
            "idempotentHint": True if read_only else idempotent,
            "openWorldHint": False,
        },
    }


TOOLS: list[dict] = [
    _tool(
        "oryh_read",
        "Read anything in oryh: a GET of any REST operation exactly as the skills document it — path "
        "under /api/v1 (e.g. /customers, /sales-orders/{id}/detail) and optional query parameters in "
        "`query`, never in the path. Never writes. The response is the API's own envelope; a 4xx is "
        "returned as an error with the API's detail — read it, it names the fix. A 403 names the "
        "missing capability: stop and say so. A 404 may be a record you may not read, not a missing one. Paths outside the "
        "OpenAPI contract are refused. Writes go through oryh_write.",
        {
            "path": {"type": "string"},
            "query": {"type": "object", "additionalProperties": True},
        },
        ["path"],
        read_only=True,
    ),
    _tool(
        "oryh_write",
        "Change something in oryh: a POST, PATCH, PUT or DELETE of a REST operation exactly as the "
        "skills document it. Only after the person confirmed: show them the facts this will write, "
        "label every value you supplied yourself, and wait for an explicit yes. Give method, path under /api/v1 (e.g. /customers, /sales-orders/{id}/submit), "
        "optional query and JSON body. idempotency_key is required: a UUID you make up for this one "
        "act. If the call is cut off, repeat it with the same key and body — the server answers what "
        "the first attempt did and writes nothing twice. A 4xx is returned as an error with the API's "
        "detail. Reads go through oryh_read.",
        {
            "method": {"type": "string", "enum": ["POST", "PATCH", "PUT", "DELETE"]},
            "path": {"type": "string"},
            "query": {"type": "object", "additionalProperties": True},
            "body": {"type": "object", "additionalProperties": True},
            "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 200},
        },
        ["method", "path", "idempotency_key"],
        read_only=False,
        destructive=True,
    ),
    _tool(
        "oryh_request",
        "DEPRECATED — use oryh_read for GET and oryh_write for every write; this tool is kept for one "
        "release so older prompts keep working. Calls any oryh REST operation: method, path under "
        "/api/v1, optional query and JSON body, and an idempotency_key on every write.",
        {
            "method": {"type": "string", "enum": ["GET", "POST", "PATCH", "PUT", "DELETE"]},
            "path": {"type": "string"},
            "query": {"type": "object", "additionalProperties": True},
            "body": {"type": "object", "additionalProperties": True},
            "idempotency_key": {"type": "string", "minLength": 1, "maxLength": 200},
        },
        ["method", "path"],
        read_only=False,
        destructive=True,
    ),
    _tool(
        "oryh_skills",
        "The skills this credential can use, each with its one-line purpose: pick the one for the "
        "business at hand, then fetch it with oryh_skill. Never writes.",
        {},
        [],
        read_only=True,
    ),
    _tool(
        "oryh_skill",
        "Fetch a skill's full text, with this workspace's calibration — the same text as the MCP prompt "
        "of that name. Fetch the relevant skill before handling that kind of business and follow its "
        "confirmation and never-do rules: no skill, no write. Pass `reference` (a path the skill lists, "
        "e.g. references/api.md) to read one of its reference files. Never writes.",
        {"name": {"type": "string"}, "reference": {"type": "string"}},
        ["name"],
        read_only=True,
    ),
    _tool(
        "oryh_contract",
        "One operation's contract: every query parameter and body field with type and required/optional. "
        "Read the skill's flow first; call this only when a parameter is uncertain, instead of loading the "
        "skill's whole api-contract reference. `path` may be the template or a concrete path "
        "(/sales-orders/{order_id}/submit or /sales-orders/42/submit). Never writes.",
        {"method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]}, "path": {"type": "string"}},
        ["method", "path"],
        read_only=True,
    ),
    _tool(
        "oryh_list",
        "List a collection with filters (status, keyword, ids, page/size) — the everyday answer: "
        "master-data lists return active rows unless status=all is passed.",
        {"collection": {"type": "string"}, "filters": {"type": "object", "additionalProperties": True}},
        ["collection"],
        read_only=True,
    ),
    _tool("oryh_get", "Read one record by id.", {"collection": {"type": "string"}, "id": {"type": "string"}}, ["collection", "id"], read_only=True),
    _tool("oryh_detail", "Read a document's /detail — lines, derived totals, drift, execution.", {"collection": {"type": "string"}, "id": {"type": "string"}}, ["collection", "id"], read_only=True),
    _tool("builtin_object_types", "What oryh ships — before ever proposing a custom object.", {}, [], read_only=True),
    _tool("object_directory", "Every object type this workspace has, builtin and custom, with counts.", {}, [], read_only=True),
    _tool("setup_report", "Where this workspace stands: derived from live data, stored nowhere.", {}, [], read_only=True),
    _tool(
        "upload_attachment",
        "Upload evidence (receipt, contract original, picture) — base64 bytes, 10 MB max, deduplicated by content; returns the attachment id to link from a document.",
        {"filename": {"type": "string"}, "content_type": {"type": "string"}, "content_base64": {"type": "string"}},
        ["filename", "content_type", "content_base64"],
        read_only=False,
        idempotent=True,
    ),
]


@lru_cache(maxsize=1)
def _contract() -> list[tuple[str, re.Pattern[str]]]:
    """(METHOD, path regex) for every REST operation — the contract a tool
    call must match. Derived from the OpenAPI document, never listed."""
    from app.main import app

    operations = []
    for path, methods in app.openapi()["paths"].items():
        pattern = "^" + re.sub(r"\{[^}]+\}", r"[^/]+", re.escape(path).replace(r"\{", "{").replace(r"\}", "}")) + "$"
        for method in methods:
            if method.upper() in {"GET", "POST", "PATCH", "PUT", "DELETE"}:
                operations.append((method.upper(), re.compile(pattern)))
    return operations


def _in_contract(method: str, path: str) -> bool:
    return any(m == method and rx.match(path) for m, rx in _contract())


def _normalise_path(path: str) -> str:
    if not path.startswith("/"):
        path = "/" + path
    if not path.startswith(API + "/") and path != API:
        path = API + path
    return path


async def _dispatch(request: Request, method: str, path: str, query: dict | None, body: Any,
                    idempotency_key: str | None = None) -> dict:
    """Run the REST operation in process, as the same principal: the
    incoming credential headers travel with the call, so the audit stamp
    and every guard are the REST ones."""
    path = _normalise_path(path)
    if not _in_contract(method, path):
        return {"isError": True, "content": [{"type": "text", "text": f"{method} {path} is not an operation of the oryh API — see the skill's api reference"}]}
    headers = {}
    for name in ("authorization", "x-api-key", "cookie", "x-csrf-token"):
        if name in request.headers:
            headers[name] = request.headers[name]
    if idempotency_key:
        # Travels into the in-process call like any other header, where the
        # idempotency middleware sees it (app/core/idempotency.py).
        headers["Idempotency-Key"] = str(idempotency_key)
    transport = httpx.ASGITransport(app=request.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://oryh.internal") as client:
        response = await client.request(method, path, params=query or None, json=body if body is not None else None, headers=headers)
    text = response.text
    try:
        structured = response.json() if text else None
    except ValueError:
        structured = None
    result: dict[str, Any] = {"content": [{"type": "text", "text": text or f"HTTP {response.status_code}"}]}
    if isinstance(structured, dict):
        result["structuredContent"] = structured
    if response.status_code >= 400:
        result["isError"] = True
    return result


WRITES = ("POST", "PATCH", "PUT", "DELETE")

DEPRECATED_REQUEST = (
    "oryh_request is deprecated and will be removed in a later release: use oryh_read for this "
    "call (GET) and oryh_write for writes, with the same path, query and body."
)


def _refusal(text: str) -> dict:
    """A tool-level error the caller can fix and repeat at once: it names the
    tool and the argument to use, the way an API 4xx names the field."""
    return {"isError": True, "content": [{"type": "text", "text": text}]}


async def _call_tool(request: Request, db: Session, actor: Actor, name: str, args: dict) -> dict:
    if name == "oryh_skills":
        return _text(json.dumps({"skills": [
            {"name": skill.name, "title": skill.title or skill.name, "purpose": _purpose(skill)}
            for skill in _skills(db, actor)
        ]}, ensure_ascii=False))
    if name == "oryh_skill":
        return _skill_tool(db, actor, str(args.get("name", "")), args.get("reference"))
    if name == "oryh_read":
        method = str(args.get("method") or READ).upper()
        if method != READ:
            return _refusal(f"oryh_read only reads (GET); {method} {args.get('path', '')} is a write — "
                            "call oryh_write with the same method, path and body, and an idempotency_key.")
        return await _dispatch(request, READ, str(args.get("path", "")), args.get("query"), None)
    if name == "oryh_write":
        method = str(args.get("method") or "").upper()
        if method not in WRITES:
            hint = ("a GET is a read — call oryh_read with the same path and query"
                    if method == READ else f"method must be one of {', '.join(WRITES)}")
            return _refusal(f"oryh_write only writes: {hint}.")
        key = args.get("idempotency_key")
        if not isinstance(key, str) or not key.strip():
            return _refusal("oryh_write needs an idempotency_key: make up a new UUID for this one act and "
                            "repeat the call with it. If a call is cut off, repeat it with the same key and "
                            "body — the server answers what the first attempt did and writes nothing twice.")
        return await _dispatch(request, method, str(args.get("path", "")), args.get("query"), args.get("body"),
                               idempotency_key=key)
    if name == "oryh_request":
        result = await _dispatch(request, str(args.get("method", "GET")).upper(), str(args.get("path", "")), args.get("query"), args.get("body"),
                                 idempotency_key=args.get("idempotency_key"))
        # the answer stays first, so an older caller reads it where it always did
        result["content"].append({"type": "text", "text": DEPRECATED_REQUEST})
        return result
    if name == "oryh_contract":
        return await _dispatch(request, READ, "/api-contract",
                               {"method": str(args.get("method", "")).upper(), "path": str(args.get("path", ""))}, None)
    if name == "oryh_list":
        return await _dispatch(request, READ, f"/{str(args.get('collection', '')).strip('/')}", args.get("filters"), None)
    if name == "oryh_get":
        return await _dispatch(request, READ, f"/{str(args.get('collection', '')).strip('/')}/{args.get('id', '')}", None, None)
    if name == "oryh_detail":
        return await _dispatch(request, READ, f"/{str(args.get('collection', '')).strip('/')}/{args.get('id', '')}/detail", None, None)
    if name == "builtin_object_types":
        return await _dispatch(request, READ, "/builtin-object-types", None, None)
    if name == "object_directory":
        return await _dispatch(request, READ, "/object-directory", None, None)
    if name == "setup_report":
        return await _dispatch(request, READ, "/workspace/setup-report", None, None)
    if name == "upload_attachment":
        return await _dispatch(request, "POST", "/attachments", None, {
            "filename": args.get("filename"), "content_type": args.get("content_type"),
            "content_base64": args.get("content_base64"),
        })
    raise KeyError(name)


# --- prompts and resources: the skills, by the caller's reach ------------------


# Skills about keeping installed bundle files current mean nothing over a
# connection that always serves the registry's current text.
BUNDLE_ONLY_SKILLS = frozenset({"oryh-skill-sync"})


def _skills(db: Session, actor: Actor):
    permissions = service_permissions() if actor.kind == "service" else actor.permissions
    return [
        skill for skill in eligible_skills(
            db, actor.tenant_id, permissions,
            user_id=actor.user_id, role=actor.role, ignore_audience=actor.kind == "service",
        )
        if skill.name not in BUNDLE_ONLY_SKILLS
    ]


def _is_mcp_resource(path: str) -> bool:
    """A skill's reading material. Bundled scripts run on the person's machine
    and `agents/*.yaml` configures a local runtime; neither is text for an MCP
    agent, and a script served as markdown invites it to reimplement one."""
    return path != "SKILL.md" and path.endswith(".md") and not path.startswith(("scripts/", "agents/"))


def _render_context(db: Session, actor: Actor) -> dict[str, str]:
    tenant = db.get(Tenant, actor.tenant_id)
    user = db.get(User, actor.user_id) if actor.user_id else None
    return {
        "ORYH_BASE_URL": resolved_base_url(),
        "ORYH_API_BASE_URL": resolved_api_base_url(),
        "CREDENTIAL_PROFILE": "<use the connected MCP session>",
        "EMPLOYEE_ID": actor.employee_id or "",
        "USER_NAME": (user.name or user.email) if user else "service",
        "TENANT_NAME": tenant.name if tenant else "",
        "TENANT_SLUG": tenant_slug(tenant),
        "INSTALL_DIR": "",
    }


def _render(content: str, context: dict[str, str]) -> str:
    return clean_skill_text(apply_brand(render_content(for_delivery(content, "mcp"), context)))


def _skill(db: Session, actor: Actor, name: str):
    """The named skill if it reaches this credential. A skill that exists but
    is gated and one that does not exist look the same: like a REST 404."""
    return next((s for s in _skills(db, actor) if s.name == name), None)


def _skill_text(db: Session, actor: Actor, skill) -> str:
    # the workspace's own refinement rides the prompt exactly as it rides a bundle
    return _render(skill.files_jsonb.get("SKILL.md", "") + calibration_section(skill.calibration), _render_context(db, actor))


def _references(skill) -> list[str]:
    return [path for path in sorted(skill.files_jsonb) if _is_mcp_resource(path)]


def _reference_text(db: Session, actor: Actor, skill, path: str) -> str | None:
    if path not in skill.files_jsonb or not _is_mcp_resource(path):
        return None
    return _render(skill.files_jsonb[path], _render_context(db, actor))


def _purpose(skill) -> str:
    """One line for routing: the description's first sentence."""
    text = " ".join((skill.description or skill.title or skill.name).split())
    first = re.split(r"(?<=[.!?])\s", text, maxsplit=1)[0]
    return first if len(first) <= 240 else first[:239] + "…"


def _text(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}]}


def _skill_tool(db: Session, actor: Actor, name: str, reference: Any) -> dict:
    """Prompts and resources as a tool, for the many clients that never load
    prompts: the same text, filtered by the same reach."""
    skill = _skill(db, actor, name)
    if skill is None:
        return _refusal(f"404: no skill {name!r} reaches this credential — it does not exist or needs a "
                        "capability you lack. Call oryh_skills for the ones you can use; without the "
                        "skill for this business, stay read-only and tell the person.")
    if reference:
        text = _reference_text(db, actor, skill, str(reference))
        if text is None:
            listed = ", ".join(_references(skill)) or "none"
            return _refusal(f"404: {name} has no reference {reference!r}. Its references: {listed}.")
        return _text(text)
    text = _skill_text(db, actor, skill)
    references = _references(skill)
    if references:
        text += ("\n\n---\nReference files (read with oryh_skill, name=" + json.dumps(name)
                 + ", reference=<path>): " + ", ".join(references))
    return _text(text)


def _prompt_entries(db: Session, actor: Actor) -> list[dict]:
    return [
        {"name": skill.name, "title": skill.title or skill.name, "description": (skill.description or "")[:1000], "arguments": []}
        for skill in _skills(db, actor)
    ]


def _resource_entries(db: Session, actor: Actor) -> list[dict]:
    entries = []
    for skill in _skills(db, actor):
        for path in sorted(skill.files_jsonb):
            if not _is_mcp_resource(path):
                continue
            entries.append({
                "uri": f"oryh://skills/{skill.name}/{path}",
                "name": f"{skill.name}/{path}",
                "mimeType": "text/markdown",
            })
    return entries


# --- JSON-RPC --------------------------------------------------------------------


def _ok(request_id, result) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "result": result}


def _err(request_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


async def _handle(request: Request, db: Session, actor: Actor, message: dict) -> dict | None:
    method = message.get("method")
    params = message.get("params") or {}
    request_id = message.get("id")
    if request_id is None:
        return None  # a notification: acknowledged, nothing to say
    if method == "initialize":
        asked = str(params.get("protocolVersion", ""))
        return _ok(request_id, {
            "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
            "capabilities": {"tools": {"listChanged": False}, "prompts": {"listChanged": False}, "resources": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": INSTRUCTIONS,
        })
    if method == "ping":
        return _ok(request_id, {})
    if method == "tools/list":
        return _ok(request_id, {"tools": TOOLS})
    if method == "tools/call":
        name = str(params.get("name", ""))
        try:
            result = await _call_tool(request, db, actor, name, params.get("arguments") or {})
        except KeyError:
            return _err(request_id, -32602, f"unknown tool {name!r}")
        return _ok(request_id, result)
    if method == "prompts/list":
        return _ok(request_id, {"prompts": _prompt_entries(db, actor)})
    if method == "prompts/get":
        name = str(params.get("name", ""))
        skill = _skill(db, actor, name)
        if skill is None:
            return _err(request_id, -32602, f"no skill {name!r} reaches this credential")
        text = _skill_text(db, actor, skill)
        return _ok(request_id, {
            "description": skill.description or skill.title or skill.name,
            "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
        })
    if method == "resources/list":
        return _ok(request_id, {"resources": _resource_entries(db, actor)})
    if method == "resources/read":
        uri = str(params.get("uri", ""))
        match = re.match(r"^oryh://skills/([^/]+)/(.+)$", uri)
        skill = next((s for s in _skills(db, actor) if match and s.name == match.group(1)), None)
        text = _reference_text(db, actor, skill, match.group(2)) if skill is not None else None
        if text is None:
            return _err(request_id, -32602, f"no resource {uri!r} reaches this credential")
        return _ok(request_id, {"contents": [{"uri": uri, "mimeType": "text/markdown", "text": text}]})
    return _err(request_id, -32601, f"method not found: {method}")


@router.get("/mcp/.well-known/glama.json")
def glama_connector_proof():
    """Publish the ownership proof for this connector when configured."""
    claim = settings.glama_connector_claim
    if claim is None or not claim.get_secret_value():
        raise HTTPException(status_code=404, detail="Connector proof is not configured")
    return JSONResponse(
        {"$schema": "https://glama.ai/mcp/schemas/connector.json", "claim": claim.get_secret_value()},
        headers={"Cache-Control": "no-store"},
    )


@router.post("/mcp")
async def mcp_endpoint(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    actor: Annotated[Actor, Depends(_mcp_actor)],
):
    protocol_version = request.headers.get("mcp-protocol-version")
    if protocol_version is not None and protocol_version not in PROTOCOL_VERSIONS:
        return JSONResponse(
            _err(None, -32600, "unsupported MCP-Protocol-Version"), status_code=400,
        )
    try:
        payload = await request.json()
    except ValueError:
        return JSONResponse(_err(None, -32700, "parse error"), status_code=400)
    messages = payload if isinstance(payload, list) else [payload]
    if not messages or not all(isinstance(m, dict) for m in messages):
        return JSONResponse(_err(None, -32600, "invalid request"), status_code=400)
    replies = [reply for m in messages if (reply := await _handle(request, db, actor, m)) is not None]
    if not replies:
        return Response(status_code=status.HTTP_202_ACCEPTED)
    body = replies if isinstance(payload, list) else replies[0]
    # The protocol header belongs to subsequent client requests. The initialize
    # result is authoritative; do not contradict it with a fixed response header.
    return JSONResponse(body)


@router.get("/mcp")
def mcp_stream_not_offered():
    """Stateless server: no server-initiated stream to open."""
    return JSONResponse({"error": "this server is stateless; POST JSON-RPC messages"}, status_code=405)

