"""The sales pipeline: leads and opportunities.

Both are personal documents under one approval-free grant — `crm.own` files
AND advances, the booking.own shape: qualification is the salesperson's own
judgment and a deal is won by the customer's signature, neither of which is
a review step. Reads are member-visible like every business document.

A LEAD is somebody who might become a customer, captured before anyone
decides they belong in master data. The one orchestration the server owns
is the conversion bridge (`POST /leads/{id}/convert`): it creates — or
names — the Customer this lead became, carries the lead's person into the
rolodex, optionally opens the Opportunity, and lands the lead in its
machine's `converted` state, anchored by ROLE so a tenant who renames the
state keeps the bridge. Everything else about working a lead — who to call,
when to give up, what counts as qualified — is the agent's judgment, and
the machine records the outcome.

An OPPORTUNITY is a deal being pursued. `expected_amount` is an estimate,
never a price fact — money lives in the quotations and orders the deal
produces. `closed_at` stamps when the machine enters the literal `won` or
`lost` (the shipment convention: renamed states move without stamping, and
the fact is PATCHed by whoever knows it)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response, status
from sqlalchemy import String, cast, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.line_math import derive_line_amount
from app.api.visibility import scoped
from app.api.parties import add_party, copy_parties, parties_of, party_customer_ids
from app.api.common import (
    ListFilters,
    list_filters,
    ORDER_BY_DOC,
    PAGE_SIZE_DOC,
    allocate_number,
    apply_status_change,
    commit_or_conflict,
    ensure_document_editable,
    envelope,
    get_active_document_or_404,
    get_scoped_or_404,
    get_tenant_id,
    list_rows,
    normalize_customer_context,
    requested_pagination,
    catalog_list_price,
    require_machine_state,
    rows_revision,
    save_rows,
)
from app.services.type_options import require_type_option
from app.api.family_routes import Verb, register_document_verbs
from app.api.registry import KEYWORD, ORDER_BY, PAGE, SIZE, ListResource, register
from app.api.deps import Actor, enforce_member_employee, get_actor, has_permission, require_permission
from app.db.session import get_db
from app.models import (
    Activity,
    Campaign,
    CampaignMember,
    CommunicationEvent,
    Contract,
    Customer,
    CustomerContact,
    CustomerProduct,
    Employee,
    Event,
    Geo,
    Lead,
    Opportunity,
    OpportunityContact,
    OpportunityItem,
    Product,
    ProductSku,
    Project,
    SalesOrder,
    SalesQuotation,
    SalesQuotationItem,
)
from app.schemas import (
    ActivityRead,
    APIModel,
    CampaignBase,
    CampaignRead,
    CommunicationEventRead,
    CustomerContactRead,
    CustomerRead,
    DocumentPartyDetailRead,
    Envelope,
    EventRead,
    LeadBase,
    LeadRead,
    ListEnvelope,
    OpportunityBase,
    OpportunityItemBase,
    OpportunityRead,
    partial_model,
    ProjectEnvelope,
    ProjectRead,
    RequestModel,
    SalesOrderRead,
    SalesQuotationItemRead,
    SalesQuotationRead,
    SavedLinesEnvelope,
    SaveOpportunityItemRow,
)
from datetime import date
from pydantic import AliasChoices, BaseModel, Field, model_validator
from typing import Any
from app.services.audit import record_audit
from app.services.state_machines import (
    get_builtin_machine,
    state_for_role,
    validate_status_filter,
)
from app.api.geo import customer_territory


# Request and response models of this router (docs/development/router-local-models.md).
class CreateCampaignRequest(CampaignBase):
    employee_id: str
    campaign_no: str | None = Field(default=None, max_length=64)


class UpdateCampaignRequest(partial_model("UpdateCampaignRequestFields", CampaignBase)):
    # campaign_no is the identity; the owner may change (marketing hands over)
    employee_id: str | None = None


CampaignListEnvelope = ListEnvelope[CampaignRead]


CampaignEnvelope = Envelope[CampaignRead]


class CampaignDetailRead(BaseModel):
    """The campaign and what it produced, read live from the leads and
    opportunities that name it — attribution is a count, never a stored
    number. `won_expected_amount` sums the won deals' ESTIMATES in the
    campaign's own currency; deals in any other currency are summed apart in
    `won_expected_other_currencies`, never added in. Real money lives in the
    orders and invoices those deals produced."""

    campaign: CampaignRead
    members_total: int
    members_by_status: dict[str, int]
    leads_total: int
    leads_converted: int
    opportunities_total: int
    opportunities_won: int
    won_expected_amount: float
    won_expected_other_currencies: dict[str, float] = Field(default_factory=dict)


CampaignDetailEnvelope = Envelope[CampaignDetailRead]


class CreateCampaignMemberRequest(RequestModel):
    campaign_id: str
    # exactly one party: a lead, or a customer (optionally one of its contacts)
    lead_id: str | None = None
    customer_id: str | None = None
    contact_id: str | None = None
    member_status: str | None = Field(default=None, max_length=50)
    responded_at: datetime | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    metadata_jsonb: dict[str, Any] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )

    @model_validator(mode="after")
    def _one_party(self) -> "CreateCampaignMemberRequest":
        if (self.lead_id is None) == (self.customer_id is None):
            raise ValueError("a member is a lead OR a customer — name exactly one")
        if self.contact_id is not None and self.customer_id is None:
            raise ValueError("contact_id names one of the customer's people — pass customer_id with it")
        return self


class UpdateCampaignMemberRequest(RequestModel):
    # the party is the row's identity; what moves is how they responded
    contact_id: str | None = None
    member_status: str | None = Field(default=None, max_length=50)
    responded_at: datetime | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    metadata_jsonb: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )


class CampaignMemberRead(APIModel):
    id: str
    campaign_id: str
    lead_id: str | None = None
    customer_id: str | None = None
    contact_id: str | None = None
    member_status: str
    responded_at: datetime | None = None
    remarks: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


CampaignMemberListEnvelope = ListEnvelope[CampaignMemberRead]


CampaignMemberEnvelope = Envelope[CampaignMemberRead]


class CreateOpportunityItemRequest(OpportunityItemBase):
    opportunity_id: str

    @model_validator(mode="after")
    def _names_a_product(self) -> "CreateOpportunityItemRequest":
        if self.product_id is None and not (self.product_name_snapshot or "").strip():
            raise ValueError("a line names a product — by id, or by name when the catalog has none")
        return self


class SaveOpportunityLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveOpportunityItemRow] = Field(max_length=200)


UpdateOpportunityItemRequest = partial_model("UpdateOpportunityItemRequest", OpportunityItemBase)


class OpportunityItemRead(APIModel):
    id: str
    opportunity_id: str
    line_no: int | None = None
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = None
    spec: str | None = None
    quantity: float
    unit: str | None = None
    unit_price: float | None = None
    amount: float | None = None
    notes: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


OpportunityItemListEnvelope = ListEnvelope[OpportunityItemRead]


OpportunityItemEnvelope = Envelope[OpportunityItemRead]


class CreateOpportunityContactRequest(RequestModel):
    opportunity_id: str
    contact_id: str
    role: str | None = Field(default=None, max_length=50)
    is_primary: bool = False
    remarks: str | None = Field(default=None, max_length=2000)
    metadata_jsonb: dict[str, Any] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )


class UpdateOpportunityContactRequest(RequestModel):
    role: str | None = Field(default=None, max_length=50)
    is_primary: bool | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    metadata_jsonb: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )


class OpportunityContactRead(APIModel):
    id: str
    opportunity_id: str
    contact_id: str
    role: str | None = None
    is_primary: bool
    remarks: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


OpportunityContactListEnvelope = ListEnvelope[OpportunityContactRead]


OpportunityContactEnvelope = Envelope[OpportunityContactRead]


class OpportunityContactDetailRead(OpportunityContactRead):
    # the person, so the deal's cast reads as names, not ids
    contact_name: str | None = None
    contact_title: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None


class ProjectFromOpportunityRequest(RequestModel):
    """The won-deal bridge's few choices; everything else — customer,
    parties, owner — comes from the deal."""

    project_name: str | None = Field(default=None, max_length=200)
    project_code: str | None = Field(default=None, max_length=64)
    owner_employee_id: str | None = None
    contract_id: str | None = None
    start_date: date | None = None
    end_date: date | None = None


class QuoteOpportunityRequest(RequestModel):
    """The quote bridge's few choices: the draft's title (the deal's by
    default), its dates and terms. Lines come from the opportunity's own
    items; prices from each line's `unit_price`, else the customer's
    agreement, else the catalog — and the response says which."""

    title: str | None = Field(default=None, max_length=200)
    quote_date: date | None = None
    valid_until: date | None = None
    payment_terms: str | None = Field(default=None, max_length=2000)
    delivery_terms: str | None = Field(default=None, max_length=2000)
    remarks: str | None = Field(default=None, max_length=2000)


class CreateLeadRequest(LeadBase):
    employee_id: str
    lead_no: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def _names_somebody(self) -> "CreateLeadRequest":
        if self.company_name is None and self.contact_name is None:
            raise ValueError(
                "a lead names SOMEBODY — a company or a person, at least one"
            )
        return self


class UpdateLeadRequest(partial_model("UpdateLeadRequestFields", LeadBase)):
    # employee_id is the owner and lead_no the identity — neither moves;
    # converted_customer_id is the bridge's write, never a field edit
    pass


class ConvertLeadRequest(RequestModel):
    """The conversion bridge's one decision: WHICH customer this lead became.
    Name an existing record, or omit both and the bridge creates one from
    the lead's own names. An opportunity is optional and rides the same
    transaction."""

    customer_id: str | None = None
    customer_name: str | None = Field(default=None, max_length=200)
    opportunity_title: str | None = Field(default=None, max_length=200)
    expected_amount: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    expected_close_date: date | None = None

    @model_validator(mode="after")
    def _one_customer_answer(self) -> "ConvertLeadRequest":
        if self.customer_id is not None and self.customer_name is not None:
            raise ValueError(
                "customer_id names an existing customer and customer_name asks "
                "to create one — pass one answer, not both"
            )
        return self


LeadListEnvelope = ListEnvelope[LeadRead]


LeadEnvelope = Envelope[LeadRead]


class CreateOpportunityRequest(OpportunityBase):
    employee_id: str
    title: str = Field(min_length=1, max_length=200)
    opportunity_no: str | None = Field(default=None, max_length=64)


class UpdateOpportunityRequest(partial_model("UpdateOpportunityRequestFields", OpportunityBase)):
    # employee_id and opportunity_no are identity; closed_at is the
    # transition's stamp, never a field edit
    title: str | None = Field(default=None, min_length=1, max_length=200)


OpportunityListEnvelope = ListEnvelope[OpportunityRead]


OpportunityEnvelope = Envelope[OpportunityRead]


class OpportunityDetailRead(BaseModel):
    """The deal with everything that hangs off it in one read: its lines,
    its cast (with names), the quotations and orders that name it — which
    is where its money actually is — and the record of contact (F-16)."""

    # what `POST …/save` takes as expected_revision (header + lines)
    revision: str | None = None
    opportunity: OpportunityRead
    items: list[OpportunityItemRead]
    contacts: list[OpportunityContactDetailRead]
    quotations: list[SalesQuotationRead]
    orders: list[SalesOrderRead]
    campaign: CampaignRead | None = None
    activities: list[ActivityRead] = Field(default_factory=list)
    events: list[EventRead] = Field(default_factory=list)
    communications: list[CommunicationEventRead] = Field(default_factory=list)
    # the deal's parties beyond its customer: end client, referrer, reseller…
    parties: list[DocumentPartyDetailRead] = Field(default_factory=list)


OpportunityDetailEnvelope = Envelope[OpportunityDetailRead]


router = APIRouter()


# --- leads ------------------------------------------------------------------


@router.get("/leads", response_model=LeadListEnvelope, response_model_exclude_unset=True)
def list_leads(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    employee_id: str | None = None,
    source: str | None = None,
    campaign_id: str | None = None,
    geo_id: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    include_deleted: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(Lead, ranges=('created_at',), equals=('converted_customer_id',)))] = None,
):
    validate_status_filter(db, tenant_id, "lead", status_filter)
    stmt = select(Lead).where(Lead.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(Lead.deleted_at.is_(None))
    return list_rows(
        db, stmt,
        filters={
            Lead.employee_id: employee_id,
            Lead.source: source,
            Lead.campaign_id: campaign_id,
            Lead.geo_id: geo_id,
            Lead.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(
            cast(Lead.id, String),
            Lead.lead_no,
            Lead.company_name,
            Lead.contact_name,
            Lead.phone,
            Lead.email,
            Lead.remarks,
        ),
        order_by=(Lead.created_at.desc(), Lead.id.desc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=LeadRead,
        extra=extra,
    )


@router.post("/leads", response_model=LeadEnvelope, response_model_exclude_unset=True,
             status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: CreateLeadRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "crm.own")
    get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    enforce_member_employee(actor, payload.employee_id)
    initial_status = require_machine_state(db, actor, Lead, payload.status)
    if payload.campaign_id:
        get_active_document_or_404(db, Campaign, tenant_id, payload.campaign_id)
    if payload.geo_id:
        get_scoped_or_404(db, Geo, tenant_id, payload.geo_id)
    referrer = payload.model_dump(exclude_unset=True)
    _referrer_fields(db, tenant_id, referrer)
    lead_no = payload.lead_no or allocate_number(db, Lead, tenant_id)
    lead = Lead(
        tenant_id=tenant_id,
        lead_no=lead_no,
        company_name=payload.company_name,
        contact_name=payload.contact_name,
        phone=payload.phone,
        wechat=payload.wechat,
        email=payload.email,
        source=payload.source,
        campaign_id=payload.campaign_id,
        geo_id=payload.geo_id,
        referrer_customer_id=referrer.get("referrer_customer_id"),
        referrer_contact_id=referrer.get("referrer_contact_id"),
        employee_id=payload.employee_id,
        status=initial_status,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(lead)
    commit_or_conflict(db, f"lead_no {lead_no!r} already exists")
    db.refresh(lead)
    return envelope(LeadRead.model_validate(lead).model_dump(by_alias=True))


@router.get("/leads/{lead_id}", response_model=LeadEnvelope, response_model_exclude_unset=True)
def get_lead(
    lead_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    lead = get_active_document_or_404(db, Lead, tenant_id, lead_id)
    return envelope(LeadRead.model_validate(lead).model_dump(by_alias=True))


@router.patch("/leads/{lead_id}", response_model=LeadEnvelope, response_model_exclude_unset=True)
def update_lead(
    lead_id: str,
    payload: UpdateLeadRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    require_permission(actor, "crm.own")
    lead = get_active_document_or_404(db, Lead, actor.tenant_id, lead_id)
    enforce_member_employee(actor, lead.employee_id)
    updates = payload.model_dump(exclude_unset=True)
    status_change = updates.pop("status", None)
    if updates:
        # field edits obey the machine's editable states; a status move does
        # not, so a disqualified lead can revive without its fields thawing
        ensure_document_editable(db, lead)
    if status_change is not None and status_change != lead.status:
        if status_change == state_for_role(
            get_builtin_machine(db, actor.tenant_id, "lead"), "lead", "converted"
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "a lead is converted through POST /leads/{lead_id}/convert — "
                    "the bridge records WHICH customer it became; a bare status "
                    "write would lose that"
                ),
            )
        apply_status_change(db, actor, lead, status_change)
        lead.status = status_change
    if updates.get("campaign_id"):
        get_active_document_or_404(db, Campaign, actor.tenant_id, updates["campaign_id"])
    if updates.get("geo_id"):
        get_scoped_or_404(db, Geo, actor.tenant_id, updates["geo_id"])
    _referrer_fields(db, actor.tenant_id, updates, current=lead)
    if "custom_fields" in updates:
        lead.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(lead, field, value)
    db.commit()
    db.refresh(lead)
    return envelope(LeadRead.model_validate(lead).model_dump(by_alias=True))


def _referrer_fields(db: Session, tenant_id: str, fields: dict, current: Lead | None = None) -> None:
    """Who introduced the lead: a customer on file, and a person who must be
    one of that customer's people."""
    if fields.get("referrer_customer_id"):
        get_scoped_or_404(db, Customer, tenant_id, fields["referrer_customer_id"])
    customer_id = fields.get("referrer_customer_id", current.referrer_customer_id if current else None)
    if fields.get("referrer_contact_id"):
        person = get_scoped_or_404(db, CustomerContact, tenant_id, fields["referrer_contact_id"])
        if customer_id is None:
            fields["referrer_customer_id"] = person.customer_id
        elif person.customer_id != customer_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="referrer_contact_id must be a person of referrer_customer_id")


