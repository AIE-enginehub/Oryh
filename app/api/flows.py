"""Hosted flow driving: which entity types ORYH advances here, and what it did.

Two resources, both deliberately thin. `flow_subscriptions` records the terms of
a service — the platform writes them, the tenant reads them and holds one lever,
`enabled`. `flow_runs` is the envelope around the agent's work: when it ran, what
it found, what it moved. Neither carries routing rules; the tenant's workflow
definition still does, and the driver skill still reads it at use time.

The runner needs no credential beyond the hosted key P0 issued it: it reads its
subscriptions here, and signs its own run records with `flow_run.record`.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.common import ORDER_BY_DOC, PAGE_SIZE_DOC, envelope, get_scoped_or_404, list_rows, requested_pagination
from app.api.common import ListFilters, list_filters
from app.api.deps import Actor, attributed, get_actor, has_permission, require_permission
from app.db.session import get_db
from app.models import FlowRun, FlowSubscription
from app.schemas import (
    APIModel,
    Envelope,
    FlowRunStatus,
    FlowRunTrigger,
    FlowSubscriptionRead,
    ListEnvelope,
    RequestModel,
)
from pydantic import AliasChoices, Field
from typing import Any, Literal
from app.services.audit import record_audit
from app.services.flow_subscriptions import clear_park


# Request and response models of this router (docs/development/router-local-models.md).
FlowSubscriptionListEnvelope = ListEnvelope[FlowSubscriptionRead]


FlowSubscriptionEnvelope = Envelope[FlowSubscriptionRead]


class ReportDriverStateRequest(RequestModel):
    """The runner's own operational bookkeeping about one subscription.

    The threshold that decides when to give up is the runner's policy, not the
    record layer's, so the runner counts and reports rather than asking the
    server to count for it.
    """

    unmoved_runs: int = Field(ge=0)
    parked: bool = False
    parked_reason: str | None = Field(default=None, max_length=2000)


class TenantUpdateFlowSubscriptionRequest(RequestModel):
    """What a tenant may change about a service the platform runs for them:
    whether it runs at all, and "the cause is fixed, try again" when the runner
    has parked it. Everything else is the subscription's terms."""

    enabled: bool | None = None
    clear_park: bool = False


class FlowRunRead(APIModel):
    id: str
    tenant_id: str
    subscription_id: str | None = None
    entity_type: str
    trigger: FlowRunTrigger
    status: FlowRunStatus
    started_at: datetime
    finished_at: datetime | None = None
    queue_size: int | None = None
    items_advanced: int | None = None
    error: str | None = None
    detail: dict[str, Any] = Field(
        validation_alias=AliasChoices("detail", "detail_jsonb"),
        serialization_alias="detail",
    )
    recorded_by: str | None = None
    created_at: datetime


FlowRunListEnvelope = ListEnvelope[FlowRunRead]


FlowRunEnvelope = Envelope[FlowRunRead]


class OpenFlowRunRequest(RequestModel):
    entity_type: str = Field(max_length=100)
    subscription_id: str | None = None
    trigger: FlowRunTrigger = "cadence"
    started_at: datetime
    queue_size: int | None = Field(default=None, ge=0)
    detail: dict[str, Any] = Field(default_factory=dict)


class CloseFlowRunRequest(RequestModel):
    status: Literal["succeeded", "failed", "skipped"]
    finished_at: datetime
    items_advanced: int | None = Field(default=None, ge=0)
    error: str | None = Field(default=None, max_length=4000)
    detail: dict[str, Any] | None = None


router = APIRouter()


def subscription_or_404(db: Session, tenant_id: str, subscription_id: str) -> FlowSubscription:
    return get_scoped_or_404(db, FlowSubscription, tenant_id, subscription_id)


