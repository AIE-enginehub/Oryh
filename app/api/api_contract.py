"""One operation's contract, on demand.

A skill's `references/api-contract.md` lists every endpoint the skill may
call, and loading it whole to check one parameter crowds out the business
data the agent is working on. This route returns the contract of the one
operation the agent is unsure about, rendered by the same code from the same
OpenAPI document as the files, so it cannot say anything they do not
(public issue C3). The MCP tool `oryh_contract` is this route.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.common import envelope
from app.api.deps import Actor, get_actor
from app.schemas import APIModel, Envelope
from app.services.api_contract import PREFIX, _operations, find_operation, render_operation

router = APIRouter()


class ApiContractOperationRead(APIModel):
    method: str
    path: str
    markdown: str


ApiContractOperationEnvelope = Envelope[ApiContractOperationRead]


@lru_cache(maxsize=1)
def _contract() -> tuple[dict, dict]:
    from app.main import app

    spec = app.openapi()
    return spec, _operations(spec)


@router.get("/api-contract", response_model=ApiContractOperationEnvelope)
def get_api_contract_operation(
    _actor: Annotated[Actor, Depends(get_actor)],
    method: Annotated[Literal["GET", "POST", "PUT", "PATCH", "DELETE"], Query()],
    path: Annotated[str, Query(min_length=1, max_length=300, description="the operation's path, template or concrete, e.g. /sales-orders/{order_id}/submit")],
):
    """Return one operation's parameters and body fields, with type and
    required/optional, written out in full.

    Ungated, like the skill catalogue: it describes the API, not this
    workspace's data. A path no operation answers to is a 404."""
    spec, ops = _contract()
    found = find_operation(ops, method, path)
    if found is None:
        raise HTTPException(status_code=404, detail=f"no {method} {path} in the API contract")
    template, op = found
    return envelope({
        "method": method,
        "path": template[len(PREFIX):] if template.startswith(PREFIX) else template,
        "markdown": render_operation(spec, method, template, op),
    })