register_document_verbs(router, Lead, path="/leads", id_param="lead_id", delete=Verb(), restore=Verb())


def _customer_for_conversion(db: Session, tenant_id: str, lead: Lead, payload: ConvertLeadRequest) -> tuple[Customer, CustomerContact | None]:
    """The customer the lead becomes: an existing one by id, or a new one
    named from the lead — with the person the lead named as its first
    rolodex entry, primary by virtue of being the only one (a brand-new
    customer, so the phone-dedup invariant cannot collide)."""
    if payload.customer_id is not None:
        customer = get_scoped_or_404(db, Customer, tenant_id, payload.customer_id)
        if not lead.contact_name:
            return customer, None
        # F-03: the lead's person joins the existing customer's rolodex too,
        # unless they are already in it (same phone, or same name with no phone)
        known = db.scalar(select(CustomerContact).where(
            CustomerContact.tenant_id == tenant_id, CustomerContact.customer_id == customer.id,
            (CustomerContact.phone == lead.phone) if lead.phone else (CustomerContact.name == lead.contact_name),
        ))
        if known is not None:
            return customer, known
        has_primary = db.scalar(select(CustomerContact.id).where(
            CustomerContact.tenant_id == tenant_id, CustomerContact.customer_id == customer.id,
            CustomerContact.is_primary.is_(True),
        )) is not None
        contact = CustomerContact(
            tenant_id=tenant_id, customer_id=customer.id, name=lead.contact_name,
            phone=lead.phone, wechat=lead.wechat, email=lead.email, is_primary=not has_primary,
        )
        db.add(contact)
        db.flush()
        return customer, contact
    customer = Customer(
        tenant_id=tenant_id,
        name=payload.customer_name or lead.company_name or lead.contact_name,
        customer_kind="company" if lead.company_name else None,
        phone=None if lead.contact_name else lead.phone,
        # the promotion carries where the lead is, who owns it, and the
        # territory that covers the place when exactly one does
        geo_id=lead.geo_id,
        territory_id=customer_territory(db, tenant_id, lead.geo_id, None),
        owner_employee_id=lead.employee_id,
    )
    db.add(customer)
    db.flush()
    if not lead.contact_name:
        return customer, None
    contact = CustomerContact(
        tenant_id=tenant_id,
        customer_id=customer.id,
        name=lead.contact_name,
        phone=lead.phone,
        wechat=lead.wechat,
        email=lead.email,
        is_primary=True,
    )
    db.add(contact)
    return customer, contact