@router.get(
    "/flow-subscriptions",
    response_model=FlowSubscriptionListEnvelope,
    response_model_exclude_unset=True,
)
def list_flow_subscriptions(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    entity_type: str | None = None,
    enabled: bool | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(FlowSubscription, ranges=('created_at', 'parked_at'), equals=('api_key_id',)))] = None,
):
    """What the platform drives in this workspace — the tenant's own answer to
    "where has our routing been handed over", and the runner's answer to "what
    am I responsible for here". Operator plumbing on both readings — a member's
    agent routes by todos and never needs the machinery list."""
    if not (has_permission(actor, "keys.manage") or has_permission(actor, "flow_run.record")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="requires capability keys.manage or flow_run.record",
        )
    tenant_id = actor.tenant_id
    stmt = select(FlowSubscription).where(FlowSubscription.tenant_id == tenant_id)
    if enabled is not None:
        stmt = stmt.where(FlowSubscription.enabled.is_(enabled))
    return list_rows(
        db, stmt,
        filters={FlowSubscription.entity_type: entity_type},
        order_by=(FlowSubscription.entity_type,),
        render=lambda rows: subscription_reads_with_last_run(db, tenant_id, rows),
        pagination=requested_pagination(page, size),
        sort=order_by,
        extra=extra,
    )


def subscription_reads_with_last_run(
    db: Session, tenant_id: str, rows: list[FlowSubscription]
) -> list[dict]:
    """Attach when a runner was last heard from, in one extra query per page.

    Without it, `enabled` is the only signal a reader has — and `enabled` means
    "the tenant has not switched this off", which is not the same as "something
    is driving it". A stopped runner and a working one look identical through
    that field, which is the same confusion the run ledger exists to prevent.
    """
    if not rows:
        return []
    last_runs = dict(
        db.execute(
            select(FlowRun.subscription_id, func.max(FlowRun.started_at))
            .where(
                FlowRun.tenant_id == tenant_id,
                FlowRun.subscription_id.in_([row.id for row in rows]),
            )
            .group_by(FlowRun.subscription_id)
        ).all()
    )
    return [
        FlowSubscriptionRead.model_validate(row)
        .model_copy(update={"last_run_at": last_runs.get(row.id)})
        .model_dump(by_alias=True)
        for row in rows
    ]


@router.patch(
    "/flow-subscriptions/{subscription_id}",
    response_model=FlowSubscriptionEnvelope,
    response_model_exclude_unset=True,
)
def update_flow_subscription(
    subscription_id: str,
    payload: TenantUpdateFlowSubscriptionRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """The tenant's lever on a service someone else operates: on or off, and
    "try again" once a parked queue's cause has been dealt with.

    Terms — which skill drives, how often, what the queue query is — are the
    subscription's, and change through the platform. Switching off is immediate
    and needs no one's agreement; switching back on is allowed here because,
    unlike reviving a deactivated credential, it grants no access the tenant has
    not already got a live hosted key for."""
    require_permission(actor, "keys.manage")
    subscription = subscription_or_404(db, actor.tenant_id, subscription_id)
    toggled = payload.enabled is not None and subscription.enabled != payload.enabled
    # Un-parking is a deliberate gesture, never a side effect of an unrelated
    # edit: `clear_park` says it outright, and switching a parked subscription
    # back on has always meant the same thing ("I fixed it, try again"). Either
    # is enough; a rule that un-parked on any PATCH would silently resume spending.
    unparked = subscription.parked_at is not None and (
        payload.clear_park or (toggled and payload.enabled)
    )
    if not toggled and not unparked:
        return envelope(FlowSubscriptionRead.model_validate(subscription).model_dump(by_alias=True))
    detail = {"entity_type": subscription.entity_type}
    if unparked:
        detail["cleared_park"] = subscription.parked_reason
        clear_park(subscription)
    if toggled:
        subscription.enabled = payload.enabled
        action = "flow_subscription.enabled" if payload.enabled else "flow_subscription.disabled"
    else:
        action = "flow_subscription.unparked"
    record_audit(
        db,
        tenant_id=actor.tenant_id,
        action=action,
        entity_type="flow_subscription",
        entity_id=subscription.id,
        actor=actor.label,
        detail=detail,
    )
    db.commit()
    db.refresh(subscription)
    return envelope(FlowSubscriptionRead.model_validate(subscription).model_dump(by_alias=True))


@router.patch(
    "/flow-subscriptions/{subscription_id}/driver-state",
    response_model=FlowSubscriptionEnvelope,
    response_model_exclude_unset=True,
)
def report_driver_state(
    subscription_id: str,
    payload: ReportDriverStateRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """The runner writing down where it got to with this subscription.

    Separate from the tenant's PATCH because it is a different kind of fact: the
    tenant decides whether a service runs, the runner reports whether it is
    getting anywhere. Gated on `flow_run.record` — the same grant that lets it
    keep its own ledger — so no wider credential appears in the loop.
    """
    require_permission(actor, "flow_run.record")
    subscription = subscription_or_404(db, actor.tenant_id, subscription_id)
    subscription.unmoved_runs = payload.unmoved_runs
    was_parked = subscription.parked_at is not None
    if payload.parked and not was_parked:
        subscription.parked_at = datetime.now(timezone.utc)
        subscription.parked_reason = payload.parked_reason
        record_audit(
            db,
            tenant_id=actor.tenant_id,
            action="flow_subscription.parked",
            entity_type="flow_subscription",
            entity_id=subscription.id,
            actor=actor.label,
            detail={
                "entity_type": subscription.entity_type,
                "reason": payload.parked_reason,
                "unmoved_runs": payload.unmoved_runs,
            },
        )
    elif not payload.parked and was_parked:
        # The runner never clears its own stop: whatever made the queue stick is
        # still there until a person deals with it. Only the tenant's off→on or
        # an operator lifts it.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "a parked subscription is cleared by switching it off and on again, "
                "or by the platform — not by the runner"
            ),
        )
    db.commit()
    db.refresh(subscription)
    return envelope(FlowSubscriptionRead.model_validate(subscription).model_dump(by_alias=True))


