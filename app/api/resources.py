"""Bookable things, and the calendar that keeps two bookings off one of them.

Split out of `routes.py`: resources and resource bookings.

A separate module from `workspace.py` despite being another tenant-level list,
because the four helpers here are a scheduling model rather than CRUD:
`get_overlapping_bookings` is the whole point of the resource, and
`build_resource_availability` answers the question the console asks before it
offers a slot. Nothing else in the API has an interval to reason about.

Imports run one way: this module reads `app.api.common` and no other endpoint
module, and nothing in `app/api` reads this one. Only `app/main.py` mounts its
router.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Response, status
from sqlalchemy import String, cast, select
from sqlalchemy.orm import Session

from app.api.common import (
    commit_or_code_conflict,
    archive_row,
    envelope,
    get_scoped_or_404,
    get_tenant_id,
    require_master_data_manage,
)
from app.api.registry import KEYWORD, ORDER_BY, PAGE, SIZE, Filter, GetResource, ListResource, register
from app.api.deps import Actor, attributed, enforce_member_employee, get_actor, require_permission
from app.db.session import get_db
from app.models import (
    Employee,
    Resource,
    ResourceBooking,
)
from app.schemas import (
    APIModel,
    BookingMode,
    Envelope,
    ListEnvelope,
    RequestModel,
    ResourceBase,
    ResourceBookingBase,
    ResourceBookingStatus,
    ResourceStatus,
)
from pydantic import AliasChoices, BaseModel, Field, field_validator
from typing import Any
from app.services.audit import record_audit


# Request and response models of this router (docs/development/router-local-models.md).
class CreateResourceRequest(ResourceBase):
    resource_type: str = Field(max_length=100)
    name: str = Field(max_length=200)


class UpdateResourceRequest(ResourceBase):
    pass


class ResourceRead(APIModel):
    id: str
    resource_type: str
    name: str
    code: str | None = None
    location: str | None = None
    capacity: int | None = None
    booking_mode: BookingMode
    max_quantity: int | None = None
    status: ResourceStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None


ResourceListEnvelope = ListEnvelope[ResourceRead]


ResourceEnvelope = Envelope[ResourceRead]


class CreateResourceBookingRequest(ResourceBookingBase):
    resource_id: str
    booked_by_employee_id: str
    title: str = Field(max_length=200)
    start_at: datetime
    end_at: datetime


class UpdateResourceBookingRequest(RequestModel):
    booking_type: str | None = Field(default=None, max_length=100)
    title: str | None = Field(default=None, max_length=200)
    start_at: datetime | None = None
    end_at: datetime | None = None
    quantity: int | None = Field(default=None, ge=1)
    notes: str | None = Field(default=None, max_length=2000)
    source_text: str | None = Field(default=None, max_length=10000)
    metadata: dict[str, Any] | None = None

    @field_validator("end_at")
    @classmethod
    def validate_update_booking_period(cls, value: datetime | None, info):
        start = info.data.get("start_at")
        if value is not None and start is not None and value <= start:
            raise ValueError("end_at must be greater than start_at")
        return value


class DeleteResourceBookingRequest(RequestModel):
    cancelled_by: str | None = Field(default=None, max_length=100)
    cancel_reason: str | None = Field(default=None, max_length=2000)


class ResourceBookingRead(APIModel):
    id: str
    resource_id: str
    booked_by_employee_id: str
    booking_type: str | None = None
    title: str
    start_at: datetime
    end_at: datetime
    quantity: int
    status: ResourceBookingStatus
    source_text: str | None = None
    notes: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None
    cancelled_at: datetime | None = None
    cancelled_by: str | None = None
    cancel_reason: str | None = None


ResourceBookingListEnvelope = ListEnvelope[ResourceBookingRead]


class ResourceAvailabilityRead(BaseModel):
    resource_id: str
    start_at: datetime
    end_at: datetime
    booking_mode: BookingMode
    available: bool
    available_quantity: int | None = None
    conflicting_booking_ids: list[str] = Field(default_factory=list)


router = APIRouter()


# --- the scheduling model: overlap, validity, availability ------------------


def ensure_resource_active(resource: Resource) -> None:
    if resource.status != "active":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="resource is not available for booking")


def get_overlapping_bookings(
    db: Session,
    tenant_id: str,
    resource_id: str,
    start_at: datetime,
    end_at: datetime,
    exclude_booking_id: str | None = None,
) -> list[ResourceBooking]:
    stmt = select(ResourceBooking).where(
        ResourceBooking.tenant_id == tenant_id,
        ResourceBooking.resource_id == resource_id,
        ResourceBooking.status == "confirmed",
        ResourceBooking.cancelled_at.is_(None),
        ResourceBooking.start_at < end_at,
        ResourceBooking.end_at > start_at,
    )
    if exclude_booking_id:
        stmt = stmt.where(ResourceBooking.id != exclude_booking_id)
    return db.scalars(stmt.order_by(ResourceBooking.start_at.asc())).all()


def validate_resource_booking(
    db: Session,
    tenant_id: str,
    resource: Resource,
    start_at: datetime,
    end_at: datetime,
    quantity: int,
    exclude_booking_id: str | None = None,
) -> list[ResourceBooking]:
    overlaps = get_overlapping_bookings(
        db,
        tenant_id=tenant_id,
        resource_id=resource.id,
        start_at=start_at,
        end_at=end_at,
        exclude_booking_id=exclude_booking_id,
    )
    if resource.booking_mode == "exclusive":
        if overlaps:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="resource is already booked for that time")
        return overlaps

    max_quantity = resource.max_quantity or 1
    if peak_concurrent_quantity(overlaps, start_at, end_at) + quantity > max_quantity:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="resource quantity is unavailable for that time")
    return overlaps


def peak_concurrent_quantity(bookings, start_at: datetime, end_at: datetime) -> int:
    """The most of a shared resource in use at any one instant of
    [start_at, end_at): a sweep over the endpoints, releases before takes
    at the same instant. Summing every overlapping booking refused a
    09:00–11:00 request on a pool of two that had one booked 09:00–10:00
    and one 10:00–11:00, though no instant held more than one (review
    2026-10-10, R12)."""
    start_at, end_at = _aware(start_at), _aware(end_at)
    events: list[tuple[datetime, int, int]] = []
    for booking in bookings:
        take_at = max(_aware(booking.start_at), start_at)
        release_at = min(_aware(booking.end_at), end_at)
        if release_at <= take_at:
            continue
        events.append((take_at, 1, booking.quantity))
        events.append((release_at, 0, -booking.quantity))
    peak = held = 0
    for _, _, delta in sorted(events, key=lambda event: (event[0], event[1])):
        held += delta
        peak = max(peak, held)
    return peak


def _aware(value: datetime) -> datetime:
    """SQLite hands back naive UTC; the request carries an offset. Compare
    them on one footing."""
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def lock_resource(db: Session, tenant_id: str, resource_id: str) -> Resource:
    """The resource's row, held for the transaction: two bookings that both
    saw a free slot and both wrote are what the lock prevents (review
    2026-10-10, R11). SQLite ignores the clause; PostgreSQL serialises."""
    resource = get_scoped_or_404(db, Resource, tenant_id, resource_id)
    return db.scalar(
        select(Resource).where(Resource.id == resource.id).with_for_update().execution_options(populate_existing=True)
    )


def build_resource_availability(
    db: Session,
    tenant_id: str,
    resource: Resource,
    start_at: datetime,
    end_at: datetime,
    exclude_booking_id: str | None = None,
) -> ResourceAvailabilityRead:
    overlaps = get_overlapping_bookings(
        db,
        tenant_id=tenant_id,
        resource_id=resource.id,
        start_at=start_at,
        end_at=end_at,
        exclude_booking_id=exclude_booking_id,
    )
    if resource.booking_mode == "exclusive":
        available = len(overlaps) == 0
        available_quantity = 1 if available else 0
    else:
        max_quantity = resource.max_quantity or 1
        booked_quantity = peak_concurrent_quantity(overlaps, start_at, end_at)
        available_quantity = max(max_quantity - booked_quantity, 0)
        available = available_quantity > 0
    return ResourceAvailabilityRead(
        resource_id=resource.id,
        start_at=start_at,
        end_at=end_at,
        booking_mode=resource.booking_mode,
        available=available,
        available_quantity=available_quantity,
        conflicting_booking_ids=[item.id for item in overlaps],
    )


# --- resources: the bookable thing itself -----------------------------------


@router.post(
    "/resources",
    response_model=ResourceEnvelope,
    response_model_exclude_unset=True,
    status_code=status.HTTP_201_CREATED,
)
def create_resource(
    payload: CreateResourceRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_master_data_manage(actor)
    resource = Resource(
        tenant_id=actor.tenant_id,
        resource_type=payload.resource_type,
        name=payload.name,
        code=payload.code,
        location=payload.location,
        capacity=payload.capacity,
        booking_mode=payload.booking_mode,
        max_quantity=payload.max_quantity,
        status=payload.status,
        metadata_jsonb=payload.metadata,
    )
    db.add(resource)
    commit_or_code_conflict(db, resource)
    db.refresh(resource)
    return envelope(ResourceRead.model_validate(resource).model_dump(by_alias=True))


@router.patch("/resources/{resource_id}", response_model=ResourceEnvelope, response_model_exclude_unset=True)
def update_resource(
    resource_id: str,
    payload: UpdateResourceRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_master_data_manage(actor)
    resource = get_scoped_or_404(db, Resource, actor.tenant_id, resource_id)
    updates = payload.model_dump(exclude_unset=True)
    if "metadata" in updates:
        resource.metadata_jsonb = updates.pop("metadata")
    for field, value in updates.items():
        setattr(resource, field, value)
    commit_or_code_conflict(db, resource)
    db.refresh(resource)
    return envelope(ResourceRead.model_validate(resource).model_dump(by_alias=True))


@router.delete("/resources/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resource(
    resource_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    return archive_row(db, actor, Resource, resource_id)


@router.get("/resources/{resource_id}/availability")
def get_resource_availability(
    resource_id: str,
    start_at: datetime,
    end_at: datetime,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    if end_at <= start_at:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="end_at must be greater than start_at")
    resource = get_scoped_or_404(db, Resource, tenant_id, resource_id)
    data = build_resource_availability(db, tenant_id, resource, start_at, end_at)
    return envelope(data.model_dump())


# --- bookings: one interval on one resource ---------------------------------


@router.post("/resource-bookings", status_code=status.HTTP_201_CREATED)
def create_resource_booking(
    payload: CreateResourceBookingRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "booking.own")
    resource = lock_resource(db, tenant_id, payload.resource_id)
    ensure_resource_active(resource)
    get_scoped_or_404(db, Employee, tenant_id, payload.booked_by_employee_id)
    enforce_member_employee(actor, payload.booked_by_employee_id)
    validate_resource_booking(
        db,
        tenant_id=tenant_id,
        resource=resource,
        start_at=payload.start_at,
        end_at=payload.end_at,
        quantity=payload.quantity,
    )
    booking = ResourceBooking(
        tenant_id=tenant_id,
        resource_id=payload.resource_id,
        booked_by_employee_id=payload.booked_by_employee_id,
        booking_type=payload.booking_type,
        title=payload.title,
        start_at=payload.start_at,
        end_at=payload.end_at,
        quantity=payload.quantity,
        status=payload.status,
        source_text=payload.source_text,
        notes=payload.notes,
        metadata_jsonb=payload.metadata,
    )
    db.add(booking)
    db.flush()
    record_audit(
        db,
        tenant_id=tenant_id,
        action="booking.created",
        entity_type="resource_booking",
        entity_id=booking.id,
        actor=actor.label,
        detail={
            "employee_id": booking.booked_by_employee_id,
            "resource_id": booking.resource_id,
            "title": booking.title,
            "start_at": booking.start_at.isoformat(),
            "end_at": booking.end_at.isoformat(),
        },
    )
    db.commit()
    db.refresh(booking)
    return envelope(ResourceBookingRead.model_validate(booking).model_dump(by_alias=True))


@router.patch("/resource-bookings/{booking_id}")
def update_resource_booking(
    booking_id: str,
    payload: UpdateResourceBookingRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    booking = get_scoped_or_404(db, ResourceBooking, tenant_id, booking_id)
    require_permission(actor, "booking.own")
    if booking.status == "cancelled":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="cancelled booking cannot be changed")
    enforce_member_employee(actor, booking.booked_by_employee_id)
    resource = lock_resource(db, tenant_id, booking.resource_id)
    ensure_resource_active(resource)
    updates = payload.model_dump(exclude_unset=True)
    for field in ("start_at", "end_at", "quantity", "title"):
        if field in updates and updates[field] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=f"{field} cannot be cleared"
            )
    start_at = updates.get("start_at", booking.start_at)
    end_at = updates.get("end_at", booking.end_at)
    quantity = updates.get("quantity", booking.quantity)
    if _aware(end_at) <= _aware(start_at):
        # the request model can only compare the two when both are sent;
        # the merged booking is what must hold (review 2026-10-10, R13)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"end_at ({end_at.isoformat()}) must be after start_at ({start_at.isoformat()})",
        )
    validate_resource_booking(
        db,
        tenant_id=tenant_id,
        resource=resource,
        start_at=start_at,
        end_at=end_at,
        quantity=quantity,
        exclude_booking_id=booking.id,
    )
    if "metadata" in updates:
        booking.metadata_jsonb = updates.pop("metadata")
    for field, value in updates.items():
        setattr(booking, field, value)
    db.commit()
    db.refresh(booking)
    return envelope(ResourceBookingRead.model_validate(booking).model_dump(by_alias=True))


@router.delete("/resource-bookings/{booking_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resource_booking(
    booking_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    payload: DeleteResourceBookingRequest = Body(default=None),
):
    booking = get_scoped_or_404(db, ResourceBooking, actor.tenant_id, booking_id)
    require_permission(actor, "booking.own")
    if booking.status == "cancelled":
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    enforce_member_employee(actor, booking.booked_by_employee_id)
    booking.status = "cancelled"
    booking.cancelled_at = datetime.now(timezone.utc)
    booking.cancelled_by = attributed(actor, payload.cancelled_by if payload else None)
    booking.cancel_reason = payload.cancel_reason if payload else None
    record_audit(
        db,
        tenant_id=actor.tenant_id,
        action="booking.cancelled",
        entity_type="resource_booking",
        entity_id=booking.id,
        actor=actor.label,
        detail={
            "employee_id": booking.booked_by_employee_id,
            "resource_id": booking.resource_id,
            "title": booking.title,
            "reason": booking.cancel_reason,
        },
    )
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- reads declared as data (app/api/registry.py) ---------------------------

# `status` is the raw value here, as it always was: bookings and resources
# have no "active" default scope
register(
    router,
    ListResource(
        path="/resources", name="list_resources", model=Resource, read_model=ResourceRead, response_model=ResourceListEnvelope,
        params=(KEYWORD, "resource_type", "booking_mode", Filter("status"), PAGE, SIZE, ORDER_BY),
        order_by=(Resource.created_at.desc(), Resource.id.desc()),
        keyword_columns=(Resource.name,),
    ),
    GetResource(path="/resources/{resource_id}", name="get_resource", model=Resource, read_model=ResourceRead, response_model=ResourceEnvelope, id_param="resource_id"),
    ListResource(
        path="/resource-bookings", name="list_resource_bookings", model=ResourceBooking, read_model=ResourceBookingRead, response_model=ResourceBookingListEnvelope,
        params=("resource_id", "booked_by_employee_id", Filter("status"), KEYWORD, PAGE, SIZE, ORDER_BY),
        order_by=(ResourceBooking.start_at.asc(), ResourceBooking.created_at.asc(), ResourceBooking.id.asc()),
        keyword_columns=(
            cast(ResourceBooking.id, String), cast(ResourceBooking.resource_id, String),
            cast(ResourceBooking.booked_by_employee_id, String), ResourceBooking.title, ResourceBooking.booking_type,
            ResourceBooking.status, ResourceBooking.source_text, ResourceBooking.notes,
        ),
        ranges=("cancelled_at", "created_at", "end_at", "start_at"),
    ),
    GetResource(path="/resource-bookings/{booking_id}", name="get_resource_booking", model=ResourceBooking, read_model=ResourceBookingRead, response_model=None, id_param="booking_id"),
)
