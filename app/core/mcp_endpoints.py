"""MCP endpoint policy. Client names and HTTP headers never select a tool set."""

from app.core.config import settings
from app.core.request_context import resolved_base_url

DEFAULT_PATH = "/mcp"
STANDARD_PATH = "/mcp/v2"


class ResourceMismatch(ValueError):
    """The requested target differs from the resource authorized at sign-in."""


def legacy_endpoint(path: str) -> bool:
    return settings.mcp_legacy_request_enabled and path == DEFAULT_PATH


def resource_url(path: str) -> str:
    return resolved_base_url().rstrip("/") + path


def oauth_target(value: str | None) -> str | None:
    """An omitted resource or the original issuer means /mcp, never /mcp/v2."""
    base = resolved_base_url().rstrip("/")
    target = (value or base).rstrip("/")
    if target == base:
        target = base + DEFAULT_PATH
    if target in (base + DEFAULT_PATH, base + STANDARD_PATH) and len(target) <= 500:
        return target
    return None


def audience_matches(bound: str | None, requested: str) -> bool:
    # Pre-split OAuth grants have a path-only audience. Native keys have none.
    if bound == DEFAULT_PATH:
        return requested == resource_url(DEFAULT_PATH)
    return bound is None or bound == requested