@router.post("/leads/{lead_id}/convert", response_model_exclude_unset=True)
def convert_lead(
    lead_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    payload: ConvertLeadRequest = Body(default=None),
):
    """The one orchestration the server owns: lead → customer (+rolodex
    entry) [+opportunity], one transaction. It exists because the agent
    holding `crm.own` does not hold `master_data.manage` — promotion into
    master data is the conversion's whole meaning, so the bridge carries
    that single write rather than handing the salesperson the catalog."""
    payload = payload or ConvertLeadRequest()
    tenant_id = actor.tenant_id
    require_permission(actor, "crm.own")
    lead = get_active_document_or_404(db, Lead, tenant_id, lead_id)
    enforce_member_employee(actor, lead.employee_id)
    if lead.converted_customer_id is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"already converted — this lead became customer "
                f"{lead.converted_customer_id}"
            ),
        )
    machine = get_builtin_machine(db, tenant_id, "lead")
    converted_state = state_for_role(machine, "lead", "converted")
    # no pre-check of the transition: apply_status_change below validates it,
    # and nothing here commits before that gate fires

    customer, contact = _customer_for_conversion(db, tenant_id, lead, payload)

    opportunity = None
    if payload.opportunity_title is not None:
        opportunity = Opportunity(
            tenant_id=tenant_id,
            opportunity_no=allocate_number(db, Opportunity, tenant_id),
            title=payload.opportunity_title,
            customer_id=customer.id,
            customer_name_snapshot=customer.name,
            lead_id=lead.id,
            campaign_id=lead.campaign_id,
            source=lead.source,
            employee_id=lead.employee_id,
            expected_amount=payload.expected_amount,
            expected_close_date=payload.expected_close_date,
            status=get_builtin_machine(db, tenant_id, "opportunity")["initial"],
        )
        db.add(opportunity)
        db.flush()
        # who brought the lead is a party to the deal it became
        if lead.referrer_customer_id and lead.referrer_customer_id != customer.id:
            add_party(db, tenant_id, "opportunity", opportunity.id, customer_id=lead.referrer_customer_id,
                      party_role="referrer", contact_id=lead.referrer_contact_id)
        elif lead.referrer_customer_id and lead.referrer_customer_id == customer.id:
            # the customer introduced themselves to us — a fact, recorded as
            # the deal's referrer party under the same customer
            add_party(db, tenant_id, "opportunity", opportunity.id, customer_id=customer.id,
                      party_role="referrer", contact_id=lead.referrer_contact_id)

    apply_status_change(db, actor, lead, converted_state)
    lead.status = converted_state
    lead.converted_customer_id = customer.id
    # F-15: what was said, scheduled and mailed while this was a lead is the
    # customer's history from now on — and the deal's, when one was opened.
    # The lead keeps its own link; the customer and deal gain theirs.
    for model in (Activity, Event, CommunicationEvent):
        for row in db.scalars(select(model).where(model.tenant_id == tenant_id, model.lead_id == lead.id)):
            if row.customer_id is None:
                row.customer_id = customer.id
            if opportunity is not None and row.opportunity_id is None:
                row.opportunity_id = opportunity.id
            if contact is not None and getattr(row, "contact_id", None) is None and hasattr(row, "contact_id"):
                row.contact_id = contact.id
    db.commit()
    db.refresh(lead)
    data = {
        "lead": LeadRead.model_validate(lead).model_dump(by_alias=True),
        "customer": CustomerRead.model_validate(customer).model_dump(by_alias=True),
    }
    if contact is not None:
        data["contact"] = CustomerContactRead.model_validate(contact).model_dump(by_alias=True)
    if opportunity is not None:
        data["opportunity"] = OpportunityRead.model_validate(opportunity).model_dump(by_alias=True)
    return envelope(data)


# --- opportunities ----------------------------------------------------------


@router.get("/opportunities", response_model=OpportunityListEnvelope,
            response_model_exclude_unset=True)
