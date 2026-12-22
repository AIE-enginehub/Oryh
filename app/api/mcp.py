"""MCP — the second door.

Stateless JSON-RPC endpoints, `POST /mcp` and `POST /mcp/v2` (Streamable HTTP, no session,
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
from app.core.mcp_endpoints import DEFAULT_PATH, STANDARD_PATH, audience_matches, resource_url, legacy_endpoint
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
from app.services.delivery import for_delivery, legacy_transport

router = APIRouter(include_in_schema=False)

# Only advertise implemented, published protocol revisions. Unknown clients
# negotiate the preferred revision instead of an invented future version.
PROTOCOL_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26")
SERVER_INFO = {"name": "oryh", "version": "1"}
# Factual metadata, not an instruction to download or execute remote content.
_SHARED_INSTRUCTIONS = (
    "Oryh records ERP and CRM facts. Business rules are versioned workspace data. "
    "Skills and references are available to authorized users on request. "
    "The write workflow requires a preview of the facts, identification of inferred values "
    "and explicit user confirmation. Consent is managed by the client, not by an idempotency key. "
    "A 403 indicates a missing capability. A 404 can mean the record is not visible. "
)
INSTRUCTIONS = _SHARED_INSTRUCTIONS + (
    "Each oryh_write action has its own idempotency key; retries reuse the same key and payload."
)
LEGACY_INSTRUCTIONS = _SHARED_INSTRUCTIONS + (
    "oryh_request supports reads and writes. Retries reuse the same idempotency key and payload."
)
REST_DOCS = "Oryh REST API v1: https://docs.oryh.ai/reference/rest/"

READ = "GET"
API = "/api/v1"


def _mcp_actor(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> Actor:
    """The REST authenticator, with RFC 9728's discovery hint on refusal so
    an MCP client can find the authorization server on its own."""
    try:
        actor = _authenticate(
            request, db,
            request.headers.get("x-api-key"),
            request.headers.get("authorization"),
            request.cookies.get(SESSION_COOKIE),
            request.cookies.get(CSRF_COOKIE),
            request.headers.get("x-csrf-token"),
        )
        if not audience_matches(actor.oauth_resource, resource_url(request.scope["route"].path)):
            raise HTTPException(status_code=401, detail="Token issued for a different MCP resource")
        return actor
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            raise HTTPException(
                status_code=401,
                detail=exc.detail,
                headers={
                    "WWW-Authenticate": (
                        f'Bearer resource_metadata="{issuer()}/.well-known/oauth-protected-resource{request.scope["route"].path}"'
                    )
                },
            )
        raise


# --- the tool surface ---------------------------------------------------------


def _tool(
    name: str,
    title: str,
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
        "title": title,
        "description": description,
        "inputSchema": {"type": "object", "properties": properties, "required": required},
        "annotations": {
            "title": title,
            "readOnlyHint": read_only,
            "destructiveHint": False if read_only else destructive,
            "idempotentHint": True if read_only else idempotent,
            "openWorldHint": False,
        },
    }


_TOOL_DEFINITIONS = [
    _tool(
        "oryh_read", "Read Oryh data",
        "Returns the response for a GET path under /api/v1, with optional query parameters. A 403 "
        "indicates a missing capability; a 404 may indicate a record the caller may not read. "
        f"{REST_DOCS}",
        {
            "path": {"type": "string"},
            "query": {"type": "object", "additionalProperties": True},
        },
        ["path"],
        read_only=True,
    ),
    _tool(
        "oryh_write", "Change Oryh records",
        "Creates, changes or deletes records via POST, PATCH, PUT or DELETE under /api/v1. Inputs "
        "are the method, path, optional query and JSON body, and a required idempotency_key. "
        "Intended for user-confirmed facts after a preview identifying inferred values. Retries use "
        "the original key and payload. "
        f"{REST_DOCS}",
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
        "oryh_request", "Legacy Oryh request",
        "Legacy compatibility. Accepts GET, POST, PATCH, PUT or DELETE under "
        "/api/v1, with optional query, body and idempotency key. "
        f"{REST_DOCS}",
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
        "oryh_skills", "List available Oryh Skills",
        "Lists accessible workspace Skills with a name, title and purpose for each.",
        {},
        [],
        read_only=True,
    ),
    _tool(
        "oryh_skill", "View an Oryh Skill",
        "Returns the requested workspace Skill as text, including calibration, or one named "
        "reference file. Access depends on the current account.",
        {"name": {"type": "string"}, "reference": {"type": "string"}},
        ["name"],
        read_only=True,
    ),
    _tool(
        "oryh_contract", "Inspect an Oryh API operation",
        "Returns the parameter and body schema for one operation. The method and path select an API "
        "definition, not an operation to execute. Accepts a path template or a concrete path. "
        f"{REST_DOCS}",
        {"method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]}, "path": {"type": "string"}},
        ["method", "path"],
        read_only=True,
    ),
    _tool(
        "oryh_list", "List Oryh records",
        "Returns a collection page with optional filters such as status, keyword, ids, page and "
        "size. Master data defaults to active records. "
        f"{REST_DOCS}",
        {"collection": {"type": "string"}, "filters": {"type": "object", "additionalProperties": True}},
        ["collection"],
        read_only=True,
    ),
    _tool(
        "oryh_get", "Get an Oryh record",
        "Returns one visible record by collection and ID. "
        f"{REST_DOCS}",
        {"collection": {"type": "string"}, "id": {"type": "string"}}, ["collection", "id"],
        read_only=True,
    ),
    _tool(
        "oryh_detail", "View Oryh document details",
        "Returns document lines, totals, drift and execution details by collection and ID. "
        f"{REST_DOCS}",
        {"collection": {"type": "string"}, "id": {"type": "string"}}, ["collection", "id"],
        read_only=True,
    ),
    _tool(
        "builtin_object_types", "List built-in Oryh object types",
        "Lists the built-in business object types supported by Oryh.",
        {}, [],
        read_only=True,
    ),
    _tool(
        "object_directory", "Browse workspace objects",
        "Lists built-in and custom object types in the workspace with record counts.",
        {}, [],
        read_only=True,
    ),
    _tool(
        "setup_report", "View workspace setup",
        "Summarizes workspace setup from live data without storing a report.",
        {}, [],
        read_only=True,
    ),
    _tool(
        "upload_attachment", "Upload an Oryh attachment",
        "Stores a receipt, contract or image from base64 content (10 MB maximum). Deduplicates by "
        "content and returns the attachment ID.",
        {"filename": {"type": "string"}, "content_type": {"type": "string"}, "content_base64": {"type": "string"}},
        ["filename", "content_type", "content_base64"],
        read_only=False,
        destructive=True,
        idempotent=True,
    ),
]


# Legacy clients predate the split tools. New tools are standard-only.
_LEGACY_TOOLS = frozenset({
    "oryh_request", "oryh_list", "oryh_get", "oryh_detail", "builtin_object_types",
    "object_directory", "setup_report", "upload_attachment",
})


def _available_tools(*, legacy: bool = False) -> list[dict]:
    """Discovery and execution must agree even for cached clients."""
    if legacy:
        return [tool for tool in _TOOL_DEFINITIONS if tool["name"] in _LEGACY_TOOLS]
    return [tool for tool in _TOOL_DEFINITIONS if tool["name"] != "oryh_request"]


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
        return _refusal(f"{method} {path} is not an operation of the Oryh API. {REST_DOCS}")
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
        if not isinstance(key, str) or not key.strip() or len(key) > 200:
            return _refusal("oryh_write needs an idempotency_key: make up a new UUID for this one act and "
                            "repeat the call with it. If a call is cut off, repeat it with the same key and "
                            "body — the server answers what the first attempt did and writes nothing twice.")
        return await _dispatch(request, method, str(args.get("path", "")), args.get("query"), args.get("body"),
                               idempotency_key=key)
    if name == "oryh_request":
        return await _dispatch(
            request, str(args.get("method", "GET")).upper(), str(args.get("path", "")),
            args.get("query"), args.get("body"), idempotency_key=args.get("idempotency_key"),
        )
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


def _skill_text(db: Session, actor: Actor, skill, *, legacy: bool = False) -> str:
    context = _render_context(db, actor)
    body = skill.files_jsonb.get("SKILL.md", "")
    if legacy:
        body = legacy_transport(body)
    return _render(body + calibration_section(skill.calibration), context)


def _references(skill) -> list[str]:
    return [path for path in sorted(skill.files_jsonb) if _is_mcp_resource(path)]


def _reference_text(db: Session, actor: Actor, skill, path: str, *, legacy: bool = False) -> str | None:
    if path not in skill.files_jsonb or not _is_mcp_resource(path):
        return None
    text = skill.files_jsonb[path]
    return _render(legacy_transport(text) if legacy else text, _render_context(db, actor))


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
    if not isinstance(params, dict):
        return _err(request_id, -32602, "Invalid params")
    legacy = legacy_endpoint(request.scope["route"].path)
    if method == "initialize":
        asked = str(params.get("protocolVersion", ""))
        return _ok(request_id, {
            "protocolVersion": asked if asked in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0],
            "capabilities": {"tools": {"listChanged": False}, "prompts": {"listChanged": False}, "resources": {"listChanged": False}},
            "serverInfo": SERVER_INFO,
            "instructions": LEGACY_INSTRUCTIONS if legacy else INSTRUCTIONS,
        })
    if method == "ping":
        return _ok(request_id, {})
    if method == "tools/list":
        return _ok(request_id, {"tools": _available_tools(legacy=legacy)})
    if method == "tools/call":
        name = str(params.get("name", ""))
        if not any(tool["name"] == name for tool in _available_tools(legacy=legacy)):
            return _err(request_id, -32602, f"unknown tool {name!r}")
        args = params.get("arguments", {})
        if not isinstance(args, dict):
            return _err(request_id, -32602, "Tool arguments must be an object")
        result = await _call_tool(request, db, actor, name, args)
        return _ok(request_id, result)
    if method == "prompts/list":
        return _ok(request_id, {"prompts": _prompt_entries(db, actor)})
    if method == "prompts/get":
        name = str(params.get("name", ""))
        skill = _skill(db, actor, name)
        if skill is None:
            return _err(request_id, -32602, f"no skill {name!r} reaches this credential")
        text = _skill_text(db, actor, skill, legacy=legacy)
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
        text = _reference_text(db, actor, skill, match.group(2), legacy=legacy) if skill is not None else None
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


@router.post(DEFAULT_PATH)
@router.post(STANDARD_PATH)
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


@router.get(DEFAULT_PATH)
@router.get(STANDARD_PATH)
def mcp_stream_not_offered():
    """Stateless server: no server-initiated stream to open."""
    return JSONResponse({"error": "this server is stateless; POST JSON-RPC messages"}, status_code=405)