@router.get("/flow-runs", response_model=FlowRunListEnvelope, response_model_exclude_unset=True)
def list_flow_runs(
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    entity_type: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    subscription_id: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(FlowRun, ranges=('created_at', 'finished_at', 'started_at'), equals=()))] = None,
):
    """Newest first: the last run is the question people actually ask.

    A run row carries the runner's own working — errors, retries, what it
    decided — which is operator telemetry, not workspace business data."""
    if not (has_permission(actor, "keys.manage") or has_permission(actor, "flow_run.record")):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="requires capability keys.manage or flow_run.record",
        )
    tenant_id = actor.tenant_id
    stmt = select(FlowRun).where(FlowRun.tenant_id == tenant_id)
    return list_rows(
        db, stmt,
        filters={
            FlowRun.entity_type: entity_type,
            FlowRun.status: status_filter,
            FlowRun.subscription_id: subscription_id,
        },
        order_by=(FlowRun.started_at.desc(),),
        read_model=FlowRunRead,
        pagination=requested_pagination(page, size),
        sort=order_by,
        extra=extra,
    )


@router.post(
    "/flow-runs",
    status_code=status.HTTP_201_CREATED,
    response_model=FlowRunEnvelope,
    response_model_exclude_unset=True,
)
def open_flow_run(
    payload: OpenFlowRunRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    """Opened before the agent starts, so a run that dies without ever reporting
    back still leaves a `running` row with a start time — the only shape in which
    "it hung" is visible at all."""
    require_permission(actor, "flow_run.record")
    if payload.subscription_id is not None:
        subscription_or_404(db, actor.tenant_id, payload.subscription_id)
    run = FlowRun(
        tenant_id=actor.tenant_id,
        subscription_id=payload.subscription_id,
        entity_type=payload.entity_type,
        trigger=payload.trigger,
        status="running",
        started_at=payload.started_at,
        queue_size=payload.queue_size,
        detail_jsonb=payload.detail,
        recorded_by=attributed(actor, None),
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return envelope(FlowRunRead.model_validate(run).model_dump(by_alias=True))


@router.patch(
    "/flow-runs/{run_id}",
    response_model=FlowRunEnvelope,
    response_model_exclude_unset=True,
)
def close_flow_run(
    run_id: str,
    payload: CloseFlowRunRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_permission(actor, "flow_run.record")
    run = get_scoped_or_404(db, FlowRun, actor.tenant_id, run_id)
    if run.status != "running":
        # Terminal is terminal: a late retry must not rewrite how a run ended,
        # and the ledger is worth less if the same run can report twice.
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"flow run already finished as {run.status!r}",
        )
    run.status = payload.status
    run.finished_at = payload.finished_at
    run.items_advanced = payload.items_advanced
    run.error = payload.error
    if payload.detail is not None:
        run.detail_jsonb = {**(run.detail_jsonb or {}), **payload.detail}
    db.commit()
    db.refresh(run)
    return envelope(FlowRunRead.model_validate(run).model_dump(by_alias=True))