def list_opportunities(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    employee_id: str | None = None,
    customer_id: str | None = None,
    lead_id: str | None = None,
    campaign_id: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    include_deleted: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(Opportunity, ranges=('closed_at', 'created_at', 'expected_close_date'), equals=('currency', 'source')))] = None,
):
    validate_status_filter(db, tenant_id, "opportunity", status_filter)
    stmt = select(Opportunity).where(Opportunity.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(Opportunity.deleted_at.is_(None))
    return list_rows(
        db, stmt,
        filters={
            Opportunity.employee_id: employee_id,
            Opportunity.customer_id: customer_id,
            Opportunity.lead_id: lead_id,
            Opportunity.campaign_id: campaign_id,
            Opportunity.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(
            cast(Opportunity.id, String),
            Opportunity.opportunity_no,
            Opportunity.title,
            Opportunity.customer_name_snapshot,
            Opportunity.remarks,
        ),
        order_by=(Opportunity.created_at.desc(), Opportunity.id.desc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=OpportunityRead,
        extra=extra,
    )


@router.post("/opportunities", response_model=OpportunityEnvelope,
             response_model_exclude_unset=True, status_code=status.HTTP_201_CREATED)
def create_opportunity(
    payload: CreateOpportunityRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "crm.own")
    get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    enforce_member_employee(actor, payload.employee_id)
    initial_status = require_machine_state(db, actor, Opportunity, payload.status)
    customer_id, snapshot = normalize_customer_context(
        db, tenant_id, payload.customer_id, payload.customer_name_snapshot
    )
    if payload.lead_id:
        get_scoped_or_404(db, Lead, tenant_id, payload.lead_id)
    if payload.campaign_id:
        get_active_document_or_404(db, Campaign, tenant_id, payload.campaign_id)
    if payload.lost_reason:
        require_type_option(db, tenant_id, "opportunity_lost_reason", payload.lost_reason)
    opportunity_no = payload.opportunity_no or allocate_number(db, Opportunity, tenant_id)
    opportunity = Opportunity(
        tenant_id=tenant_id,
        opportunity_no=opportunity_no,
        title=payload.title,
        customer_id=customer_id,
        customer_name_snapshot=snapshot,
        lead_id=payload.lead_id,
        campaign_id=payload.campaign_id,
        probability=payload.probability,
        lost_reason=payload.lost_reason,
        competitor=payload.competitor,
        source=payload.source,
        employee_id=payload.employee_id,
        expected_amount=payload.expected_amount,
        currency=payload.currency,
        expected_close_date=payload.expected_close_date,
        status=initial_status,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(opportunity)
    commit_or_conflict(db, f"opportunity_no {opportunity_no!r} already exists")
    db.refresh(opportunity)
    return envelope(OpportunityRead.model_validate(opportunity).model_dump(by_alias=True))


@router.get("/opportunities/{opportunity_id}", response_model=OpportunityEnvelope,
            response_model_exclude_unset=True)
def get_opportunity(
    opportunity_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    opportunity = get_active_document_or_404(db, Opportunity, tenant_id, opportunity_id)
    return envelope(OpportunityRead.model_validate(opportunity).model_dump(by_alias=True))


@router.patch("/opportunities/{opportunity_id}", response_model=OpportunityEnvelope,
              response_model_exclude_unset=True)
def update_opportunity(
    opportunity_id: str,
    payload: UpdateOpportunityRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    require_permission(actor, "crm.own")
    opportunity = get_active_document_or_404(db, Opportunity, tenant_id, opportunity_id)
    enforce_member_employee(actor, opportunity.employee_id)
    updates = payload.model_dump(exclude_unset=True)
    status_change = updates.pop("status", None)
    if updates:
        ensure_document_editable(db, opportunity)
    if "customer_id" in updates or "customer_name_snapshot" in updates:
        customer_id, snapshot = normalize_customer_context(
            db, tenant_id,
            updates.pop("customer_id", opportunity.customer_id),
            updates.pop("customer_name_snapshot", opportunity.customer_name_snapshot),
        )
        if customer_id != opportunity.customer_id:
            _ensure_cast_belongs(db, tenant_id, opportunity, customer_id)
        opportunity.customer_id = customer_id
        opportunity.customer_name_snapshot = snapshot
    if "lead_id" in updates and updates["lead_id"] is not None:
        get_scoped_or_404(db, Lead, tenant_id, updates["lead_id"])
    if status_change is not None and status_change != opportunity.status:
        apply_status_change(db, actor, opportunity, status_change)
        opportunity.status = status_change
        # lifecycle timestamps are facts of the transition; literal names
        # only, the shipment convention — renamed states move without
        # stamping and the fact is PATCHed by whoever knows it
        if status_change in ("won", "lost") and opportunity.closed_at is None:
            opportunity.closed_at = datetime.now(timezone.utc)
    if updates.get("campaign_id"):
        get_active_document_or_404(db, Campaign, actor.tenant_id, updates["campaign_id"])
    if updates.get("lost_reason"):
        require_type_option(db, tenant_id, "opportunity_lost_reason", updates["lost_reason"])
    if "custom_fields" in updates:
        opportunity.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(opportunity, field, value)
    db.commit()
    db.refresh(opportunity)
    return envelope(OpportunityRead.model_validate(opportunity).model_dump(by_alias=True))


register_document_verbs(
    router, Opportunity, path="/opportunities", id_param="opportunity_id", singular="opportunity",
    delete=Verb(), restore=Verb(),
)


# --- campaigns ----------------------------------------------------------------


def _campaign_write(actor: Actor) -> None:
    require_permission(actor, "campaign.manage")


@router.get("/campaigns", response_model=CampaignListEnvelope, response_model_exclude_unset=True)
def list_campaigns(
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
    employee_id: str | None = None,
    campaign_type: str | None = None,
    parent_campaign_id: str | None = None,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    include_deleted: bool = False,
    keyword: str | None = None,
    page: Annotated[int | None, Query(ge=1)] = None,
    size: Annotated[int | None, Query(ge=1, description=PAGE_SIZE_DOC)] = None,
    order_by: Annotated[str | None, Query(description=ORDER_BY_DOC)] = None,
    extra: Annotated[ListFilters, Depends(list_filters(Campaign, ranges=('created_at', 'end_date', 'start_date'), equals=('currency',)))] = None,
):
    validate_status_filter(db, tenant_id, "campaign", status_filter)
    stmt = select(Campaign).where(Campaign.tenant_id == tenant_id)
    if not include_deleted:
        stmt = stmt.where(Campaign.deleted_at.is_(None))
    return list_rows(
        db, stmt,
        filters={
            Campaign.employee_id: employee_id,
            Campaign.campaign_type: campaign_type,
            Campaign.parent_campaign_id: parent_campaign_id,
            Campaign.status: status_filter,
        },
        keyword=keyword,
        keyword_columns=(
            cast(Campaign.id, String),
            Campaign.campaign_no,
            Campaign.name,
            Campaign.description,
            Campaign.remarks,
        ),
        order_by=(Campaign.start_date.desc().nulls_last(), Campaign.created_at.desc(), Campaign.id.desc()),
        pagination=requested_pagination(page, size),
        sort=order_by,
        read_model=CampaignRead,
        extra=extra,
    )


def _campaign_fields(db: Session, tenant_id: str, payload, *, current: Campaign | None = None) -> None:
    """The checks a create and an update share: the type is one of the
    tenant's, the parent exists and is not the campaign itself, the dates
    are in order."""
    fields = payload.model_dump(exclude_unset=True)
    if fields.get("campaign_type"):
        require_type_option(db, tenant_id, "campaign_type", fields["campaign_type"])
    if fields.get("parent_campaign_id"):
        parent = get_active_document_or_404(db, Campaign, tenant_id, fields["parent_campaign_id"])
        # walk up from the new parent: reaching this campaign is a loop at
        # any depth, not only the direct self-reference (sales review
        # 2026-10-26, finding 5)
        seen: set[str] = set()
        while parent is not None and parent.id not in seen:
            if current is not None and parent.id == current.id:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                    detail="a campaign cannot be its own parent, directly or through its children")
            seen.add(parent.id)
            parent = db.get(Campaign, parent.parent_campaign_id) if parent.parent_campaign_id else None
    start = fields.get("start_date", current.start_date if current else None)
    end = fields.get("end_date", current.end_date if current else None)
    if start and end and end < start:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="end_date is before start_date")


@router.post("/campaigns", response_model=CampaignEnvelope, response_model_exclude_unset=True,
             status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CreateCampaignRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    _campaign_write(actor)
    get_scoped_or_404(db, Employee, tenant_id, payload.employee_id)
    _campaign_fields(db, tenant_id, payload)
    initial_status = require_machine_state(db, actor, Campaign, payload.status)
    campaign_no = payload.campaign_no or allocate_number(db, Campaign, tenant_id)
    campaign = Campaign(
        tenant_id=tenant_id,
        campaign_no=campaign_no,
        name=payload.name,
        campaign_type=payload.campaign_type,
        parent_campaign_id=payload.parent_campaign_id,
        employee_id=payload.employee_id,
        start_date=payload.start_date,
        end_date=payload.end_date,
        budget=payload.budget,
        actual_cost=payload.actual_cost,
        expected_revenue=payload.expected_revenue,
        currency=payload.currency,
        status=initial_status,
        description=payload.description,
        remarks=payload.remarks,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(campaign)
    db.flush()
    record_audit(
        db,
        tenant_id=tenant_id,
        action="campaign.created",
        entity_type="campaign",
        entity_id=campaign.id,
        actor=actor.label,
        detail={"campaign_no": campaign.campaign_no, "name": campaign.name,
                "campaign_type": campaign.campaign_type, "employee_id": campaign.employee_id},
    )
    commit_or_conflict(db, f"campaign_no {campaign_no!r} already exists")
    db.refresh(campaign)
    return envelope(CampaignRead.model_validate(campaign).model_dump(by_alias=True))


@router.get("/campaigns/{campaign_id}", response_model=CampaignEnvelope, response_model_exclude_unset=True)
def get_campaign(
    campaign_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    campaign = get_active_document_or_404(db, Campaign, tenant_id, campaign_id)
    return envelope(CampaignRead.model_validate(campaign).model_dump(by_alias=True))


@router.get("/campaigns/{campaign_id}/detail", response_model=CampaignDetailEnvelope,
            response_model_exclude_unset=True)
def get_campaign_detail(
    campaign_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    """What the campaign produced, counted live: members by status, the
    leads that name it and how many converted, the deals that name it and
    how many were won. `won_expected_amount` is the sum of the won deals'
    estimates — an indication, not revenue; revenue is in the orders."""
    campaign = get_active_document_or_404(db, Campaign, tenant_id, campaign_id)
    by_status = {
        row[0]: int(row[1])
        for row in db.execute(
            select(CampaignMember.member_status, func.count())
            .where(CampaignMember.tenant_id == tenant_id, CampaignMember.campaign_id == campaign.id)
            .group_by(CampaignMember.member_status)
        )
    }
    # what the campaign earned, counted over the leads and deals this
    # reader may see — the same rule the lists apply
    live_leads = scoped(db, select(Lead).where(
        Lead.tenant_id == tenant_id, Lead.campaign_id == campaign.id, Lead.deleted_at.is_(None)
    ), Lead)
    leads_total = db.scalar(select(func.count()).select_from(live_leads.subquery())) or 0
    leads_converted = db.scalar(
        select(func.count()).select_from(
            live_leads.where(Lead.converted_customer_id.is_not(None)).subquery()
        )
    ) or 0
    live_deals = scoped(db, select(Opportunity).where(
        Opportunity.tenant_id == tenant_id, Opportunity.campaign_id == campaign.id,
        Opportunity.deleted_at.is_(None),
    ), Opportunity)
    deals_total = db.scalar(select(func.count()).select_from(live_deals.subquery())) or 0
    # the tenant's name for won, by role
    won_state = state_for_role(get_builtin_machine(db, tenant_id, "opportunity"), "opportunity", "won")
    won = live_deals.where(Opportunity.status == won_state).subquery()
    deals_won = db.scalar(select(func.count()).select_from(won)) or 0
    # one total per currency, never one sum across them (sales review
    # 2026-10-26, finding 4)
    won_by_currency = {
        (currency or campaign.currency): float(amount or 0)
        for currency, amount in db.execute(
            select(won.c.currency, func.coalesce(func.sum(won.c.expected_amount), 0)).group_by(won.c.currency)
        )
    }
    won_amount = won_by_currency.pop(campaign.currency, 0.0)
    detail = CampaignDetailRead(
        campaign=CampaignRead.model_validate(campaign),
        members_total=sum(by_status.values()),
        members_by_status=by_status,
        leads_total=int(leads_total),
        leads_converted=int(leads_converted),
        opportunities_total=int(deals_total),
        opportunities_won=int(deals_won),
        won_expected_amount=float(won_amount),
        won_expected_other_currencies={currency: round(amount, 2) for currency, amount in sorted(won_by_currency.items())},
    )
    return envelope(detail.model_dump(by_alias=True))


@router.patch("/campaigns/{campaign_id}", response_model=CampaignEnvelope, response_model_exclude_unset=True)
def update_campaign(
    campaign_id: str,
    payload: UpdateCampaignRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    _campaign_write(actor)
    campaign = get_active_document_or_404(db, Campaign, tenant_id, campaign_id)
    updates = payload.model_dump(exclude_unset=True)
    status_change = updates.pop("status", None)
    if updates:
        ensure_document_editable(db, campaign)
        _campaign_fields(db, tenant_id, payload, current=campaign)
        if updates.get("employee_id"):
            get_scoped_or_404(db, Employee, tenant_id, updates["employee_id"])
    if status_change is not None and status_change != campaign.status:
        apply_status_change(db, actor, campaign, status_change)
        campaign.status = status_change
    if "custom_fields" in updates:
        campaign.custom_fields_jsonb = updates.pop("custom_fields")
    for field, value in updates.items():
        setattr(campaign, field, value)
    db.commit()
    db.refresh(campaign)
    return envelope(CampaignRead.model_validate(campaign).model_dump(by_alias=True))


register_document_verbs(router, Campaign, path="/campaigns", id_param="campaign_id", delete=Verb(), restore=Verb())


# --- campaign members --------------------------------------------------------


def _member_write(db: Session, actor: Actor, *, lead_id: str | None) -> None:
    """Marketing curates the list; a salesperson may also put THEIR OWN lead
    on a campaign (they are the one who knows where it came from)."""
    if has_permission(actor, "campaign.manage"):
        return
    if lead_id and has_permission(actor, "crm.own"):
        lead = get_active_document_or_404(db, Lead, actor.tenant_id, lead_id)
        enforce_member_employee(actor, lead.employee_id)
        return
    require_permission(actor, "campaign.manage")


@router.post("/campaign-members", response_model=CampaignMemberEnvelope,
             response_model_exclude_unset=True, status_code=status.HTTP_201_CREATED)
def create_campaign_member(
    payload: CreateCampaignMemberRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    _member_write(db, actor, lead_id=payload.lead_id)
    get_active_document_or_404(db, Campaign, tenant_id, payload.campaign_id)
    if payload.lead_id:
        get_active_document_or_404(db, Lead, tenant_id, payload.lead_id)
    if payload.customer_id:
        get_scoped_or_404(db, Customer, tenant_id, payload.customer_id)
    if payload.contact_id:
        contact = get_scoped_or_404(db, CustomerContact, tenant_id, payload.contact_id)
        if contact.customer_id != payload.customer_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="contact_id belongs to a different customer")
    if payload.member_status:
        require_type_option(db, tenant_id, "campaign_member_status", payload.member_status)
    member = CampaignMember(
        tenant_id=tenant_id,
        campaign_id=payload.campaign_id,
        lead_id=payload.lead_id,
        customer_id=payload.customer_id,
        contact_id=payload.contact_id,
        member_status=payload.member_status or "targeted",
        responded_at=payload.responded_at,
        remarks=payload.remarks,
        metadata_jsonb=payload.metadata_jsonb,
    )
    db.add(member)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="this party is already a member of the campaign")
    record_audit(
        db,
        tenant_id=tenant_id,
        action="campaign.member_added",
        entity_type="campaign",
        entity_id=member.campaign_id,
        actor=actor.label,
        detail={"member_id": member.id, "lead_id": member.lead_id, "customer_id": member.customer_id,
                "contact_id": member.contact_id, "member_status": member.member_status},
    )
    commit_or_conflict(db, "this party is already a member of the campaign")
    db.refresh(member)
    return envelope(CampaignMemberRead.model_validate(member).model_dump(by_alias=True))


@router.get("/campaign-members/{member_id}", response_model=CampaignMemberEnvelope,
            response_model_exclude_unset=True)
def get_campaign_member(
    member_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    member = get_scoped_or_404(db, CampaignMember, tenant_id, member_id)
    return envelope(CampaignMemberRead.model_validate(member).model_dump(by_alias=True))


@router.patch("/campaign-members/{member_id}", response_model=CampaignMemberEnvelope,
              response_model_exclude_unset=True)
def update_campaign_member(
    member_id: str,
    payload: UpdateCampaignMemberRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    member = get_scoped_or_404(db, CampaignMember, tenant_id, member_id)
    _member_write(db, actor, lead_id=member.lead_id)
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("member_status"):
        require_type_option(db, tenant_id, "campaign_member_status", updates["member_status"])
    if updates.get("contact_id"):
        if not member.customer_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="a lead member has no customer contacts")
        contact = get_scoped_or_404(db, CustomerContact, tenant_id, updates["contact_id"])
        if contact.customer_id != member.customer_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="contact_id belongs to a different customer")
    for field, value in updates.items():
        setattr(member, field, value)
    record_audit(
        db,
        tenant_id=tenant_id,
        action="campaign.member_updated",
        entity_type="campaign",
        entity_id=member.campaign_id,
        actor=actor.label,
        detail={"member_id": member.id, **{k: v for k, v in updates.items() if k != "metadata_jsonb"}},
    )
    commit_or_conflict(db, "this party is already a member of the campaign")
    db.refresh(member)
    return envelope(CampaignMemberRead.model_validate(member).model_dump(by_alias=True))


@router.delete("/campaign-members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_campaign_member(
    member_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    member = get_scoped_or_404(db, CampaignMember, actor.tenant_id, member_id)
    _member_write(db, actor, lead_id=member.lead_id)
    record_audit(
        db,
        tenant_id=actor.tenant_id,
        action="campaign.member_removed",
        entity_type="campaign",
        entity_id=member.campaign_id,
        actor=actor.label,
        detail={"member_id": member.id, "lead_id": member.lead_id, "customer_id": member.customer_id,
                "contact_id": member.contact_id},
    )
    db.delete(member)
    db.commit()


# --- opportunity lines, cast, detail, and the quote bridge -----------------


def _own_opportunity(db: Session, actor: Actor, opportunity_id: str, *, editable: bool = True) -> Opportunity:
    """A deal's lines and cast are the deal's owner's to write, while the
    deal is still editable — the same rule the deal's own fields obey."""
    require_permission(actor, "crm.own")
    opportunity = get_active_document_or_404(db, Opportunity, actor.tenant_id, opportunity_id)
    enforce_member_employee(actor, opportunity.employee_id)
    if editable:
        ensure_document_editable(db, opportunity)
    return opportunity


def _line_product(db: Session, tenant_id: str, product_id: str | None, sku_id: str | None) -> None:
    if product_id:
        get_scoped_or_404(db, Product, tenant_id, product_id)
    if sku_id:
        sku = get_scoped_or_404(db, ProductSku, tenant_id, sku_id)
        if product_id and sku.product_id != product_id:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                                detail="sku_id belongs to a different product")


def build_opportunity_item(db: Session, tenant_id: str, opportunity: Opportunity, payload) -> OpportunityItem:
    """One validated deal line — the standalone POST and the whole-deal save
    build through this."""
    _line_product(db, tenant_id, payload.product_id, payload.sku_id)
    name_snapshot = payload.product_name_snapshot
    if payload.product_id and not name_snapshot:
        name_snapshot = db.get(Product, payload.product_id).name
    if not (payload.product_id or (name_snapshot or "").strip()):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="a line names a product — by id, or by name when the catalog has none")
    item = OpportunityItem(
        tenant_id=tenant_id,
        opportunity_id=opportunity.id,
        line_no=payload.line_no,
        product_id=payload.product_id,
        sku_id=payload.sku_id,
        product_name_snapshot=name_snapshot,
        spec=payload.spec,
        quantity=payload.quantity,
        unit=payload.unit,
        unit_price=payload.unit_price,
        amount=derive_line_amount(payload.quantity, payload.unit_price, payload.amount),
        notes=payload.notes,
        custom_fields_jsonb=payload.custom_fields,
    )
    db.add(item)
    return item


def apply_opportunity_item_updates(db: Session, tenant_id: str, item: OpportunityItem, updates: dict) -> None:
    """The rules a changed deal line goes through — PATCH and save alike."""
    updates = dict(updates)
    stated = set(updates)
    _line_product(db, tenant_id, updates.get("product_id", item.product_id), updates.get("sku_id", item.sku_id))
    if "custom_fields" in updates:
        item.custom_fields_jsonb = updates.pop("custom_fields")
    for field_name, value in updates.items():
        setattr(item, field_name, value)
    if "product_id" in stated and item.product_id and "product_name_snapshot" not in stated:
        item.product_name_snapshot = db.get(Product, item.product_id).name
        if "sku_id" not in stated and item.sku_id:
            sku = db.get(ProductSku, item.sku_id)
            if sku is None or sku.product_id != item.product_id:
                item.sku_id = None
    if not (item.product_id or (item.product_name_snapshot or "").strip()):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="a line names a product — by id, or by name when the catalog has none")
    if stated & {"quantity", "unit_price", "amount"}:
        item.amount = derive_line_amount(item.quantity, item.unit_price, updates.get("amount"))


OPPORTUNITY_ROWS = (OpportunityItem, "opportunity_id", OpportunityItemRead)


@router.post("/opportunity-items", response_model=OpportunityItemEnvelope,
             response_model_exclude_unset=True, status_code=status.HTTP_201_CREATED)
def create_opportunity_item(
    payload: CreateOpportunityItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    opportunity = _own_opportunity(db, actor, payload.opportunity_id)
    item = build_opportunity_item(db, tenant_id, opportunity, payload)
    record_audit(db, tenant_id=tenant_id, action="opportunity.item_added", entity_type="opportunity",
                 entity_id=opportunity.id, actor=actor.label,
                 detail={"opportunity_no": opportunity.opportunity_no, "product_id": payload.product_id,
                         "quantity": payload.quantity})
    db.commit()
    db.refresh(item)
    return envelope(OpportunityItemRead.model_validate(item).model_dump(by_alias=True))


@router.post("/opportunities/{opportunity_id}/save", response_model=SavedLinesEnvelope, response_model_exclude_unset=True)
def save_opportunity_lines(
    opportunity_id: str,
    payload: SaveOpportunityLinesRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    validate_only: bool = False,
):
    """What the deal is for — its lines — restated in one act by the deal's
    owner, as a diff under the detail's `revision`."""
    tenant_id = actor.tenant_id
    opportunity = _own_opportunity(db, actor, opportunity_id)

    def audit(line_id: str, verb: str, changed: dict | None) -> None:
        action = {"line_added": "item_added", "line_changed": "item_changed", "line_removed": "item_removed"}[verb]
        record_audit(db, tenant_id=tenant_id, action=f"opportunity.{action}", entity_type="opportunity",
                     entity_id=opportunity.id, actor=actor.label,
                     detail={"opportunity_no": opportunity.opportunity_no, "item_id": line_id,
                             **({"fields": sorted(changed)} if changed else {})})

    return save_rows(
        db, actor, document=opportunity, parent_model=Opportunity, header_read=OpportunityRead, spec=OPPORTUNITY_ROWS,
        payload=payload, build=lambda row: build_opportunity_item(db, tenant_id, opportunity, row),
        update=lambda item, changed: apply_opportunity_item_updates(db, tenant_id, item, changed),
        remove=db.delete, new_model=OpportunityItemBase, update_model=UpdateOpportunityItemRequest, validate_only=validate_only, audit=audit,
    )


@router.get("/opportunity-items/{item_id}", response_model=OpportunityItemEnvelope, response_model_exclude_unset=True)
def get_opportunity_item(
    item_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    item = get_scoped_or_404(db, OpportunityItem, tenant_id, item_id)
    return envelope(OpportunityItemRead.model_validate(item).model_dump(by_alias=True))


@router.patch("/opportunity-items/{item_id}", response_model=OpportunityItemEnvelope, response_model_exclude_unset=True)
def update_opportunity_item(
    item_id: str,
    payload: UpdateOpportunityItemRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    item = get_scoped_or_404(db, OpportunityItem, tenant_id, item_id)
    opportunity = _own_opportunity(db, actor, item.opportunity_id)
    updates = payload.model_dump(exclude_unset=True)
    apply_opportunity_item_updates(db, tenant_id, item, updates)
    record_audit(db, tenant_id=tenant_id, action="opportunity.item_changed", entity_type="opportunity",
                 entity_id=opportunity.id, actor=actor.label,
                 detail={"opportunity_no": opportunity.opportunity_no, "item_id": item.id, "fields": sorted(updates)})
    db.commit()
    db.refresh(item)
    return envelope(OpportunityItemRead.model_validate(item).model_dump(by_alias=True))


@router.delete("/opportunity-items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_opportunity_item(
    item_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    item = get_scoped_or_404(db, OpportunityItem, actor.tenant_id, item_id)
    opportunity = _own_opportunity(db, actor, item.opportunity_id)
    record_audit(db, tenant_id=actor.tenant_id, action="opportunity.item_removed", entity_type="opportunity",
                 entity_id=opportunity.id, actor=actor.label,
                 detail={"opportunity_no": opportunity.opportunity_no, "item_id": item.id})
    db.delete(item)
    db.commit()


def _contact_of_deal(db: Session, tenant_id: str, opportunity: Opportunity, contact_id: str) -> CustomerContact:
    """A person on the deal's cast belongs to one of its parties: the
    customer, or any party filed on it (the end client's buyer, the
    referrer) — plan 2026-10-14."""
    contact = get_scoped_or_404(db, CustomerContact, tenant_id, contact_id)
    allowed = party_customer_ids(db, tenant_id, "opportunity", opportunity.id)
    if opportunity.customer_id:
        allowed.add(opportunity.customer_id)
    if allowed and contact.customer_id not in allowed:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="that person belongs to a customer that is not a party to this deal — file the party first")
    return contact


def _ensure_cast_belongs(db: Session, tenant_id: str, opportunity: Opportunity, customer_id: str | None) -> None:
    """A deal's people belong to its parties — the rule `_contact_of_deal`
    holds when someone is added, held again when the customer changes:
    otherwise the old customer's buyer stays on the deal, and the next
    quotation goes to the new customer addressed to them (sales review
    2026-10-26, finding 3)."""
    allowed = party_customer_ids(db, tenant_id, "opportunity", opportunity.id)
    if customer_id:
        allowed.add(customer_id)
    if not allowed:
        return
    strays = db.scalars(
        select(CustomerContact.name)
        .join(OpportunityContact, OpportunityContact.contact_id == CustomerContact.id)
        .where(OpportunityContact.tenant_id == tenant_id, OpportunityContact.opportunity_id == opportunity.id,
               CustomerContact.customer_id.not_in(allowed))
    ).all()
    if strays:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"{', '.join(sorted(strays))} belong to a customer that would no longer be a party to this deal — "
                "take them off the deal (DELETE /opportunity-contacts/{id}) or file their customer as a party first"
            ),
        )


def _demote_other_primaries(db: Session, tenant_id: str, opportunity_id: str, keep: str | None) -> None:
    for row in db.scalars(select(OpportunityContact).where(
        OpportunityContact.tenant_id == tenant_id,
        OpportunityContact.opportunity_id == opportunity_id,
        OpportunityContact.is_primary.is_(True),
    )):
        if row.id != keep:
            row.is_primary = False


@router.post("/opportunity-contacts", response_model=OpportunityContactEnvelope,
             response_model_exclude_unset=True, status_code=status.HTTP_201_CREATED)
def create_opportunity_contact(
    payload: CreateOpportunityContactRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    # the cast may change after the lines freeze: who decides is a fact
    # about the customer, not about the deal's content
    opportunity = _own_opportunity(db, actor, payload.opportunity_id, editable=False)
    _contact_of_deal(db, tenant_id, opportunity, payload.contact_id)
    if payload.role:
        require_type_option(db, tenant_id, "opportunity_contact_role", payload.role)
    row = OpportunityContact(
        tenant_id=tenant_id,
        opportunity_id=opportunity.id,
        contact_id=payload.contact_id,
        role=payload.role,
        is_primary=payload.is_primary,
        remarks=payload.remarks,
        metadata_jsonb=payload.metadata_jsonb,
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="that person is already on this deal")
    if payload.is_primary:
        _demote_other_primaries(db, tenant_id, opportunity.id, keep=row.id)
    record_audit(db, tenant_id=tenant_id, action="opportunity.contact_added", entity_type="opportunity",
                 entity_id=opportunity.id, actor=actor.label,
                 detail={"opportunity_no": opportunity.opportunity_no, "contact_id": payload.contact_id, "role": payload.role})
    commit_or_conflict(db, "that person is already on this deal")
    db.refresh(row)
    return envelope(OpportunityContactRead.model_validate(row).model_dump(by_alias=True))


@router.get("/opportunity-contacts/{row_id}", response_model=OpportunityContactEnvelope, response_model_exclude_unset=True)
def get_opportunity_contact(
    row_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    row = get_scoped_or_404(db, OpportunityContact, tenant_id, row_id)
    return envelope(OpportunityContactRead.model_validate(row).model_dump(by_alias=True))


@router.patch("/opportunity-contacts/{row_id}", response_model=OpportunityContactEnvelope, response_model_exclude_unset=True)
def update_opportunity_contact(
    row_id: str,
    payload: UpdateOpportunityContactRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    tenant_id = actor.tenant_id
    row = get_scoped_or_404(db, OpportunityContact, tenant_id, row_id)
    opportunity = _own_opportunity(db, actor, row.opportunity_id, editable=False)
    updates = payload.model_dump(exclude_unset=True)
    if updates.get("role"):
        require_type_option(db, tenant_id, "opportunity_contact_role", updates["role"])
    for field, value in updates.items():
        setattr(row, field, value)
    if updates.get("is_primary"):
        _demote_other_primaries(db, tenant_id, opportunity.id, keep=row.id)
    record_audit(db, tenant_id=tenant_id, action="opportunity.contact_changed", entity_type="opportunity",
                 entity_id=opportunity.id, actor=actor.label,
                 detail={"opportunity_no": opportunity.opportunity_no, "contact_id": row.contact_id, "fields": sorted(updates)})
    db.commit()
    db.refresh(row)
    return envelope(OpportunityContactRead.model_validate(row).model_dump(by_alias=True))


@router.delete("/opportunity-contacts/{row_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_opportunity_contact(
    row_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
):
    row = get_scoped_or_404(db, OpportunityContact, actor.tenant_id, row_id)
    opportunity = _own_opportunity(db, actor, row.opportunity_id, editable=False)
    record_audit(db, tenant_id=actor.tenant_id, action="opportunity.contact_removed", entity_type="opportunity",
                 entity_id=opportunity.id, actor=actor.label,
                 detail={"opportunity_no": opportunity.opportunity_no, "contact_id": row.contact_id})
    db.delete(row)
    db.commit()


@router.get("/opportunities/{opportunity_id}/detail", response_model=OpportunityDetailEnvelope,
            response_model_exclude_unset=True)
def get_opportunity_detail(
    opportunity_id: str,
    tenant_id: Annotated[str, Depends(get_tenant_id)],
    db: Annotated[Session, Depends(get_db)],
):
    """The deal and everything hanging off it in one read: lines, cast with
    names, the quotations and orders that name it, its campaign."""
    opportunity = get_active_document_or_404(db, Opportunity, tenant_id, opportunity_id)
    items = db.scalars(
        select(OpportunityItem).where(OpportunityItem.tenant_id == tenant_id, OpportunityItem.opportunity_id == opportunity.id)
        .order_by(OpportunityItem.line_no.asc().nulls_last(), OpportunityItem.created_at.asc())
    ).all()
    cast_rows = db.execute(
        select(OpportunityContact, CustomerContact)
        .join(CustomerContact, CustomerContact.id == OpportunityContact.contact_id)
        .where(OpportunityContact.tenant_id == tenant_id, OpportunityContact.opportunity_id == opportunity.id)
        .order_by(OpportunityContact.is_primary.desc(), OpportunityContact.created_at.asc())
    ).all()
    contacts = [
        OpportunityContactDetailRead(
            **OpportunityContactRead.model_validate(row).model_dump(),
            contact_name=person.name, contact_title=person.title,
            contact_phone=person.phone, contact_email=person.email,
        )
        for row, person in cast_rows
    ]
    # the deal's paperwork and contact record, as far as this reader may see
    # them — the same rule the lists apply
    quotations = db.scalars(
        scoped(db, select(SalesQuotation).where(SalesQuotation.tenant_id == tenant_id, SalesQuotation.opportunity_id == opportunity.id,
                                                SalesQuotation.deleted_at.is_(None)), SalesQuotation)
        .order_by(SalesQuotation.created_at.desc())
    ).all()
    orders = db.scalars(
        scoped(db, select(SalesOrder).where(SalesOrder.tenant_id == tenant_id, SalesOrder.opportunity_id == opportunity.id,
                                            SalesOrder.deleted_at.is_(None)), SalesOrder)
        .order_by(SalesOrder.created_at.desc())
    ).all()
    campaign = db.get(Campaign, opportunity.campaign_id) if opportunity.campaign_id else None
    activities = db.scalars(scoped(db, select(Activity).where(Activity.tenant_id == tenant_id, Activity.opportunity_id == opportunity.id,
                                                              Activity.deleted_at.is_(None)), Activity).order_by(Activity.occurred_at.desc()).limit(10)).all()
    events = db.scalars(scoped(db, select(Event).where(Event.tenant_id == tenant_id, Event.opportunity_id == opportunity.id,
                                                       Event.deleted_at.is_(None)), Event).order_by(Event.starts_at.desc()).limit(10)).all()
    communications = db.scalars(scoped(db, select(CommunicationEvent).where(
        CommunicationEvent.tenant_id == tenant_id, CommunicationEvent.opportunity_id == opportunity.id,
        CommunicationEvent.deleted_at.is_(None)), CommunicationEvent).order_by(CommunicationEvent.occurred_at.desc()).limit(10)).all()
    detail = OpportunityDetailRead(
        revision=rows_revision(db, opportunity, OpportunityRead, {"items": OPPORTUNITY_ROWS}),
        opportunity=OpportunityRead.model_validate(opportunity),
        items=[OpportunityItemRead.model_validate(i) for i in items],
        contacts=contacts,
        quotations=[SalesQuotationRead.model_validate(q) for q in quotations],
        orders=[SalesOrderRead.model_validate(o) for o in orders],
        campaign=CampaignRead.model_validate(campaign) if campaign is not None else None,
        activities=[ActivityRead.model_validate(a) for a in activities],
        events=[EventRead.model_validate(e) for e in events],
        communications=[CommunicationEventRead.model_validate(c) for c in communications],
        parties=parties_of(db, tenant_id, "opportunity", opportunity.id, opportunity.customer_id),
    )
    return envelope(detail.model_dump(by_alias=True))


@router.post("/opportunities/{opportunity_id}/project", response_model=ProjectEnvelope, response_model_exclude_unset=True)
def project_from_opportunity(
    opportunity_id: str,
    response: Response,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    payload: ProjectFromOpportunityRequest = Body(default=None),
):
    """The won-deal bridge: one project from the deal — its customer, its
    parties, its owner — in one transaction, once. A second call returns the
    project the first made (200); a deal not yet won is refused (409). Needs
    the deal (`crm.own`, the owner's) and `project.manage`, because a project
    is a project like any other (plan 2026-10-14)."""
    payload = payload or ProjectFromOpportunityRequest()
    tenant_id = actor.tenant_id
    require_permission(actor, "project.manage")
    opportunity = _own_opportunity(db, actor, opportunity_id, editable=False)
    # two calls for one deal serialise here, and the second finds the first's
    # project; SQLite ignores the clause, the unique index still holds
    db.execute(select(Opportunity.id).where(Opportunity.id == opportunity.id).with_for_update())
    existing = db.scalar(select(Project).where(Project.tenant_id == tenant_id, Project.opportunity_id == opportunity.id))
    if existing is not None:
        return envelope(ProjectRead.model_validate(existing).model_dump(by_alias=True))
    fields = payload.model_dump(exclude_unset=True)
    if fields.get("owner_employee_id"):
        get_scoped_or_404(db, Employee, tenant_id, fields["owner_employee_id"])
    contract_id = fields.get("contract_id")
    if contract_id:
        get_scoped_or_404(db, Contract, tenant_id, contract_id)
    else:
        contract_id = db.scalar(select(Contract.id).where(
            Contract.tenant_id == tenant_id, Contract.opportunity_id == opportunity.id, Contract.deleted_at.is_(None),
        ).order_by(Contract.created_at.desc()).limit(1))
    customer = db.get(Customer, opportunity.customer_id) if opportunity.customer_id else None
    project = Project(
        tenant_id=tenant_id,
        project_code=fields.get("project_code"),
        project_name=fields.get("project_name") or opportunity.title,
        client=customer.name if customer is not None else opportunity.customer_name_snapshot,
        customer_id=opportunity.customer_id,
        opportunity_id=opportunity.id,
        contract_id=contract_id,
        owner_employee_id=fields.get("owner_employee_id") or opportunity.employee_id,
        start_date=fields.get("start_date"),
        end_date=fields.get("end_date"),
    )
    db.add(project)
    db.flush()
    copied = copy_parties(db, tenant_id, "opportunity", opportunity.id, "project", project.id)
    record_audit(db, tenant_id=tenant_id, action="opportunity.project_opened", entity_type="opportunity",
                 entity_id=opportunity.id, actor=actor.label,
                 detail={"opportunity_no": opportunity.opportunity_no, "project_id": project.id, "parties": copied})
    commit_or_conflict(db, "a project for this deal was opened concurrently; read it back")
    db.refresh(project)
    response.status_code = status.HTTP_201_CREATED
    return envelope(ProjectRead.model_validate(project).model_dump(by_alias=True))


def _agreed_price(db: Session, tenant_id: str, customer_id: str | None, product_id: str | None,
                  currency: str) -> float | None:
    """The customer's agreed price for the product, in the deal's currency.
    An agreement in another currency answers nothing: 45 CNY quoted as 45 USD
    is a price nobody agreed to (sales review 2026-10-26, finding 1)."""
    if not (customer_id and product_id):
        return None
    row = db.scalar(select(CustomerProduct).where(
        CustomerProduct.tenant_id == tenant_id, CustomerProduct.customer_id == customer_id,
        CustomerProduct.product_id == product_id, CustomerProduct.status == "active",
    ))
    if row is None or row.agreed_price is None or (row.currency or "").upper() != currency.upper():
        return None
    return float(row.agreed_price)


@router.post("/opportunities/{opportunity_id}/quote", response_model_exclude_unset=True,
             status_code=status.HTTP_201_CREATED)
def quote_opportunity(
    opportunity_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    db: Annotated[Session, Depends(get_db)],
    payload: QuoteOpportunityRequest = Body(default=None),
):
    """The one orchestration between the pipeline and the quotation: a draft
    quotation from the deal's own lines, carrying a price the line stated and
    otherwise left unpriced, with the customer's agreed price and the catalog
    price reported beside it, and the deal's primary contact on it. The deal's
    stage stays the salesperson's. Needs the quoting grant as well as the
    deal: the draft is a quotation like any other."""
    payload = payload or QuoteOpportunityRequest()
    tenant_id = actor.tenant_id
    require_permission(actor, "quotation.submit_own")
    opportunity = _own_opportunity(db, actor, opportunity_id, editable=False)
    items = db.scalars(
        select(OpportunityItem).where(OpportunityItem.tenant_id == tenant_id, OpportunityItem.opportunity_id == opportunity.id)
        .order_by(OpportunityItem.line_no.asc().nulls_last(), OpportunityItem.created_at.asc())
    ).all()
    if not items:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                            detail="the opportunity has no lines to quote — add opportunity items first")
    primary = db.scalar(
        select(CustomerContact).join(OpportunityContact, OpportunityContact.contact_id == CustomerContact.id)
        .where(OpportunityContact.tenant_id == tenant_id, OpportunityContact.opportunity_id == opportunity.id)
        .order_by(OpportunityContact.is_primary.desc(), OpportunityContact.created_at.asc()).limit(1)
    )
    quotation_machine = get_builtin_machine(db, tenant_id, "sales_quotation")
    quotation = SalesQuotation(
        tenant_id=tenant_id,
        quote_number=allocate_number(db, SalesQuotation, tenant_id),
        revision_no=1,
        opportunity_id=opportunity.id,
        employee_id=opportunity.employee_id,
        customer_id=opportunity.customer_id,
        customer_name_snapshot=opportunity.customer_name_snapshot,
        contact_name=primary.name if primary else None,
        contact_phone=primary.phone if primary else None,
        contact_email=primary.email if primary else None,
        title=payload.title or opportunity.title,
        quote_date=payload.quote_date,
        valid_until=payload.valid_until,
        currency=opportunity.currency,
        payment_terms=payload.payment_terms,
        delivery_terms=payload.delivery_terms,
        status=quotation_machine["initial"],
        remarks=payload.remarks,
    )
    db.add(quotation)
    db.flush()
    lines, facts = [], []
    for index, item in enumerate(items, start=1):
        # both in the deal's currency or not at all — the catalog's own guard
        # (E-20) was there, but this bridge never passed the currency to it
        list_price = (catalog_list_price(db, tenant_id, item.product_id, item.sku_id, currency=opportunity.currency)
                      if (item.product_id or item.sku_id) else None)
        agreed = _agreed_price(db, tenant_id, opportunity.customer_id, item.product_id, opportunity.currency)
        # a price the deal stated is copied; otherwise which price applies is
        # the workspace's rule, so the line stays unpriced with the candidates
        # reported beside it
        unit_price = float(item.unit_price) if item.unit_price is not None else None
        basis = "opportunity_line" if unit_price is not None else "unpriced"
        line = SalesQuotationItem(
            tenant_id=tenant_id,
            quotation_id=quotation.id,
            line_no=item.line_no or index,
            product_id=item.product_id,
            sku_id=item.sku_id,
            # a cataloged product is quoted under its catalog name; the free-text
            # snapshot serves only a line the catalog does not have
            product_name_snapshot=(
                db.get(Product, item.product_id).name if item.product_id else item.product_name_snapshot
            ),
            spec=item.spec,
            quantity=item.quantity,
            unit=item.unit,
            list_price_snapshot=list_price,
            unit_price=unit_price,
            amount=derive_line_amount(item.quantity, unit_price, None),
            # F-29: a deal line's notes are internal ("price not negotiated"); the quotation
            # line is what the customer reads — it starts clean
        )
        db.add(line)
        lines.append(line)
        facts.append({"price_basis": basis, "agreed_price": agreed})
    record_audit(db, tenant_id=tenant_id, action="opportunity.quoted", entity_type="opportunity",
                 entity_id=opportunity.id, actor=actor.label,
                 detail={"opportunity_no": opportunity.opportunity_no, "quotation_id": quotation.id,
                         "quote_number": quotation.quote_number, "lines": len(lines)})
    commit_or_conflict(db, "a concurrent quotation was created for this opportunity; retry")
    db.refresh(quotation)
    data = SalesQuotationRead.model_validate(quotation).model_dump(by_alias=True)
    data["items"] = [
        {**SalesQuotationItemRead.model_validate(line).model_dump(by_alias=True), **fact}
        for line, fact in zip(lines, facts)
    ]
    return envelope(data)


# --- reads declared as data (app/api/registry.py) ---------------------------

register(
    router,
    ListResource(
        path="/campaign-members", name="list_campaign_members", model=CampaignMember, read_model=CampaignMemberRead, response_model=CampaignMemberListEnvelope,
        params=("campaign_id", "lead_id", "customer_id", "contact_id", "member_status", KEYWORD, PAGE, SIZE, ORDER_BY),
        order_by=(CampaignMember.created_at.desc(), CampaignMember.id.desc()),
        keyword_columns=(cast(CampaignMember.id, String), CampaignMember.remarks),
        ranges=("created_at", "responded_at"),
    ),
    ListResource(
        path="/opportunity-items", name="list_opportunity_items", model=OpportunityItem, read_model=OpportunityItemRead, response_model=OpportunityItemListEnvelope,
        params=("opportunity_id", "product_id", "sku_id", PAGE, SIZE, ORDER_BY),
        order_by=(OpportunityItem.line_no.asc().nulls_last(), OpportunityItem.created_at.asc(), OpportunityItem.id.asc()),
    ),
    ListResource(
        path="/opportunity-contacts", name="list_opportunity_contacts", model=OpportunityContact, read_model=OpportunityContactRead, response_model=OpportunityContactListEnvelope,
        params=("opportunity_id", "contact_id", "role", PAGE, SIZE, ORDER_BY),
        order_by=(OpportunityContact.is_primary.desc(), OpportunityContact.created_at.asc(), OpportunityContact.id.asc()),
    ),
)
