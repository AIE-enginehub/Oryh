from __future__ import annotations

import copy

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Generic, Literal, TypeVar

from pydantic import create_model, AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.email_domains import company_domain, normalize_email_address
from app.core.permissions import (
    HOSTED_FLOW_AGENT_PERMISSIONS,
    PRINCIPAL_HOSTED_FLOW_AGENT,
    PRINCIPAL_TENANT_SERVICE,
    capability_covers,
)
from app.core.entity_types import (
    APPROVAL_ENTITY_TYPES,
    BUILTIN_QUEUE_PATHS,
    TODO_ENTITY_TYPES,
    TODO_STATUSES,
)
from app.core.type_options import TYPE_NAME_PATTERN


PrincipalKind = Literal["tenant_service", "hosted_flow_agent"]
EmployeeStatus = Literal["active", "inactive"]
ResourceStatus = Literal["active", "inactive", "archived"]
VendorStatus = Literal["active", "archived"]
CustomerStatus = Literal["active", "archived"]
# person vs organization — the CLOSED axis of customer master data, and OFBiz's
# Person/PartyGroup distinction without the Party table. Not a type option: the
# distinction is universal rather than the tenant's to extend, so the database
# constrains it. The open axis is `CustomerType` below, which IS one. Absent
# means nobody stated it — not a third kind.
CustomerKind = Literal["person", "company"]
ProductStatus = Literal["active", "archived"]
ProductSkuStatus = Literal["active", "archived"]
BookingMode = Literal["exclusive", "shared"]
ResourceBookingStatus = Literal["confirmed", "cancelled"]
# Tenant-configurable via the builtin state machine; legality is validated
# at the endpoint against the tenant's definition, not by this type.
TimesheetStatus = str
# Tenant-configurable via the builtin state machine, same as TimesheetStatus.
LeaveStatus = str
ExpenseStatus = str
PurchaseStatus = str
QuotationStatus = str
QuotationOutcome = Literal["accepted", "declined", "expired"]
OrderStatus = str
# Type vocabularies (work types, expense categories, price types,
# adjustment types) are tenant-customizable via /type-options: the schema
# pins only the name shape, the route layer validates against the
# tenant's vocabulary and answers 422 with the active options.
TypeOptionName = Annotated[str, Field(pattern=TYPE_NAME_PATTERN)]
WorkType = TypeOptionName
ExpenseCategory = TypeOptionName
# retail/wholesale/distribution/e-commerce/government and enterprise — how a tenant segments its own customer book.
CustomerType = TypeOptionName
InvoiceType = Literal["vat_special", "vat_general", "vat_electronic", "receipt", "other"]
# The invoice family's own tax-document kind. Same vocabulary as the literal
# above (the `invoice_type` type-option family ships those names), but
# tenant-extensible — a workspace that issues pro forma invoice or its own internal settlement document
# adds the value rather than waiting for a release.
InvoiceTypeOption = TypeOptionName
InvoiceItemType = TypeOptionName
PaymentMethod = TypeOptionName
# OFBiz's invoiceTypeId, which this column was named `direction` after when it
# only had the two money-flow values. `payroll` is OFBiz's PAYROL_INVOICE: a
# payslip, whose counterparty is an employee rather than a customer or a
# supplier. Not a type option — every settlement and visibility guard branches
# on it, so an extensible vocabulary would leave them undecidable.
InvoiceDirection = Literal["sales", "purchase", "payroll", "reimbursement"]
PayPeriodType = TypeOptionName
PayComponentType = TypeOptionName
PaymentDirection = Literal["inbound", "outbound"]
# What a payment application may settle. `payment` is OFBiz's toPaymentId —
# netting a refund against an earlier receipt; `billing_account` is its
# billingAccountId — money paid into a standing account.
PaymentApplicationTarget = Literal["invoice", "expense_claim", "billing_account", "payment", "sales_order"]
# What an account counts. Not a type option: every settlement guard branches on
# it, so money must never reach a points account.
BillingAccountUnitType = Literal["currency", "points"]
BillingAccountStatus = Literal["active", "frozen", "closed"]
BillingAccountEntryReason = TypeOptionName
# Tenant-configurable via the builtin state machines, same as TimesheetStatus.
ApprovalAction = Literal["submitted", "approved", "rejected", "returned", "commented"]
SourceType = Literal["web", "api", "ai", "system"]
# What an approval fact or a todo may point at.
#
# Derived from the state-machine registry, not typed out. This list used to live
# in four places — here, an if-chain in the API layer, a CHECK constraint in
# the migrations, and DOCUMENT_FAMILIES — all four had drifted: purchase orders
# were missing here, invoices and payments were missing from the constraint, and
# the approval if-chain checked neither. The visible symptom was a 500 on
# "create the approval todo for this payment".
ApprovalEntityType = Literal[APPROVAL_ENTITY_TYPES]  # type: ignore[valid-type]
TodoEntityType = Literal[TODO_ENTITY_TYPES]  # type: ignore[valid-type]
TenantStatus = Literal["active", "inactive"]
# `cancelled` is not a third flavour of done — it is the honest word for a work
# item that stopped being actionable without anybody doing it. The server sets
# it when the record a todo points at is deleted, and a flow agent sets it when
# the workspace's own rules retire the work. Recording either as `completed`
# would make a person's queue history claim they did something they did not.
# Derived, not restated. The third copy of this list is what let the
# database keep a narrower one than the API for the whole life of the
# product.
TodoStatus = Literal[TODO_STATUSES]
# tenant-defined role names; validated against the tenant roles table
UserRole = str
RegistrationStatus = Literal["pending_email", "pending_review", "approved", "rejected"]
EnterprisePilotApplicationStatus = Literal["submitted", "contacted", "accepted", "rejected"]
EnterprisePilotReviewStatus = Literal["contacted", "accepted", "rejected"]
EnterprisePilotAgent = Literal["Codex", "Claude Cowork", "Hermes Agent", "OpenClaw", "Other"]
EnterprisePilotWorkflow = Literal[
    "Timesheet submission & approval",
    "Customer quotation & approval",
    "Expense filing & approval",
    "Purchase request & order",
    "Resource booking",
    "Custom record type",
    "Other",
]
EnterprisePilotCompanySize = Literal["1-20", "20-50", "50-100", "100-200", "200+"]
EnterprisePilotAgentManagement = Literal["employee_selected", "company_managed", "both"]
EnterprisePilotWriteReadiness = Literal[
    "process_ready",
    "security_review",
    "considering",
    "exploring",
]
EnterprisePilotTiming = Literal[
    "asap",
    "within_30_days",
    "30_60_days",
    "60_90_days",
    "exploring",
]
UserStatus = Literal["invited", "active", "disabled"]
# Tenant-configurable per object type via state machines; validated at the
# endpoint against the tenant's definition.
BusinessObjectStatus = str
ObjectTypeDefinitionStatus = Literal["active", "archived"]
EntityKind = Literal["business_object", "builtin"]
ApprovalTargetStatus = BusinessObjectStatus


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class RequestModel(BaseModel):
    """Base for every model validated from a client-sent body, nested rows
    included. Unknown fields are rejected (422 naming the field), never
    silently dropped: the callers are agents, and a misspelled field or a
    create-only field sent to a PATCH that the server quietly ignores turns
    into a confident wrong report with no error anywhere to read.
    tests/test_request_strictness.py enumerates the models this must cover."""

    # NaN and Infinity never enter: a NaN quantity is not equal to zero, so it
    # walked past every "non-zero" check and died only at JSON serialisation
    # (review N11) — the boundary is where a number is refused
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)



def partial_model(name: str, base: type[BaseModel], *, exclude: tuple[str, ...] = ()) -> type[BaseModel]:
    """`base` with every field optional and defaulting to None — a PATCH body,
    by name. `exclude` names what a PATCH may not touch: the record's
    identity and its parent key. Constraints, aliases and descriptions are
    the base's; the contract does not change by a byte (the generator is
    applied only where that held)."""
    fields = {}
    for field_name, info in base.model_fields.items():
        if field_name in exclude:
            continue
        optional = copy.copy(info)
        optional.default = None
        optional.default_factory = None
        fields[field_name] = (info.annotation | None, optional)
    return create_model(name, __base__=RequestModel, __module__=__name__, **fields)


def _action_request(name: str, **fields) -> type[BaseModel]:
    """A document verb's optional body, by name: the delete, restore and
    submit bodies are the same three shapes on every family, and the name is
    what the contract shows."""
    model = create_model(name, __base__=RequestModel, __module__=__name__, **fields)
    return model


def delete_request_model(name: str) -> type[BaseModel]:
    return _action_request(
        name,
        deleted_by=(str | None, Field(default=None, max_length=100)),
        delete_reason=(str | None, Field(default=None, max_length=2000)),
    )


def restore_request_model(name: str) -> type[BaseModel]:
    return _action_request(name, restored_by=(str | None, Field(default=None, max_length=100)))


def submit_request_model(name: str) -> type[BaseModel]:
    return _action_request(name, submitted_by=(str | None, None), source=(SourceType | None, None))


def save_row_model(name: str, base: type[BaseModel]) -> type[BaseModel]:
    """The row of a whole-document save: every field of the line's create
    schema, all optional, plus `id`. A row naming a live `id` states only what
    changes, so nothing can be required of it here; a row without an id is
    validated again through the create schema, and a kept row's stated fields
    through the update schema, by `restate_rows` — the constraints live there,
    once."""
    fields: dict[str, Any] = {
        field_name: (info.annotation | None, Field(default=None, description=info.description))
        for field_name, info in base.model_fields.items()
    }
    fields["id"] = (str | None, Field(default=None, description="a live row to keep; absent = a new row"))
    return create_model(name, __base__=RequestModel, **fields)


T = TypeVar("T")


class EnvelopeMeta(BaseModel):
    request_id: str | None = None
    total: int | None = None
    page: int | None = None
    page_size: int | None = None
    pages: int | None = None
    # what a decision did besides record itself (POST /approval-records): the
    # caller's own approval todo it closed, and the document's status after
    # any inline round transition — so nothing has to be re-read to verify
    completed_todo_ids: list[str] | None = None
    document_status: str | None = None
    # a dry run (`?validate_only=true`): every check ran, nothing was written
    validate_only: bool | None = None
    written: bool | None = None


class ListEnvelope(BaseModel, Generic[T]):
    data: list[T]
    meta: EnvelopeMeta = Field(default_factory=EnvelopeMeta)


class Envelope(BaseModel, Generic[T]):
    data: T
    meta: EnvelopeMeta = Field(default_factory=EnvelopeMeta)




class ProjectBase(RequestModel):
    project_code: str | None = Field(default=None, max_length=64)
    project_name: str | None = Field(default=None, max_length=200)
    # the client's name as typed; a snapshot of the customer's name when
    # customer_id is given and this is left out
    client: str | None = Field(default=None, max_length=200)
    customer_id: str | None = None
    opportunity_id: str | None = None
    contract_id: str | None = None
    owner_employee_id: str | None = None
    # the workspace's vocabulary, GET /type-options?family=project_status
    # (planning, active, on_hold, closed, cancelled, archived); a new project
    # starts active unless told otherwise
    status: str | None = Field(default=None, max_length=50)
    start_date: date | None = None
    end_date: date | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateProjectRequest(ProjectBase):
    project_name: str = Field(max_length=200)


class UpdateProjectRequest(ProjectBase):
    pass


class ProjectRead(APIModel):
    id: str
    project_code: str | None = None
    project_name: str
    client: str | None = None
    customer_id: str | None = None
    opportunity_id: str | None = None
    contract_id: str | None = None
    owner_employee_id: str | None = None
    status: str
    start_date: date | None = None
    end_date: date | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None


ProjectListEnvelope = ListEnvelope[ProjectRead]


ProjectEnvelope = Envelope[ProjectRead]


class VendorBase(RequestModel):
    vendor_code: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, max_length=200)
    tax_id: str | None = Field(default=None, max_length=64)
    contact: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=50)
    status: VendorStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateVendorRequest(VendorBase):
    name: str = Field(max_length=200)


class UpdateVendorRequest(VendorBase):
    pass


class VendorRead(APIModel):
    id: str
    vendor_code: str | None = None
    name: str
    tax_id: str | None = None
    contact: str | None = None
    email: str | None = None
    phone: str | None = None
    status: VendorStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None


VendorListEnvelope = ListEnvelope[VendorRead]


VendorEnvelope = Envelope[VendorRead]


class GeoBase(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    geo_type: str = Field(min_length=1, max_length=50)
    parent_geo_id: str | None = None
    abbreviation: str | None = Field(default=None, max_length=50)
    status: Literal["active", "archived"] = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateGeoRequest(GeoBase):
    geo_code: str = Field(min_length=1, max_length=64)


class UpdateGeoRequest(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    geo_type: str | None = Field(default=None, max_length=50)
    parent_geo_id: str | None = None
    abbreviation: str | None = Field(default=None, max_length=50)
    status: Literal["active", "archived"] | None = None
    metadata: dict[str, Any] | None = None


class GeoRead(APIModel):
    id: str
    geo_code: str
    name: str
    geo_type: str
    parent_geo_id: str | None = None
    abbreviation: str | None = None
    status: str
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


GeoListEnvelope = ListEnvelope[GeoRead]
GeoEnvelope = Envelope[GeoRead]


class SeedGeoTemplateRequest(RequestModel):
    """A shipped table of places, loaded once: `cn_provinces` is China's 34
    province-level divisions under a `CN` country geo, coded GB/T 2260.
    Rows already present (by code) are left as they are."""

    template: Literal["cn_provinces"]


class SeedGeoTemplateRead(BaseModel):
    template: str
    created: int
    existing: int


class TerritoryBase(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    parent_territory_id: str | None = None
    manager_employee_id: str | None = None
    description: str | None = Field(default=None, max_length=4000)
    status: Literal["active", "archived"] = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateTerritoryRequest(TerritoryBase):
    territory_code: str = Field(min_length=1, max_length=64)


UpdateTerritoryRequest = partial_model("UpdateTerritoryRequest", TerritoryBase)



class CostCenterBase(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    parent_id: str | None = None
    description: str | None = Field(default=None, max_length=4000)
    status: Literal["active", "archived"] = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateCostCenterRequest(CostCenterBase):
    cost_center_code: str = Field(min_length=1, max_length=64)


UpdateCostCenterRequest = partial_model("UpdateCostCenterRequest", CostCenterBase)


class CostCenterRead(APIModel):
    id: str
    cost_center_code: str
    name: str
    parent_id: str | None = None
    description: str | None = None
    status: str
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


CostCenterEnvelope = Envelope[CostCenterRead]
CostCenterListEnvelope = ListEnvelope[CostCenterRead]

class TerritoryRead(APIModel):
    id: str
    territory_code: str
    name: str
    parent_territory_id: str | None = None
    manager_employee_id: str | None = None
    description: str | None = None
    status: str
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


TerritoryListEnvelope = ListEnvelope[TerritoryRead]
TerritoryEnvelope = Envelope[TerritoryRead]


class CreateTerritoryGeoRequest(RequestModel):
    territory_id: str
    geo_id: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class TerritoryGeoRead(APIModel):
    id: str
    territory_id: str
    geo_id: str
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


TerritoryGeoListEnvelope = ListEnvelope[TerritoryGeoRead]
TerritoryGeoEnvelope = Envelope[TerritoryGeoRead]


class CreateTerritoryMemberRequest(RequestModel):
    territory_id: str
    employee_id: str
    role: str | None = Field(default=None, max_length=50)
    valid_from: date | None = None
    valid_until: date | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateTerritoryMemberRequest(RequestModel):
    role: str | None = Field(default=None, max_length=50)
    valid_from: date | None = None
    valid_until: date | None = None
    metadata: dict[str, Any] | None = None


class TerritoryMemberRead(APIModel):
    id: str
    territory_id: str
    employee_id: str
    role: str | None = None
    valid_from: date | None = None
    valid_until: date | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


TerritoryMemberListEnvelope = ListEnvelope[TerritoryMemberRead]
TerritoryMemberEnvelope = Envelope[TerritoryMemberRead]


class TerritoryMatchRead(BaseModel):
    territory: TerritoryRead
    # the geo in the chain the territory covers — the customer's own geo, or
    # an ancestor; how far up says how specific the coverage is
    covered_geo: GeoRead
    depth: int


class TerritoryResolutionRead(BaseModel):
    """Which territories cover a geo: the geo's chain from itself up to the
    root, and every territory covering any geo in it, most specific first.
    `territory` is the answer when exactly one covers the most specific
    level; otherwise it is null and `ambiguous` says why — the choice is
    then a person's, by the workspace's own rule."""

    geo_path: list[GeoRead]
    matches: list[TerritoryMatchRead]
    territory: TerritoryRead | None = None
    ambiguous: bool


TerritoryResolutionEnvelope = Envelope[TerritoryResolutionRead]


class CustomerBase(RequestModel):
    customer_code: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, max_length=200)
    # person or organization — omit it rather than guessing; null is a legal answer
    customer_kind: CustomerKind | None = None
    # the tenant's own segmentation (customer_type vocabulary)
    customer_type: CustomerType | None = None
    tax_id: str | None = Field(default=None, max_length=64)
    contact: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=500)
    geo_id: str | None = None
    territory_id: str | None = None
    owner_employee_id: str | None = None
    payment_terms: str | None = Field(default=None, max_length=500)
    status: CustomerStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateCustomerRequest(CustomerBase):
    name: str = Field(max_length=200)


class UpdateCustomerRequest(CustomerBase):
    pass


class CustomerRead(APIModel):
    id: str
    customer_code: str | None = None
    name: str
    customer_kind: CustomerKind | None = None
    customer_type: CustomerType | None = None
    tax_id: str | None = None
    contact: str | None = None
    email: str | None = None
    phone: str | None = None
    address: str | None = None
    geo_id: str | None = None
    territory_id: str | None = None
    owner_employee_id: str | None = None
    payment_terms: str | None = None
    status: CustomerStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None


CustomerListEnvelope = ListEnvelope[CustomerRead]


CustomerEnvelope = Envelope[CustomerRead]


class ProductImageBase(RequestModel):
    sku_id: str | None = None
    color_code: str | None = Field(default=None, max_length=64)
    is_primary: bool = False
    # validated against the tenant's `product_image_type` vocabulary at write
    image_type: str = Field(default="other", max_length=50)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    caption: str | None = Field(default=None, max_length=200)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateProductImageRequest(ProductImageBase):
    product_id: str
    # an attachment already uploaded via POST /attachments, image/* only
    attachment_id: str


class UpdateProductImageRequest(partial_model("UpdateProductImageRequestFields", ProductImageBase)):
    # the (product, attachment) pair is the row's identity
    pass


class ProductImageRead(APIModel):
    id: str
    product_id: str
    sku_id: str | None = None
    color_code: str | None = None
    attachment_id: str
    filename: str | None = None
    content_type: str | None = None
    size_bytes: int | None = None
    is_primary: bool
    image_type: str
    sort_order: int | None = None
    caption: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


ProductImageListEnvelope = ListEnvelope[ProductImageRead]


ProductImageEnvelope = Envelope[ProductImageRead]


BomStatus = Literal["active", "archived", "draft"]


class BomItemBase(RequestModel):
    line_no: int | None = Field(default=None, ge=1, le=9999)
    component_product_id: str
    quantity: float = Field(gt=0, le=99_999_999.9999)
    unit: str | None = Field(default=None, max_length=50)
    # percent lost making it; folded in by the explode read
    scrap_rate: float | None = Field(default=None, ge=0, le=99.99)
    description: str | None = Field(default=None, max_length=500)


class BillOfMaterialsBase(RequestModel):
    bom_code: str | None = Field(default=None, max_length=64)
    version: str | None = Field(default=None, max_length=50)
    output_quantity: float = Field(default=1, gt=0, le=99_999_999.9999)
    status: BomStatus = "draft"
    remarks: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateBillOfMaterialsRequest(BillOfMaterialsBase):
    product_id: str
    items: list[BomItemBase] = Field(default_factory=list, max_length=500)


class UpdateBillOfMaterialsRequest(partial_model("UpdateBillOfMaterialsRequestFields", BillOfMaterialsBase)):
    # product_id is the recipe's identity — a recipe for another product is
    # another recipe
    pass


class CreateBomItemRequest(BomItemBase):
    bom_id: str


SaveBomItemRow = save_row_model("SaveBomItemRow", BomItemBase)


class SaveBomLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveBomItemRow] = Field(max_length=500)


UpdateBomItemRequest = partial_model("UpdateBomItemRequest", BomItemBase)


class BomItemRead(APIModel):
    id: str
    bom_id: str
    line_no: int | None = None
    component_product_id: str
    component_name: str | None = None
    component_type: str | None = None
    quantity: float
    unit: str | None = None
    scrap_rate: float | None = None
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class BillOfMaterialsRead(APIModel):
    id: str
    product_id: str
    product_name: str | None = None
    bom_code: str | None = None
    version: str | None = None
    output_quantity: float
    status: BomStatus
    remarks: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    # present on the single read: the recipe's lines
    items: list[BomItemRead] | None = None
    # present with the lines: what `POST …/save` takes as expected_revision
    revision: str | None = None
    created_at: datetime
    updated_at: datetime


BillOfMaterialsListEnvelope = ListEnvelope[BillOfMaterialsRead]


BillOfMaterialsEnvelope = Envelope[BillOfMaterialsRead]


BomItemListEnvelope = ListEnvelope[BomItemRead]


BomItemEnvelope = Envelope[BomItemRead]


class BomExplodedLineRead(BaseModel):
    """One node of the exploded recipe. `level` 1 is the recipe's own line;
    a component with an active recipe of its own is a sub-assembly and its
    components follow at level+1, each tagged with its parent."""

    level: int
    parent_product_id: str
    component_product_id: str
    component_name: str | None = None
    component_type: str
    unit: str | None = None
    # what the requested quantity of the ROOT product needs of this node,
    # output ratio and scrap already applied
    required_quantity: float
    scrap_rate: float | None = None
    has_bom: bool
    available_to_promise: float | None = None


class BomLeafRequirementRead(BaseModel):
    """What must be bought or already stocked: one row per product that has
    no recipe of its own, summed across every branch it appears on."""

    product_id: str
    product_name: str | None = None
    product_type: str
    unit: str | None = None
    required_quantity: float
    available_to_promise: float | None = None
    shortage: float | None = None


class BomExplodeRead(APIModel):
    bom_id: str
    product_id: str
    quantity: float
    lines: list[BomExplodedLineRead]
    leaf_requirements: list[BomLeafRequirementRead]


BomExplodeEnvelope = Envelope[BomExplodeRead]


ProductCategoryStatus = Literal["active", "archived"]


class ProductCategoryBase(RequestModel):
    category_code: str | None = Field(default=None, max_length=64)
    parent_id: str | None = None
    description: str | None = Field(default=None, max_length=500)
    status: ProductCategoryStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateProductCategoryRequest(ProductCategoryBase):
    name: str = Field(min_length=1, max_length=100)


class UpdateProductCategoryRequest(partial_model("UpdateProductCategoryRequestFields", ProductCategoryBase)):
    name: str | None = Field(default=None, min_length=1, max_length=100)


class ProductCategoryRead(APIModel):
    id: str
    category_code: str | None = None
    name: str
    parent_id: str | None = None
    parent_name: str | None = None
    description: str | None = None
    status: ProductCategoryStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


ProductCategoryListEnvelope = ListEnvelope[ProductCategoryRead]


ProductCategoryEnvelope = Envelope[ProductCategoryRead]


ProductType = Literal["finished_good", "raw_material", "semi_finished", "service"]


class ProductBase(RequestModel):
    product_code: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, max_length=200)
    # the manufacturing role — a closed axis; classification is the category tree
    product_type: ProductType = "finished_good"
    category_id: str | None = None
    brand: str | None = Field(default=None, max_length=100)
    series: str | None = Field(default=None, max_length=100)
    season: str | None = Field(default=None, max_length=50)
    spec: str | None = Field(default=None, max_length=200)
    unit: str | None = Field(default=None, max_length=50)
    list_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    status: ProductStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateProductRequest(ProductBase):
    name: str = Field(max_length=200)


class UpdateProductRequest(ProductBase):
    pass


class ProductRead(APIModel):
    id: str
    product_code: str | None = None
    name: str
    product_type: ProductType
    category_id: str | None = None
    category_name: str | None = None
    brand: str | None = None
    series: str | None = None
    season: str | None = None
    # the primary picture's link, when one exists; its bytes are read by
    # attachment id through the product, the sibling of every other family
    primary_image_id: str | None = None
    spec: str | None = None
    unit: str | None = None
    list_price: float | None = None
    currency: str
    status: ProductStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    # Tells the agent whether requisitioning this product needs a currently
    # usable variant conversation. sku_count remains the historical total,
    # while has_skus only reflects active variants.
    has_skus: bool = False
    sku_count: int = 0
    created_at: datetime
    updated_at: datetime | None = None


ProductListEnvelope = ListEnvelope[ProductRead]


ProductEnvelope = Envelope[ProductRead]


# --- bulk master-data upsert (spreadsheet import) -------------------------
#
# One shape for products, vendors, and customers. The row models below reuse
# each family's own Base, so a bulk row accepts exactly the fields a single
# create does — with the tenant's code promoted to REQUIRED, because it is the
# key the upsert matches on. A row without a code cannot be matched, and
# inventing one would silently create a duplicate on the next import, so the
# server rejects it and the agent goes back to the person for the real code.

# Bounded so one request cannot pin the worker on a 50k-row paste; the skill
# chunks anything larger and reports per chunk.
BULK_MAX_ROWS = 500


# The shipped catalog (list/default/promo/wholesale/competitive/minimum/
# maximum/cost) plus whatever the tenant defined via /type-options.
ProductPriceType = TypeOptionName
ProductPriceStatus = Literal["active", "archived"]
SupplierProductStatus = Literal["active", "archived"]


class BulkProductPriceRow(RequestModel):
    """A price-book entry riding a bulk product row. Upserted on
    (price_type, currency): an equal live price is unchanged, a different one
    archives the old row and creates the new — history via status."""

    price_type: ProductPriceType
    price: float = Field(ge=0, le=9_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    tax_in_price: bool = True
    tax_percentage: float | None = Field(default=None, ge=0, le=100)


class BulkSupplierRow(RequestModel):
    """A supply source riding a bulk product row, joined to vendor master data
    by the tenant's own vendor_code. Upserted on (product, vendor): fields
    update in place, and re-importing an archived pair revives it."""

    vendor_code: str = Field(min_length=1, max_length=64)
    supplier_product_code: str | None = Field(default=None, max_length=64)
    supplier_product_name: str | None = Field(default=None, max_length=200)
    last_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    lead_time_days: int | None = Field(default=None, ge=0, le=3650)
    min_order_quantity: float | None = Field(default=None, gt=0, le=9_999_999.99)
    order_increment: float | None = Field(default=None, gt=0, le=9_999_999.99)
    preference: int | None = Field(default=None, ge=1, le=100)


class BulkProductRow(ProductBase):
    product_code: str = Field(min_length=1, max_length=64)
    name: str = Field(max_length=200)
    # joins the row to the category TREE by the tenant's own code — an
    # unknown code is the row's error, never a category to invent; explicit
    # null clears the product's category
    category_code: str | None = Field(default=None, max_length=64)
    # optional price-book and supply-source writes alongside the product;
    # omitted lists leave existing rows alone, like every omitted field
    prices: list[BulkProductPriceRow] = Field(default_factory=list, max_length=50)
    suppliers: list[BulkSupplierRow] = Field(default_factory=list, max_length=50)


class BulkVendorRow(VendorBase):
    vendor_code: str = Field(min_length=1, max_length=64)
    name: str = Field(max_length=200)


class BulkCustomerRow(CustomerBase):
    customer_code: str = Field(min_length=1, max_length=64)
    name: str = Field(max_length=200)


class BulkUpsertRequest(RequestModel):
    """`dry_run` runs the identical code path and rolls back, so the preview an
    agent shows the person is what the write would actually do — not a
    separately-computed guess that can drift from it.

    `on_error` decides what a bad row costs. The default `abort` applies
    nothing, which is the safe pairing with dry_run: the person fixes the
    spreadsheet and re-runs, and because the upsert is idempotent, re-running
    is free. `skip` is the deliberate escape hatch for "import the 497 good
    rows and tell me about the 3"."""

    rows: list[Any] = Field(min_length=1, max_length=BULK_MAX_ROWS)
    dry_run: bool = False
    on_error: Literal["abort", "skip"] = "abort"


class BulkProductUpsertRequest(BulkUpsertRequest):
    rows: list[BulkProductRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)


class BulkVendorUpsertRequest(BulkUpsertRequest):
    rows: list[BulkVendorRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)


class BulkCustomerUpsertRequest(BulkUpsertRequest):
    rows: list[BulkCustomerRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)


# --- historical document import (quotations, orders) -----------------------
#
# A migration, not day-to-day filing: the documents already happened, carry
# their own numbers, and sit in terminal states. So the contract differs from
# the live endpoints in three deliberate ways — the number is REQUIRED (a
# historical document keeps its identity; nothing is server-allocated, which
# also skips the per-tenant number lock that would serialize a 300k-row
# import), any state of the tenant's machine is accepted (won/lost documents
# are not walked through the lifecycle), and master data is referenced by the
# tenant's own codes rather than ids, because that is what an export holds.


class BulkDocumentLineRow(RequestModel):
    """One line of a historical quotation/order. Shared shape: the two
    families differ only in the delivery-promise field, so both are accepted
    and the irrelevant one is ignored per family."""

    line_no: int | None = Field(default=None, ge=1, le=9999)
    # resolved against master data by the tenant's own code
    product_code: str | None = Field(default=None, max_length=64)
    sku_code: str | None = Field(default=None, max_length=64)
    # what the historical document printed; also the fallback when the
    # product is gone from the catalog and the caller allows snapshots
    product_name_snapshot: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=200)
    quantity: float = Field(gt=0, le=9_999_999.99)
    unit: str | None = Field(default=None, max_length=50)
    list_price_snapshot: float | None = Field(default=None, ge=0, le=9_999_999.99)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    is_gift: bool = False
    lead_time: str | None = Field(default=None, max_length=100)  # quotations
    promised_date: date | None = None  # orders
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class BulkOrderItemAttributionRow(RequestModel):
    """One staff attribution share on a bulk-imported sales order line."""

    employee_id: str | None = None
    employee_code: str | None = Field(default=None, max_length=64)
    attribution_status: Literal["attributed", "unattributed"] | None = None
    share_ratio: float = Field(gt=0, le=1)
    share_amount: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    eligible_for_ranking: bool | None = None
    role: str | None = Field(default=None, max_length=50)
    notes: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BulkOrderLineRow(BulkDocumentLineRow):
    """One line of a historical sales or purchase order. Unlike quotations,
    order lines accept signed non-zero quantities and signed amounts so mixed
    sale+return receipts and negative return lines preserve their signs."""

    quantity: float = Field(ge=-9_999_999.99, le=9_999_999.99)
    amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    preserve_amount_variance: bool = False
    attributions: list[BulkOrderItemAttributionRow] = Field(default_factory=list, max_length=50)

    @field_validator("quantity")
    @classmethod
    def _quantity_non_zero(cls, v: float) -> float:
        if v == 0:
            raise ValueError("quantity must be non-zero")
        return v


class BulkDocumentAdjustmentRow(RequestModel):
    """A historical adjustment. Pinned to a line by that line's `line_no`
    within the same row — ids do not exist yet at import time."""

    adjustment_type: str = Field(max_length=20)
    description: str | None = Field(default=None, max_length=500)
    amount: float = Field(ge=-9_999_999.99, le=9_999_999.99)
    source_percentage: float | None = Field(default=None, ge=0, le=100)
    line_no: int | None = Field(default=None, ge=1, le=9999)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BulkDocumentRowBase(RequestModel):
    # the salesperson: by code, or by id when the export carries one
    employee_code: str | None = Field(default=None, max_length=64)
    employee_id: str | None = None
    customer_code: str | None = Field(default=None, max_length=64)
    customer_id: str | None = None
    customer_name_snapshot: str | None = Field(default=None, max_length=200)
    contact_name: str | None = Field(default=None, max_length=200)
    contact_phone: str | None = Field(default=None, max_length=50)
    title: str | None = Field(default=None, max_length=200)
    project_code: str | None = Field(default=None, max_length=64)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    payment_terms: str | None = Field(default=None, max_length=2000)
    delivery_terms: str | None = Field(default=None, max_length=2000)
    total_amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    items: list[BulkDocumentLineRow] = Field(default_factory=list, max_length=200)
    adjustments: list[BulkDocumentAdjustmentRow] = Field(default_factory=list, max_length=50)


class BulkSalesQuotationRow(BulkDocumentRowBase):
    quote_number: str = Field(min_length=1, max_length=64)
    contact_email: str | None = Field(default=None, max_length=320)
    quote_date: date | None = None
    valid_until: date | None = None
    # any state of the tenant's machine: historical quotations arrive closed
    status: str | None = Field(default=None, max_length=30)
    outcome_note: str | None = Field(default=None, max_length=2000)


class BulkSalesOrderRow(BulkDocumentRowBase):
    order_no: str = Field(min_length=1, max_length=64)
    store_id: str | None = None
    order_kind: Literal["order", "return"] = "order"
    customer_identity_id: str | None = None
    original_order_id: str | None = None
    # links the order to its won quotation by that quotation's number
    source_quote_number: str | None = Field(default=None, max_length=64)
    ship_to_address: str | None = Field(default=None, max_length=500)
    contract_no: str | None = Field(default=None, max_length=64)
    order_date: date | None = None
    promised_date: date | None = None
    total_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    status: str | None = Field(default=None, max_length=30)
    items: list[BulkOrderLineRow] = Field(default_factory=list, max_length=200)


class BulkPurchaseOrderRow(RequestModel):
    """A historical purchase order. The vendor is to a PO what the
    salesperson is to a quotation: the document cannot exist without one, so
    an unmatched vendor_code is always an error — create the vendor first
    (archived is fine; they are history too)."""

    po_number: str = Field(min_length=1, max_length=64)
    employee_code: str | None = Field(default=None, max_length=64)
    employee_id: str | None = None
    vendor_code: str | None = Field(default=None, max_length=64)
    vendor_id: str | None = None
    vendor_name_snapshot: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=200)
    contract_no: str | None = Field(default=None, max_length=64)
    order_date: date | None = None
    promised_date: date | None = None
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    payment_terms: str | None = Field(default=None, max_length=2000)
    delivery_terms: str | None = Field(default=None, max_length=2000)
    total_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    status: str | None = Field(default=None, max_length=30)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    items: list[BulkOrderLineRow] = Field(default_factory=list, max_length=200)
    adjustments: list[BulkDocumentAdjustmentRow] = Field(default_factory=list, max_length=50)


class BulkInvoiceLineRow(RequestModel):
    """A historical invoice line. Unlike order lines, quantity and price are
    both optional — a freight or discount line has neither, and a summary invoice line carries
    an amount alone."""

    line_no: int | None = Field(default=None, ge=1, le=9999)
    invoice_item_type: str = Field(default="goods", max_length=30)
    product_code: str | None = Field(default=None, max_length=64)
    sku_code: str | None = Field(default=None, max_length=64)
    product_name_snapshot: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=200)
    quantity: float | None = Field(default=None, gt=0, le=9_999_999.99)
    unit: str | None = Field(default=None, max_length=50)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    amount: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    tax_amount: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class BulkInvoiceRow(RequestModel):
    """One historical invoice — opening receivables/payables, the open bills a company carries
    across the switch. The direction decides which counterparty code is
    required; an unmatched one is reported per row like everywhere else.

    Settlement is NOT imported here: how much of this invoice was already paid
    is a payment fact, so it arrives as payments and their applications. An
    invoice imported alone is simply fully outstanding, which is what opening
    balances are."""

    invoice_no: str = Field(min_length=1, max_length=64)
    direction: InvoiceDirection
    invoice_type: str | None = Field(default=None, max_length=30)
    employee_code: str | None = Field(default=None, max_length=64)
    employee_id: str | None = None
    customer_code: str | None = Field(default=None, max_length=64)
    customer_id: str | None = None
    vendor_code: str | None = Field(default=None, max_length=64)
    vendor_id: str | None = None
    counterparty_name_snapshot: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=200)
    project_code: str | None = Field(default=None, max_length=64)
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    total_amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    tax_amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    tax_invoice_code: str | None = Field(default=None, max_length=32)
    tax_invoice_number: str | None = Field(default=None, max_length=64)
    # any state of the tenant's machine: historical invoices arrive issued
    status: str | None = Field(default=None, max_length=30)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    items: list[BulkInvoiceLineRow] = Field(default_factory=list, max_length=200)


class BulkPaymentRow(RequestModel):
    """One historical money movement, keyed on its own `payment_no`.

    What each payment SETTLED is deliberately not a column here. Writing
    applications straight into the ledger would bypass the over-application,
    direction and currency guards that are the only reason the ledger can be
    trusted — so opening balances arrive as invoices and payments, and the
    matching is done through POST /payments/{id}/apply, which checks all three.
    """

    payment_no: str = Field(min_length=1, max_length=64)
    direction: PaymentDirection
    payment_method: str | None = Field(default=None, max_length=30)
    employee_code: str | None = Field(default=None, max_length=64)
    employee_id: str | None = None
    customer_code: str | None = Field(default=None, max_length=64)
    customer_id: str | None = None
    vendor_code: str | None = Field(default=None, max_length=64)
    vendor_id: str | None = None
    payee_employee_code: str | None = Field(default=None, max_length=64)
    payee_employee_id: str | None = None
    counterparty_name_snapshot: str | None = Field(default=None, max_length=200)
    payment_date: date | None = None
    amount: float = Field(gt=0, le=9_999_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    bank_account: str | None = Field(default=None, max_length=200)
    counterparty_account: str | None = Field(default=None, max_length=200)
    reference_no: str | None = Field(default=None, max_length=100)
    status: str | None = Field(default=None, max_length=30)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class BulkDocumentImportRequest(RequestModel):
    """`on_error` defaults to `skip` here, unlike master data. A bad master-
    data row usually means the column mapping is wrong, so aborting the whole
    file is the useful answer. A bad historical document usually means ONE
    document references a customer that no longer exists — and stopping a
    300k-row migration for it helps nobody. The report names every skipped
    document."""

    dry_run: bool = False
    on_error: Literal["abort", "skip"] = "skip"
    # what to do when a customer/product code matches nothing: report the
    # document (default — the person decides whether to import the missing
    # master data first), or keep the historical text and import anyway
    on_missing_reference: Literal["error", "snapshot"] = "error"


class BulkSalesQuotationImportRequest(BulkDocumentImportRequest):
    rows: list[BulkSalesQuotationRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)


class BulkSalesOrderImportRequest(BulkDocumentImportRequest):
    on_existing: Literal["update", "skip"] = "update"
    rows: list[BulkSalesOrderRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)


class BulkPurchaseOrderImportRequest(BulkDocumentImportRequest):
    rows: list[BulkPurchaseOrderRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)


class BulkInvoiceImportRequest(BulkDocumentImportRequest):
    rows: list[BulkInvoiceRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)


class BulkPaymentImportRequest(BulkDocumentImportRequest):
    on_existing: Literal["update", "skip"] = "update"
    rows: list[BulkPaymentRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)


class BulkRowResult(APIModel):
    """Per-row outcome, carrying the source `index` so the agent can point the
    person at the spreadsheet line that needs fixing."""

    index: int
    code: str | None = None
    outcome: Literal["created", "updated", "unchanged", "error"]
    id: str | None = None
    # which fields an update actually changed — lets the agent report "12
    # updated, all of them price only" instead of an opaque count
    changed: list[str] = Field(default_factory=list)
    error: str | None = None


class BulkUpsertSummary(APIModel):
    total: int
    created: int
    updated: int
    unchanged: int
    failed: int


class BulkUpsertResult(APIModel):
    dry_run: bool
    applied: bool
    summary: BulkUpsertSummary
    results: list[BulkRowResult]


BulkUpsertEnvelope = Envelope[BulkUpsertResult]


class ImportedPaymentFacts(APIModel):
    direction: PaymentDirection
    amount: float
    currency: str
    status: str
    payment_date: date | None


class BulkDocumentRowResult(APIModel):
    """Same shape as a master-data row result, keyed by the document's own
    number instead of a master-data code — that number is what the person
    finds the row by in their spreadsheet."""

    index: int
    number: str | None = None
    payment: ImportedPaymentFacts | None = None
    existing: bool | None = None
    outcome: Literal["created", "updated", "unchanged", "error"]
    id: str | None = None
    changed: list[str] = Field(default_factory=list)
    error: str | None = None


class BulkDocumentImportResult(APIModel):
    dry_run: bool
    applied: bool
    summary: BulkUpsertSummary
    results: list[BulkDocumentRowResult]


BulkDocumentImportEnvelope = Envelope[BulkDocumentImportResult]


class ProductSkuBase(RequestModel):
    product_id: str | None = None
    sku_code: str | None = Field(default=None, max_length=64)
    variant_attrs: dict[str, Any] = Field(default_factory=dict)
    list_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    status: ProductSkuStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateProductSkuRequest(ProductSkuBase):
    product_id: str


class BatchCreateProductSkusRequest(RequestModel):
    dimension: str = Field(min_length=1, max_length=50)
    values: list[str] = Field(min_length=1, max_length=200)
    list_price: Decimal | None = Field(
        default=None,
        ge=Decimal("0"),
        le=Decimal("9999999.99"),
        decimal_places=2,
    )

    @field_validator("dimension", mode="before")
    @classmethod
    def normalize_dimension(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("values", mode="before")
    @classmethod
    def normalize_values(cls, value):
        if not isinstance(value, list):
            return value
        if len(value) > 200:
            raise ValueError("at most 200 values are allowed")

        unique: list[str] = []
        seen: set[str] = set()
        for item in value:
            # Leave non-string values to Pydantic's item-level type validation.
            if not isinstance(item, str):
                return value
            normalized = item.strip()
            if not normalized:
                raise ValueError("values must not contain blank strings")
            if len(normalized) > 200:
                raise ValueError("each value must be at most 200 characters")
            if normalized not in seen:
                seen.add(normalized)
                unique.append(normalized)
        return unique


UpdateProductSkuRequest = partial_model("UpdateProductSkuRequest", ProductSkuBase, exclude=("product_id",))


class ProductSkuRead(APIModel):
    id: str
    product_id: str
    sku_code: str | None = None
    variant_attrs: dict[str, Any]
    list_price: float | None = None
    status: ProductSkuStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None


ProductSkuListEnvelope = ListEnvelope[ProductSkuRead]


ProductSkuEnvelope = Envelope[ProductSkuRead]


class BatchCreateProductSkusRead(BaseModel):
    created: list[ProductSkuRead]
    skipped: list[str]


BatchCreateProductSkusEnvelope = Envelope[BatchCreateProductSkusRead]


class ProductPriceBase(RequestModel):
    price_type: ProductPriceType
    price: float = Field(ge=0, le=9_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    tax_in_price: bool = True
    tax_percentage: float | None = Field(default=None, ge=0, le=100)
    effective_from: date | None = None
    effective_to: date | None = None
    status: ProductPriceStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _effective_order(self) -> "ProductPriceBase":
        if self.effective_from is not None and self.effective_to is not None and self.effective_to < self.effective_from:
            raise ValueError("effective_to must be on or after effective_from")
        return self


class CreateProductPriceRequest(ProductPriceBase):
    product_id: str
    sku_id: str | None = None


class UpdateProductPriceRequest(partial_model("UpdateProductPriceRequestFields", ProductPriceBase, exclude=("price_type", "currency"))):
    # identity (product/sku/type/currency) is not editable — a different key
    # is a different price row; supersede instead
    pass


class ProductPriceRead(APIModel):
    id: str
    product_id: str
    sku_id: str | None = None
    price_type: ProductPriceType
    price: float
    currency: str
    tax_in_price: bool
    tax_percentage: float | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    status: ProductPriceStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


ProductPriceListEnvelope = ListEnvelope[ProductPriceRead]


ProductPriceEnvelope = Envelope[ProductPriceRead]


class CustomerContactBase(RequestModel):
    title: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=50)
    wechat: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=320)
    is_primary: bool = False
    status: SupplierProductStatus = "active"
    remarks: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateCustomerContactRequest(CustomerContactBase):
    customer_id: str
    name: str = Field(min_length=1, max_length=100)


class UpdateCustomerContactRequest(partial_model("UpdateCustomerContactRequestFields", CustomerContactBase)):
    # customer_id is identity — a contact does not move between customers;
    # the person changing employers is a new row at the new customer
    name: str | None = Field(default=None, min_length=1, max_length=100)


class CustomerContactRead(APIModel):
    id: str
    customer_id: str
    name: str
    title: str | None = None
    phone: str | None = None
    wechat: str | None = None
    email: str | None = None
    is_primary: bool
    status: SupplierProductStatus
    remarks: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


CustomerContactListEnvelope = ListEnvelope[CustomerContactRead]


CustomerContactEnvelope = Envelope[CustomerContactRead]


class SupplierProductBase(RequestModel):
    supplier_product_code: str | None = Field(default=None, max_length=64)
    supplier_product_name: str | None = Field(default=None, max_length=200)
    last_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    lead_time_days: int | None = Field(default=None, ge=0, le=3650)
    min_order_quantity: float | None = Field(default=None, gt=0, le=9_999_999.99)
    order_increment: float | None = Field(default=None, gt=0, le=9_999_999.99)
    preference: int | None = Field(default=None, ge=1, le=100)
    status: SupplierProductStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateSupplierProductRequest(SupplierProductBase):
    product_id: str
    vendor_id: str


class UpdateSupplierProductRequest(partial_model("UpdateSupplierProductRequestFields", SupplierProductBase)):
    # the (product, vendor) pair is the row's identity and is not editable
    pass


class SupplierProductRead(APIModel):
    id: str
    product_id: str
    vendor_id: str
    vendor_name: str | None = None
    supplier_product_code: str | None = None
    supplier_product_name: str | None = None
    last_price: float | None = None
    currency: str
    lead_time_days: int | None = None
    min_order_quantity: float | None = None
    order_increment: float | None = None
    preference: int | None = None
    status: SupplierProductStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


SupplierProductListEnvelope = ListEnvelope[SupplierProductRead]


SupplierProductEnvelope = Envelope[SupplierProductRead]


CustomerProductStatus = Literal["active", "archived"]


class CustomerProductBase(RequestModel):
    customer_product_code: str | None = Field(default=None, max_length=64)
    customer_product_name: str | None = Field(default=None, max_length=200)
    agreed_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    min_order_quantity: float | None = Field(default=None, gt=0, le=9_999_999.99)
    order_increment: float | None = Field(default=None, gt=0, le=9_999_999.99)
    status: CustomerProductStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateCustomerProductRequest(CustomerProductBase):
    product_id: str
    customer_id: str


class UpdateCustomerProductRequest(partial_model("UpdateCustomerProductRequestFields", CustomerProductBase)):
    # the (product, customer) pair is the row's identity and is not editable
    pass


class CustomerProductRead(APIModel):
    id: str
    product_id: str
    customer_id: str
    customer_name: str | None = None
    customer_product_code: str | None = None
    customer_product_name: str | None = None
    agreed_price: float | None = None
    currency: str
    min_order_quantity: float | None = None
    order_increment: float | None = None
    status: CustomerProductStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


CustomerProductListEnvelope = ListEnvelope[CustomerProductRead]


CustomerProductEnvelope = Envelope[CustomerProductRead]


class _NormalizesSource(RequestModel):
    """`source` is the join key between the product map and the document
    links; "Tmall" and "tmall" silently splitting the mapping space is the
    exact mess these tables exist to prevent, so the server lowercases it."""

    @field_validator("source", mode="before", check_fields=False)
    @classmethod
    def _normalize_source(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v


StoreChannel = Literal["offline", "online"]


class FacilityBase(RequestModel):
    facility_code: str | None = Field(default=None, max_length=64)
    # validated against the tenant's `facility_type` vocabulary at write
    facility_type: str = Field(max_length=50)
    address: str | None = Field(default=None, max_length=500)
    remarks: str | None = Field(default=None, max_length=2000)
    status: Literal["active", "archived"] = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateFacilityRequest(FacilityBase):
    name: str = Field(min_length=1, max_length=100)


class UpdateFacilityRequest(partial_model("UpdateFacilityRequestFields", FacilityBase)):
    name: str | None = Field(default=None, min_length=1, max_length=100)


class FacilityRead(APIModel):
    id: str
    facility_code: str | None = None
    name: str
    facility_type: str
    address: str | None = None
    remarks: str | None = None
    status: str
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


FacilityListEnvelope = ListEnvelope[FacilityRead]


FacilityEnvelope = Envelope[FacilityRead]


class SalesChannelBase(RequestModel):
    remarks: str | None = Field(default=None, max_length=2000)
    status: Literal["active", "archived"] = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateSalesChannelRequest(SalesChannelBase):
    # the join key: lowercased like every `source`, immutable once written
    channel_code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=100)
    channel_kind: str = Field(min_length=1, max_length=50)

    @field_validator("channel_code", mode="before")
    @classmethod
    def _normalize_code(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v


class UpdateSalesChannelRequest(partial_model("UpdateSalesChannelRequestFields", SalesChannelBase)):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    channel_kind: str | None = Field(default=None, min_length=1, max_length=50)


class SalesChannelRead(APIModel):
    id: str
    channel_code: str
    name: str
    channel_kind: str
    remarks: str | None = None
    status: str
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


SalesChannelListEnvelope = ListEnvelope[SalesChannelRead]


SalesChannelEnvelope = Envelope[SalesChannelRead]


class StoreBase(_NormalizesSource):
    store_code: str | None = Field(default=None, max_length=64)
    # the channel this store sells through: by id, or by its code as
    # `source` (lowercased like every source); both must name a registered
    # channel — the server never invents one. Offline doors may omit both.
    sales_channel_id: str | None = None
    source: str | None = Field(default=None, max_length=50)
    territory_id: str | None = None
    channel_group: str | None = Field(default=None, max_length=100)
    store_tier: str | None = Field(default=None, max_length=50)
    address: str | None = Field(default=None, max_length=500)
    remarks: str | None = Field(default=None, max_length=2000)
    status: Literal["active", "archived"] = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateStoreRequest(StoreBase):
    name: str = Field(min_length=1, max_length=100)
    channel: StoreChannel


class UpdateStoreRequest(partial_model("UpdateStoreRequestFields", StoreBase)):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    channel: StoreChannel | None = None


class StoreRead(APIModel):
    id: str
    store_code: str | None = None
    name: str
    channel: StoreChannel
    sales_channel_id: str | None = None
    sales_channel_name: str | None = None
    # the channel's code — the key orders, maps and links carry
    source: str | None = None
    territory_id: str | None = None
    channel_group: str | None = None
    store_tier: str | None = None
    address: str | None = None
    remarks: str | None = None
    status: str
    # present on the single-store read only: the standing fulfilment list,
    # preferred first — lists omit it (exclude_unset)
    fulfilment_facilities: list["StoreFacilityRead"] | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


StoreListEnvelope = ListEnvelope[StoreRead]


StoreEnvelope = Envelope[StoreRead]


class StoreFacilityBase(RequestModel):
    priority: int | None = Field(default=None, ge=1, le=100)
    remarks: str | None = Field(default=None, max_length=500)
    status: Literal["active", "archived"] = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateStoreFacilityRequest(StoreFacilityBase):
    store_id: str
    facility_id: str


class UpdateStoreFacilityRequest(partial_model("UpdateStoreFacilityRequestFields", StoreFacilityBase)):
    # the (store, facility) pair is the row's identity and is not editable
    pass


class StoreFacilityRead(APIModel):
    id: str
    store_id: str
    store_name: str | None = None
    facility_id: str
    facility_name: str | None = None
    priority: int | None = None
    remarks: str | None = None
    status: str
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


StoreFacilityListEnvelope = ListEnvelope[StoreFacilityRead]


StoreFacilityEnvelope = Envelope[StoreFacilityRead]


class ExternalProductMapBase(_NormalizesSource):
    @field_validator("external_product_id", "external_sku_id", mode="before", check_fields=False)
    @classmethod
    def _strip_external_ids(cls, v: object) -> object:
        # trailing whitespace from a copy-pasted platform id is the classic
        # silent way to split one listing into two map identities
        return v.strip() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _window_in_order(self):
        f = getattr(self, "effective_from", None)
        t = getattr(self, "effective_to", None)
        if f is not None and t is not None and t <= f:
            raise ValueError(
                "effective_to must be after effective_from — the window is "
                "[from, to), and a zero-length window asserts nothing"
            )
        return self

    external_sku_id: str = Field(default="", max_length=128)
    external_name: str | None = Field(default=None, max_length=200)
    sku_id: str | None = None
    quantity: float = Field(default=1, gt=0, le=9_999_999.99)
    # [effective_from, effective_to): when this pairing described the
    # listing. Nulls are open-ended; both null = "always" (the common case).
    effective_from: date | None = None
    effective_to: date | None = None
    status: SupplierProductStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateExternalProductMapRequest(ExternalProductMapBase):
    source: str = Field(min_length=1, max_length=50)
    # omit (or '') when the platform export carries titles, not ids — then
    # external_name is the listing's identity and must be given
    external_product_id: str = Field(default="", max_length=128)
    product_id: str

    @model_validator(mode="after")
    def _names_the_listing(self) -> "CreateExternalProductMapRequest":
        if not self.external_product_id and not (self.external_name or "").strip():
            raise ValueError(
                "a map names the listing by external_product_id or by external_name "
                "— an export that carries titles, not ids, maps by name"
            )
        return self


class UpdateExternalProductMapRequest(partial_model("UpdateExternalProductMapRequestFields", ExternalProductMapBase, exclude=("external_sku_id",))):
    # (source, external ids, product) is the row's identity and is not
    # editable — a wrong pairing is deleted and recreated, not bent. The
    # WINDOW is editable: closing effective_to is how a listing swap is
    # recorded, and a mis-stated date is a fact to correct.
    pass


class ResolveExternalListing(RequestModel):
    """One platform listing as an order export names it: by id, by title,
    or both (an id-keyed export is also answered by the title-keyed rows a
    desk confirmed before anyone recorded the id)."""

    external_product_id: str = Field(default="", max_length=128)
    # None = any variant; "" = the listing-level rows only
    external_sku_id: str | None = Field(default=None, max_length=128)
    external_name: str | None = Field(default=None, max_length=300)
    # this line's document date, when the file spans a listing swap
    at: date | None = None

    @field_validator("external_product_id", "external_sku_id", mode="before")
    @classmethod
    def _strip_ids(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v

    @model_validator(mode="after")
    def _names_the_listing(self):
        if not self.external_product_id and not (self.external_name or "").strip():
            raise ValueError("a listing is named by external_product_id or by external_name (its title)")
        return self


class ResolveExternalProductsRequest(_NormalizesSource):
    source: str = Field(min_length=1, max_length=50)
    # the documents' date, for every listing that does not carry its own
    at: date | None = None
    listings: list[ResolveExternalListing] = Field(min_length=1, max_length=500)
    # unmapped titles come back with the /product-matches shortlist
    with_candidates: bool = False
    candidate_limit: int = Field(default=5, ge=1, le=10)


class ExternalProductMapRead(APIModel):
    id: str
    source: str
    external_product_id: str
    external_sku_id: str
    external_name: str | None = None
    external_name_norm: str | None = None
    product_id: str
    sku_id: str | None = None
    quantity: float
    effective_from: date | None = None
    effective_to: date | None = None
    status: SupplierProductStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


ExternalProductMapListEnvelope = ListEnvelope[ExternalProductMapRead]


ExternalProductMapEnvelope = Envelope[ExternalProductMapRead]


class CreateExternalDocumentLinkRequest(_NormalizesSource):
    source: str = Field(min_length=1, max_length=50)
    # "order" and "return" by convention; free text because platforms
    # invent kinds (aftersale, exchange, refund)
    external_kind: str = Field(min_length=1, max_length=50)
    external_no: str = Field(min_length=1, max_length=128)
    entity_type: str = Field(min_length=1, max_length=100)
    entity_id: str
    # one platform number normally becomes ONE of our documents of a kind;
    # a second sales_order for the same number is refused unless the caller
    # says it is a deliberate split (split shipment) — then both links stand
    split: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("external_no", "external_kind", mode="before")
    @classmethod
    def _strip(cls, v: object) -> object:
        return v.strip() if isinstance(v, str) else v


class ExternalDocumentLinkRead(APIModel):
    id: str
    source: str
    external_kind: str
    external_no: str
    entity_type: str
    entity_id: str
    created_by: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime


ExternalDocumentLinkListEnvelope = ListEnvelope[ExternalDocumentLinkRead]


ExternalDocumentLinkEnvelope = Envelope[ExternalDocumentLinkRead]


# Why stock moved. `import_override` is reserved for the bulk import finding
# the system count different from the imported count — the difference lands
# as a movement, never as an edit of the item's totals.
InventoryMovementReason = Literal[
    "initial", "import_initial", "import_override", "received", "issued",
    "adjustment", "damaged", "returned", "transfer", "other",
    # the reservation pair: ATP-only rows. `reserved` holds goods for an
    # order before anything ships (stock reservation — available drops, on-hand stays);
    # `reservation_released` gives the hold back (a cancelled order, or
    # post-stock consuming the hold as the goods actually leave)
    "reserved", "reservation_released",
    "production",
]
InventoryItemStatus = Literal["active", "archived"]


class CreateInventoryItemRequest(RequestModel):
    # pointer into the facilities registry, beside the free-text identity
    facility_id: str | None = None
    product_id: str
    sku_id: str | None = None
    facility: str = Field(default="", max_length=100)
    lot_id: str = Field(default="", max_length=64)
    bin_number: str | None = Field(default=None, max_length=64)
    expire_date: date | None = None
    received_at: datetime | None = None
    unit_cost: float | None = Field(default=None, ge=0, le=9_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    status: InventoryItemStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)
    # optional opening balance — lands as the item's first ledger detail,
    # never as a bare number on the item
    initial_quantity: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    initial_reason: InventoryMovementReason = "initial"
    initial_description: str | None = Field(default=None, max_length=500)


class UpdateInventoryItemRequest(RequestModel):
    # deliberately NO quantity fields: totals move only through details —
    # sending quantity_on_hand here is a 422 naming the field
    # the registry pointer may be filled in after the facility is registered
    facility_id: str | None = None
    facility: str | None = Field(default=None, max_length=100)
    lot_id: str | None = Field(default=None, max_length=64)
    bin_number: str | None = Field(default=None, max_length=64)
    expire_date: date | None = None
    received_at: datetime | None = None
    unit_cost: float | None = Field(default=None, ge=0, le=9_999_999.99)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    status: InventoryItemStatus | None = None
    metadata: dict[str, Any] | None = None


class InventoryItemRead(APIModel):
    id: str
    facility_id: str | None = None
    product_id: str
    product_code: str | None = None
    sku_id: str | None = None
    facility: str
    lot_id: str
    bin_number: str | None = None
    expire_date: date | None = None
    received_at: datetime | None = None
    quantity_on_hand: float
    available_to_promise: float
    unit_cost: float | None = None
    currency: str
    status: InventoryItemStatus
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


InventoryItemListEnvelope = ListEnvelope[InventoryItemRead]


InventoryItemEnvelope = Envelope[InventoryItemRead]


class ReserveStockLine(RequestModel):
    inventory_item_id: str
    quantity: float = Field(gt=0, le=9_999_999.99)
    # the order line this hold serves, when the caller knows it
    order_item_id: str | None = None
    description: str | None = Field(default=None, max_length=500)


class ReserveStockRequest(RequestModel):
    lines: list[ReserveStockLine] = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=500)


class ReleaseStockRequest(RequestModel):
    # omitted: every outstanding hold of the order is released
    lines: list[ReserveStockLine] | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=500)


class StockReservationLineRead(APIModel):
    inventory_item_id: str
    detail_id: str
    quantity: float
    available_to_promise: float


class StockReservationRead(APIModel):
    order_id: str
    reason: Literal["reserved", "reservation_released"]
    lines: list[StockReservationLineRead]


StockReservationEnvelope = Envelope[StockReservationRead]


class PostedObjectStockLineRead(APIModel):
    inventory_item_id: str
    detail_id: str
    quantity_on_hand_diff: float
    quantity_on_hand: float


class PostedObjectEntryLineRead(APIModel):
    billing_account_id: str
    entry_id: str
    amount: float
    balance: float


class PostObjectEntriesRead(APIModel):
    object_id: str
    reason: str
    entries_posted_at: datetime
    lines: list[PostedObjectEntryLineRead]


PostObjectEntriesEnvelope = Envelope[PostObjectEntriesRead]


class PostObjectStockRead(APIModel):
    object_id: str
    reason: str
    stock_posted_at: datetime
    lines: list[PostedObjectStockLineRead]


PostObjectStockEnvelope = Envelope[PostObjectStockRead]


class InventoryItemDetailRead(APIModel):
    id: str
    inventory_item_id: str
    # the position's product, read beside its id at answer time
    product_id: str | None = None
    product_name: str | None = None
    sku_code: str | None = None
    # the position's status: `archived` marks the movement as history
    item_status: str | None = None
    quantity_on_hand_diff: float
    available_to_promise_diff: float
    reason: InventoryMovementReason
    description: str | None = None
    sales_order_id: str | None = None
    purchase_order_id: str | None = None
    entity_type: str | None = None
    entity_id: str | None = None
    unit_cost: float | None = None
    effective_at: datetime
    created_by: str | None = None
    created_at: datetime
    custom_fields: dict = Field(
        default_factory=dict,
        validation_alias=AliasChoices("custom_fields", "custom_fields_jsonb"),
        serialization_alias="custom_fields",
    )


InventoryItemDetailListEnvelope = ListEnvelope[InventoryItemDetailRead]


InventoryItemDetailEnvelope = Envelope[InventoryItemDetailRead]


ShipmentDirection = Literal["outbound", "inbound"]


class ShipmentBase(RequestModel):
    # server-allocated SH-NNNNNN when omitted
    shipment_no: str | None = Field(default=None, max_length=64)
    title: str | None = Field(default=None, max_length=200)
    sales_order_id: str | None = None
    purchase_order_id: str | None = None
    facility: str | None = Field(default=None, max_length=100)
    address: str | None = Field(default=None, max_length=500)
    carrier: str | None = Field(default=None, max_length=100)
    tracking_no: str | None = Field(default=None, max_length=100)
    expected_date: date | None = None
    status: str | None = Field(default=None, max_length=30)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


# --- contracts: a file, and the clauses located inside it -------------------


class ContractItemBase(RequestModel):
    line_no: int | None = Field(default=None, ge=1, le=9999)
    product_id: str | None = None
    description: str | None = Field(default=None, max_length=500)
    quantity: float | None = Field(default=None, gt=0, le=99_999_999.9999)
    unit: str | None = Field(default=None, max_length=50)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    delivery_note: str | None = Field(default=None, max_length=500)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _names_something(self) -> "ContractItemBase":
        if self.product_id is None and not (self.description or "").strip():
            raise ValueError("a contract line names a product or describes what is contracted")
        return self


class UpstreamContractReference(RequestModel):
    """A contract that is not ours but governs this one — the agreement
    between our customer and their client that our subcontract serves. A
    reference: it is not listed as a contract, not summed, and has no state.
    `attachment_id` points at a copy in the attachment store."""

    contract_no: str | None = Field(default=None, max_length=100)
    parties: list[str] = Field(default_factory=list, max_length=10)
    signed_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    summary: str | None = Field(default=None, max_length=4000)
    attachment_id: str | None = None


class ContractBase(RequestModel):
    # validated against the tenant's contract_type vocabulary at write
    contract_type: str = Field(default="other", max_length=50)
    vendor_id: str | None = None
    customer_id: str | None = None
    # purchase or sales: follows from vendor_id / customer_id, and is stated
    # when neither is known yet — a factory not yet in master data is still
    # a purchase, and the side decides which desk reads the contract
    side: Literal["purchase", "sales"] | None = None
    # the deal this agreement closes; its parties are copied onto the contract
    opportunity_id: str | None = None
    upstream: UpstreamContractReference | None = None
    counterparty_name_snapshot: str | None = Field(default=None, max_length=200)
    total_amount: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    signed_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    our_signatory: str | None = Field(default=None, max_length=100)
    counterparty_signatory: str | None = Field(default=None, max_length=100)
    employee_id: str | None = None
    parent_contract_id: str | None = None
    summary: str | None = Field(default=None, max_length=10000)
    status: str | None = Field(default=None, max_length=50)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _one_side(self) -> "ContractBase":
        if self.vendor_id and self.customer_id:
            raise ValueError(
                "a contract has one counterparty — vendor_id (purchase side) or "
                "customer_id (sales side), not both"
            )
        if (self.vendor_id and self.side == "sales") or (self.customer_id and self.side == "purchase"):
            raise ValueError(
                "side follows the counterparty — a vendor is the purchase side, a customer the sales side"
            )
        f, t = self.effective_from, self.effective_to
        if f is not None and t is not None and t < f:
            raise ValueError("effective_to must not precede effective_from")
        return self


class CreateContractRequest(ContractBase):
    title: str = Field(min_length=1, max_length=200)
    contract_no: str | None = Field(default=None, max_length=64)
    items: list[ContractItemBase] = Field(default_factory=list, max_length=500)
    # the file(s) the contract IS, and the clauses located inside them — filed
    # with the contract (gap 7). An inline term names its document by
    # `document_index` into this request's `documents`, since no ids exist yet.
    documents: list["InlineContractDocument"] = Field(default_factory=list, max_length=100)
    terms: list["InlineContractTerm"] = Field(default_factory=list, max_length=500)

    @model_validator(mode="after")
    def _has_a_counterparty(self) -> "CreateContractRequest":
        if not self.vendor_id and not self.customer_id:
            if not (self.counterparty_name_snapshot or "").strip():
                raise ValueError(
                    "a contract names its counterparty — a vendor, a customer, or at least "
                    "a name snapshot for one not yet in master data"
                )
            if self.side is None:
                raise ValueError(
                    "a contract naming its counterparty only by snapshot states its side — "
                    "\"purchase\" (we buy) or \"sales\" (we sell)"
                )
        return self


class UpdateContractRequest(partial_model("UpdateContractRequestFields", ContractBase)):
    # vendor/customer/side are the contract's identity: settable only while
    # it names no counterparty yet — linking the vendor a snapshot already
    # described, or correcting the side such a contract was filed on. Once
    # one is linked, a contract for another party is another contract
    title: str | None = Field(default=None, min_length=1, max_length=200)


class CreateContractItemRequest(ContractItemBase):
    contract_id: str


SaveContractItemRow = save_row_model("SaveContractItemRow", ContractItemBase)


class SaveContractLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveContractItemRow] = Field(max_length=500)


UpdateContractItemRequest = partial_model("UpdateContractItemRequest", ContractItemBase)


class ContractItemRead(APIModel):
    id: str
    contract_id: str
    line_no: int | None = None
    product_id: str | None = None
    product_name: str | None = None
    description: str | None = None
    quantity: float | None = None
    unit: str | None = None
    unit_price: float | None = None
    currency: str
    delivery_note: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


class ContractDocumentBase(RequestModel):
    # validated against the tenant's contract_document_type vocabulary
    document_type: str = Field(default="other", max_length=50)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    page_no: int | None = Field(default=None, ge=1, le=99999)
    caption: str | None = Field(default=None, max_length=200)
    # what the agent read out of this file with its own tools; oryh runs no OCR
    extracted_text: str | None = Field(default=None, max_length=2_000_000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class InlineContractDocument(ContractDocumentBase):
    attachment_id: str


class CreateContractDocumentRequest(ContractDocumentBase):
    contract_id: str
    attachment_id: str


UpdateContractDocumentRequest = partial_model("UpdateContractDocumentRequest", ContractDocumentBase)


class ContractDocumentRead(APIModel):
    id: str
    contract_id: str
    attachment_id: str
    filename: str | None = None
    content_type: str | None = None
    size_bytes: int | None = None
    document_type: str
    sort_order: int | None = None
    page_no: int | None = None
    caption: str | None = None
    # present on the single read and the search; lists omit it by default
    extracted_text: str | None = None
    has_text: bool = False
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


class ContractTermBase(RequestModel):
    # validated against the tenant's contract_term_type vocabulary
    term_type: str = Field(max_length=50)
    clause_ref: str | None = Field(default=None, max_length=50)
    title: str | None = Field(default=None, max_length=200)
    # the contract's own words, verbatim — the reading goes in summary
    content: str = Field(min_length=1, max_length=20000)
    summary: str | None = Field(default=None, max_length=2000)
    document_id: str | None = None
    page_no: int | None = Field(default=None, ge=1, le=99999)
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    metadata: dict[str, Any] = Field(default_factory=dict)


class InlineContractTerm(ContractTermBase):
    document_index: int | None = Field(default=None, ge=0, le=99)


class CreateContractTermRequest(ContractTermBase):
    contract_id: str


UpdateContractTermRequest = partial_model("UpdateContractTermRequest", ContractTermBase)


class ContractTermRead(APIModel):
    id: str
    contract_id: str
    term_type: str
    clause_ref: str | None = None
    title: str | None = None
    content: str
    summary: str | None = None
    document_id: str | None = None
    page_no: int | None = None
    sort_order: int | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


class ContractRead(APIModel):
    id: str
    contract_no: str
    title: str
    contract_type: str
    side: str
    vendor_id: str | None = None
    customer_id: str | None = None
    counterparty_name: str | None = None
    counterparty_name_snapshot: str | None = None
    total_amount: float | None = None
    currency: str
    signed_date: date | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    our_signatory: str | None = None
    counterparty_signatory: str | None = None
    employee_id: str | None = None
    parent_contract_id: str | None = None
    opportunity_id: str | None = None
    upstream_jsonb: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices("upstream_jsonb", "upstream"),
        serialization_alias="upstream",
    )
    summary: str | None = None
    status: str
    signed_at: datetime | None = None
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    # present on the single read: what was agreed, the originals, the
    # located clauses grouped by type, and the parties beyond the counterparty
    items: list[ContractItemRead] | None = None
    parties: list["DocumentPartyDetailRead"] | None = None
    # what `POST …/save` takes as expected_revision (header + lines)
    revision: str | None = None
    documents: list[ContractDocumentRead] | None = None
    terms_by_type: dict[str, list[ContractTermRead]] | None = None
    created_at: datetime
    updated_at: datetime


ContractListEnvelope = ListEnvelope[ContractRead]


ContractEnvelope = Envelope[ContractRead]


ContractItemListEnvelope = ListEnvelope[ContractItemRead]


ContractItemEnvelope = Envelope[ContractItemRead]


ContractDocumentListEnvelope = ListEnvelope[ContractDocumentRead]


ContractDocumentEnvelope = Envelope[ContractDocumentRead]


ContractTermListEnvelope = ListEnvelope[ContractTermRead]


ContractTermEnvelope = Envelope[ContractTermRead]


class ContractExecutionRead(APIModel):
    """What has happened under the contract, derived on every call: orders
    placed against it, invoices billed, payments moved — never a stored
    progress figure. Counted: orders from confirmation on, invoices from
    issue on, payments that are paid; nothing voided or cancelled. The
    figures are in the contract's `currency`; documents in any other
    currency are summed apart in `other_currencies`, never added in."""

    contract_id: str
    side: str
    currency: str
    contracted_amount: float | None = None
    orders: int
    ordered_amount: float
    invoices: int
    invoiced_amount: float
    payments: int
    paid_amount: float
    # {currency, orders, ordered_amount, invoices, invoiced_amount, payments,
    # paid_amount} for each currency other than the contract's
    other_currencies: list[dict[str, Any]] = Field(default_factory=list)
    # by product: contracted vs ordered quantity, for the lines that name one
    lines: list[dict[str, Any]]


ContractExecutionEnvelope = Envelope[ContractExecutionRead]


# --- budgets (plan docs/plans/budgets-2026-10-27.md) ----------------------

BudgetDirection = Literal["spend", "income"]
MONEY_MAX = 999_999_999_999.99


def _whole_months(start: date | None, end: date | None) -> None:
    """A budget's period runs from the first of a month to the last day of a
    month: its figures are phased by month, and a half-month would make every
    monthly figure a question."""
    if start is not None and start.day != 1:
        raise ValueError("period_start is the first day of a month")
    if end is not None and (end + timedelta(days=1)).day != 1:
        raise ValueError("period_end is the last day of a month")
    if start is not None and end is not None and end < start:
        raise ValueError("period_end must not precede period_start")


BUDGET_DIMENSIONS = (
    "employee_id",
    "territory_id",
    "customer_id",
    "product_category_id",
    "store_id",
    "sales_channel_id",
)


class BudgetBase(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    direction: BudgetDirection = "spend"
    budget_type: TypeOptionName = "operating"
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    period_start: date
    period_end: date
    owner_employee_id: str | None = None
    description: str | None = Field(default=None, max_length=4000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    # a spend budget for one cost centre: reads that centre's share of what
    # the company budget collects, beside it
    cost_center_id: str | None = None

    @model_validator(mode="after")
    def _months(self) -> "BudgetBase":
        _whole_months(self.period_start, self.period_end)
        return self


class InlineBudgetLine(RequestModel):
    line_code: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    category: TypeOptionName = "other"
    owner_employee_id: str | None = None
    sort_order: int | None = Field(default=None, ge=0, le=9999)
    description: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateBudgetRequest(BudgetBase):
    budget_no: str | None = Field(default=None, max_length=64)
    status: str | None = Field(default=None, max_length=50)
    lines: list[InlineBudgetLine] = Field(default_factory=list, max_length=200)


class UpdateBudgetRequest(partial_model("UpdateBudgetRequestFields", BudgetBase, exclude=("direction",))):
    status: str | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def _months(self) -> "UpdateBudgetRequest":
        _whole_months(self.period_start, self.period_end)
        return self


class BudgetRead(APIModel):
    id: str
    budget_no: str
    name: str
    direction: str
    budget_type: str
    currency: str
    period_start: date
    period_end: date
    owner_employee_id: str | None = None
    status: str
    activated_at: datetime | None = None
    closed_at: datetime | None = None
    description: str | None = None
    cost_center_id: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    # present on the single read
    lines: list["BudgetLineRead"] | None = None


class BudgetLineBase(InlineBudgetLine):
    status: Literal["active", "closed"] = "active"
    period_start: date | None = None
    period_end: date | None = None

    @model_validator(mode="after")
    def _period_order(self) -> "BudgetLineBase":
        if self.period_start is not None and self.period_end is not None and self.period_end < self.period_start:
            raise ValueError("period_end must be on or after period_start")
        return self


class CreateBudgetLineRequest(BudgetLineBase):
    budget_id: str
    # a sub-target: under the sales line, naming exactly one dimension
    parent_line_id: str | None = None
    employee_id: str | None = None
    territory_id: str | None = None
    customer_id: str | None = None
    product_category_id: str | None = None
    store_id: str | None = None
    sales_channel_id: str | None = None

    @model_validator(mode="after")
    def _one_dimension(self) -> "CreateBudgetLineRequest":
        named = [name for name in BUDGET_DIMENSIONS if getattr(self, name)]
        if self.parent_line_id and len(named) != 1:
            raise ValueError(f"a sub-target names exactly one of {', '.join(BUDGET_DIMENSIONS)}")
        if not self.parent_line_id and named:
            raise ValueError(f"{named[0]} splits a sales target — name the sales line as parent_line_id")
        return self


UpdateBudgetLineRequest = partial_model("UpdateBudgetLineRequest", BudgetLineBase, exclude=("line_code",))


class BudgetLineRead(APIModel):
    id: str
    budget_id: str
    line_code: str
    name: str
    category: str
    # whether this line gathers its documents by rule (labour, marketing,
    # sales) or receives only what is tagged to it
    collects: bool = False
    owner_employee_id: str | None = None
    status: str
    sort_order: int | None = None
    description: str | None = None
    # a sub-target's parent and its one dimension
    parent_line_id: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    employee_id: str | None = None
    territory_id: str | None = None
    customer_id: str | None = None
    product_category_id: str | None = None
    store_id: str | None = None
    sales_channel_id: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


class BudgetChangeLineBase(RequestModel):
    # the line by id, or by its code within the change's budget
    budget_line_id: str | None = None
    line_code: str | None = Field(default=None, max_length=64)
    period_month: date
    amount: float = Field(ge=-MONEY_MAX, le=MONEY_MAX)
    line_no: int | None = Field(default=None, ge=1, le=9999)
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _names_a_line(self) -> "BudgetChangeLineBase":
        if not self.budget_line_id and not self.line_code:
            raise ValueError("a change line names its budget line — budget_line_id, or line_code")
        if self.period_month.day != 1:
            raise ValueError("period_month is the first day of a month")
        if self.amount == 0:
            raise ValueError("a change line moves money — amount is not 0")
        return self


class CreateBudgetChangeRequest(RequestModel):
    budget_id: str
    change_type: TypeOptionName = "original"
    employee_id: str
    reason: str = Field(min_length=1, max_length=4000)
    source_budget_id: str | None = None
    # null starts in the machine's initial state; `posted` files and posts in
    # one call, the owner's path (needs budget.manage)
    status: str | None = Field(default=None, max_length=50)
    change_no: str | None = Field(default=None, max_length=64)
    lines: list[BudgetChangeLineBase] = Field(min_length=1, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class UpdateBudgetChangeRequest(RequestModel):
    change_type: TypeOptionName | None = None
    reason: str | None = Field(default=None, min_length=1, max_length=4000)
    status: str | None = Field(default=None, max_length=50)
    custom_fields: dict[str, Any] | None = None


SaveBudgetChangeLineRow = save_row_model("SaveBudgetChangeLineRow", BudgetChangeLineBase)


class SaveBudgetChangeLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveBudgetChangeLineRow] = Field(min_length=1, max_length=2000)


UpdateBudgetChangeLineRequest = partial_model(
    "UpdateBudgetChangeLineRequest", BudgetChangeLineBase,
)


class BudgetChangeLineRead(APIModel):
    id: str
    change_id: str
    line_no: int | None = None
    budget_line_id: str
    period_month: date
    amount: float
    note: str | None = None
    created_at: datetime
    updated_at: datetime


class BudgetChangeRead(APIModel):
    id: str
    change_no: str
    budget_id: str
    change_type: str
    employee_id: str
    reason: str
    status: str
    submitted_at: datetime | None = None
    posted_at: datetime | None = None
    posted_by: str | None = None
    source_budget_id: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    deleted_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    lines: list[BudgetChangeLineRead] | None = None
    revision: str | None = None


class BudgetEntryRead(APIModel):
    id: str
    budget_id: str
    budget_line_id: str
    change_id: str
    change_line_id: str
    entry_type: str
    period_month: date
    amount: float
    created_by: str | None = None
    created_at: datetime


class BudgetImportRow(RequestModel):
    line_code: str = Field(min_length=1, max_length=64)
    name: str | None = Field(default=None, max_length=200)
    category: TypeOptionName | None = None
    period_month: date
    amount: float = Field(gt=0, le=MONEY_MAX)


class BudgetImportRequest(RequestModel):
    """A plan from a spreadsheet the agent parsed: missing lines are created,
    and one change carries every new line-month; a line-month that already
    has a planned amount is `unchanged` when equal and an error when not —
    a different figure is a change with a reason, never an overwrite."""

    employee_id: str
    reason: str = Field(min_length=1, max_length=4000)
    rows: list[BudgetImportRow] = Field(min_length=1, max_length=5000)
    post: bool = False
    dry_run: bool = False


BudgetEnvelope = Envelope[BudgetRead]
BudgetListEnvelope = ListEnvelope[BudgetRead]
BudgetLineEnvelope = Envelope[BudgetLineRead]
BudgetLineListEnvelope = ListEnvelope[BudgetLineRead]
BudgetChangeEnvelope = Envelope[BudgetChangeRead]
BudgetChangeListEnvelope = ListEnvelope[BudgetChangeRead]
BudgetEntryListEnvelope = ListEnvelope[BudgetEntryRead]


class PicklistItemBase(RequestModel):
    line_no: int | None = Field(default=None, ge=1, le=9999)
    product_id: str
    sku_id: str | None = None
    # naming the position is what a picking list is for — required
    inventory_item_id: str
    quantity: float = Field(gt=0, le=9_999_999.99)
    picked_quantity: float | None = Field(default=None, ge=0, le=9_999_999.99)
    description: str | None = Field(default=None, max_length=500)


class PicklistBase(RequestModel):
    sales_order_id: str | None = None
    facility_id: str | None = None
    status: str | None = Field(default=None, max_length=50)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreatePicklistRequest(PicklistBase):
    picklist_no: str | None = Field(default=None, max_length=64)
    items: list[PicklistItemBase] = Field(default_factory=list, max_length=200)


UpdatePicklistRequest = partial_model("UpdatePicklistRequest", PicklistBase)


class CreatePicklistItemRequest(PicklistItemBase):
    picklist_id: str


SavePicklistItemRow = save_row_model("SavePicklistItemRow", PicklistItemBase)


class SavePicklistLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SavePicklistItemRow] = Field(max_length=200)


UpdatePicklistItemRequest = partial_model("UpdatePicklistItemRequest", PicklistItemBase, exclude=("product_id",))


class PicklistItemRead(APIModel):
    id: str
    picklist_id: str
    line_no: int | None = None
    product_id: str
    sku_id: str | None = None
    inventory_item_id: str
    quantity: float
    picked_quantity: float | None = None
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class PicklistRead(APIModel):
    id: str
    picklist_no: str
    sales_order_id: str | None = None
    facility_id: str | None = None
    facility_name: str | None = None
    status: str
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


PicklistItemListEnvelope = ListEnvelope[PicklistItemRead]


PicklistItemEnvelope = Envelope[PicklistItemRead]


PicklistListEnvelope = ListEnvelope[PicklistRead]


PicklistEnvelope = Envelope[PicklistRead]


class ShipmentItemBase(RequestModel):
    line_no: int | None = Field(default=None, ge=1, le=9999)
    product_id: str
    sku_id: str | None = None
    quantity: float = Field(gt=0, le=9_999_999.99)
    # the stock POSITION this line leaves or lands in; omit for drop-ship legs
    inventory_item_id: str | None = None
    description: str | None = Field(default=None, max_length=500)


class CreateShipmentRequest(ShipmentBase):
    direction: ShipmentDirection
    # the picking run this leg fulfils; with no items given, the lines are
    # COPIED from it (picked quantities winning over asked ones)
    picklist_id: str | None = None
    items: list[ShipmentItemBase] = Field(default_factory=list, max_length=200)


class UpdateShipmentRequest(partial_model("UpdateShipmentRequestFields", ShipmentBase, exclude=("shipment_no",))):
    # direction is identity; the order links move only while the leg is
    # editable, like every line write
    pass


class CreateShipmentItemRequest(ShipmentItemBase):
    shipment_id: str


SaveShipmentItemRow = save_row_model("SaveShipmentItemRow", ShipmentItemBase)


class SaveShipmentLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveShipmentItemRow] = Field(max_length=200)


UpdateShipmentItemRequest = partial_model("UpdateShipmentItemRequest", ShipmentItemBase, exclude=("product_id",))


class ShipmentItemRead(APIModel):
    id: str
    shipment_id: str
    line_no: int | None = None
    product_id: str
    sku_id: str | None = None
    quantity: float
    inventory_item_id: str | None = None
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class ShipmentRead(APIModel):
    id: str
    shipment_no: str
    direction: ShipmentDirection
    title: str | None = None
    sales_order_id: str | None = None
    purchase_order_id: str | None = None
    picklist_id: str | None = None
    facility: str | None = None
    address: str | None = None
    carrier: str | None = None
    tracking_no: str | None = None
    expected_date: date | None = None
    status: str
    shipped_at: datetime | None = None
    received_at: datetime | None = None
    stock_posted_at: datetime | None = None
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


class CampaignBase(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    campaign_type: str | None = Field(default=None, max_length=50)
    parent_campaign_id: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    budget: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    actual_cost: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    expected_revenue: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    status: str | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=4000)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateCampaignRequest(CampaignBase):
    employee_id: str
    campaign_no: str | None = Field(default=None, max_length=64)


class UpdateCampaignRequest(partial_model("UpdateCampaignRequestFields", CampaignBase)):
    # campaign_no is the identity; the owner may change (marketing hands over)
    employee_id: str | None = None


class CampaignRead(APIModel):
    id: str
    campaign_no: str
    name: str
    campaign_type: str | None = None
    parent_campaign_id: str | None = None
    employee_id: str
    start_date: date | None = None
    end_date: date | None = None
    budget: float | None = None
    actual_cost: float | None = None
    expected_revenue: float | None = None
    currency: str
    status: str
    description: str | None = None
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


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


class OpportunityItemBase(RequestModel):
    line_no: int | None = Field(default=None, ge=1)
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=200)
    quantity: float = Field(gt=0, le=9_999_999.99)
    unit: str | None = Field(default=None, max_length=50)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateOpportunityItemRequest(OpportunityItemBase):
    opportunity_id: str

    @model_validator(mode="after")
    def _names_a_product(self) -> "CreateOpportunityItemRequest":
        if self.product_id is None and not (self.product_name_snapshot or "").strip():
            raise ValueError("a line names a product — by id, or by name when the catalog has none")
        return self


SaveOpportunityItemRow = save_row_model("SaveOpportunityItemRow", OpportunityItemBase)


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


PartyCarrier = Literal["opportunity", "contract", "project"]


class DocumentPartyBase(RequestModel):
    customer_id: str | None = None
    # the workspace's deal_party_role vocabulary; `contracting` is never a
    # row — it is the carrier's own customer_id, derived on every read
    party_role: str | None = Field(default=None, max_length=50)
    contact_id: str | None = None
    # what was agreed with this party — a commission, a trigger; agents read
    # it, the server never interprets it
    terms: dict[str, Any] | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateDocumentPartyRequest(DocumentPartyBase):
    entity_type: PartyCarrier
    entity_id: str
    customer_id: str
    party_role: str = Field(max_length=50)


UpdateDocumentPartyRequest = partial_model("UpdateDocumentPartyRequest", DocumentPartyBase)


class DocumentPartyRead(APIModel):
    id: str
    entity_type: str
    entity_id: str
    customer_id: str
    party_role: str
    contact_id: str | None = None
    terms_jsonb: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices("terms_jsonb", "terms"),
        serialization_alias="terms",
    )
    remarks: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


class DocumentPartyDetailRead(DocumentPartyRead):
    """A party with names, as a detail read shows it. The contracting party
    is derived from the carrier's customer_id: `id` is None and `derived`
    is True for it, so a reader knows it is not a row to PATCH."""

    id: str | None = None
    derived: bool = False
    customer_name: str | None = None
    contact_name: str | None = None


DocumentPartyListEnvelope = ListEnvelope[DocumentPartyRead]
DocumentPartyEnvelope = Envelope[DocumentPartyRead]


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


class ActivityBase(RequestModel):
    customer_id: str | None = None
    lead_id: str | None = None
    opportunity_id: str | None = None
    contact_id: str | None = None
    activity_type: str = Field(min_length=1, max_length=50)
    occurred_at: datetime
    subject: str = Field(min_length=1, max_length=200)
    content: str | None = Field(default=None, max_length=10000)
    source_text: str | None = Field(default=None, max_length=20000)
    outcome: str | None = Field(default=None, max_length=50)
    next_action: str | None = Field(default=None, max_length=500)
    next_action_at: datetime | None = None
    event_id: str | None = None
    communication_event_id: str | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateActivityRequest(ActivityBase):
    # the writer's own employee unless the credential may act for anyone
    employee_id: str | None = None

    @model_validator(mode="after")
    def _names_a_party(self) -> "CreateActivityRequest":
        if self.customer_id is None and self.lead_id is None and self.opportunity_id is None:
            raise ValueError("an activity hangs off a customer, a lead or an opportunity — at least one")
        return self


class UpdateActivityRequest(RequestModel):
    customer_id: str | None = None
    lead_id: str | None = None
    opportunity_id: str | None = None
    contact_id: str | None = None
    activity_type: str | None = Field(default=None, max_length=50)
    occurred_at: datetime | None = None
    subject: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, max_length=10000)
    source_text: str | None = Field(default=None, max_length=20000)
    outcome: str | None = Field(default=None, max_length=50)
    next_action: str | None = Field(default=None, max_length=500)
    next_action_at: datetime | None = None
    event_id: str | None = None
    communication_event_id: str | None = None
    custom_fields: dict[str, Any] | None = None


class ActivityRead(APIModel):
    id: str
    customer_id: str | None = None
    lead_id: str | None = None
    opportunity_id: str | None = None
    contact_id: str | None = None
    employee_id: str
    activity_type: str
    occurred_at: datetime
    subject: str
    content: str | None = None
    source_text: str | None = None
    outcome: str | None = None
    next_action: str | None = None
    next_action_at: datetime | None = None
    event_id: str | None = None
    communication_event_id: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


ActivityListEnvelope = ListEnvelope[ActivityRead]
ActivityEnvelope = Envelope[ActivityRead]


class EventBase(RequestModel):
    subject: str = Field(min_length=1, max_length=200)
    event_type: str | None = Field(default=None, max_length=50)
    customer_id: str | None = None
    lead_id: str | None = None
    opportunity_id: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    location: str | None = Field(default=None, max_length=300)
    status: str | None = Field(default=None, max_length=50)
    description: str | None = Field(default=None, max_length=4000)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateEventRequest(EventBase):
    employee_id: str | None = None
    event_no: str | None = Field(default=None, max_length=64)


UpdateEventRequest = partial_model("UpdateEventRequest", EventBase)


class EventRead(APIModel):
    id: str
    event_no: str
    subject: str
    event_type: str | None = None
    employee_id: str
    customer_id: str | None = None
    lead_id: str | None = None
    opportunity_id: str | None = None
    starts_at: datetime
    ends_at: datetime | None = None
    location: str | None = None
    status: str
    description: str | None = None
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


EventListEnvelope = ListEnvelope[EventRead]
EventEnvelope = Envelope[EventRead]


class LogEventRequest(RequestModel):
    """What the held event produced, for the activity logged from it."""

    subject: str | None = Field(default=None, max_length=200)
    content: str | None = Field(default=None, max_length=10000)
    source_text: str | None = Field(default=None, max_length=20000)
    outcome: str | None = Field(default=None, max_length=50)
    next_action: str | None = Field(default=None, max_length=500)
    next_action_at: datetime | None = None


class CreateEventParticipantRequest(RequestModel):
    event_id: str
    employee_id: str | None = None
    contact_id: str | None = None
    response: str | None = Field(default=None, max_length=50)
    remarks: str | None = Field(default=None, max_length=2000)
    metadata_jsonb: dict[str, Any] = Field(
        default_factory=dict,
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )

    @model_validator(mode="after")
    def _one_person(self) -> "CreateEventParticipantRequest":
        if (self.employee_id is None) == (self.contact_id is None):
            raise ValueError("a participant is one of our people OR one of the customer's — name exactly one")
        return self


class UpdateEventParticipantRequest(RequestModel):
    response: str | None = Field(default=None, max_length=50)
    remarks: str | None = Field(default=None, max_length=2000)
    metadata_jsonb: dict[str, Any] | None = Field(
        default=None,
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )


class EventParticipantRead(APIModel):
    id: str
    event_id: str
    employee_id: str | None = None
    contact_id: str | None = None
    response: str | None = None
    remarks: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


EventParticipantListEnvelope = ListEnvelope[EventParticipantRead]
EventParticipantEnvelope = Envelope[EventParticipantRead]


class CommunicationEventBase(RequestModel):
    channel: str = Field(min_length=1, max_length=50)
    direction: Literal["inbound", "outbound"]
    subject: str | None = Field(default=None, max_length=500)
    body: str | None = Field(default=None, max_length=100000)
    from_address: str | None = Field(default=None, max_length=320)
    to_addresses: list[str] = Field(default_factory=list, max_length=100)
    cc_addresses: list[str] = Field(default_factory=list, max_length=100)
    occurred_at: datetime
    message_id: str | None = Field(default=None, max_length=255)
    thread_id: str | None = Field(default=None, max_length=255)
    customer_id: str | None = None
    lead_id: str | None = None
    opportunity_id: str | None = None
    contact_id: str | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateCommunicationEventRequest(CommunicationEventBase):
    employee_id: str | None = None

    @model_validator(mode="after")
    def _names_a_party(self) -> "CreateCommunicationEventRequest":
        if all(v is None for v in (self.customer_id, self.lead_id, self.opportunity_id, self.contact_id)):
            raise ValueError("a message names who it was with — a customer, a lead, an opportunity or a contact")
        return self


UpdateCommunicationEventRequest = partial_model("UpdateCommunicationEventRequest", CommunicationEventBase, exclude=("channel", "direction", "from_address", "to_addresses", "cc_addresses", "occurred_at", "message_id"))


class CommunicationEventRead(APIModel):
    id: str
    channel: str
    direction: str
    subject: str | None = None
    body: str | None = None
    from_address: str | None = None
    to_addresses: list[str]
    cc_addresses: list[str]
    occurred_at: datetime
    message_id: str | None = None
    thread_id: str | None = None
    employee_id: str | None = None
    customer_id: str | None = None
    lead_id: str | None = None
    opportunity_id: str | None = None
    contact_id: str | None = None
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


CommunicationEventListEnvelope = ListEnvelope[CommunicationEventRead]
CommunicationEventEnvelope = Envelope[CommunicationEventRead]


class LeadBase(RequestModel):
    company_name: str | None = Field(default=None, max_length=200)
    contact_name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=50)
    wechat: str | None = Field(default=None, max_length=100)
    email: str | None = Field(default=None, max_length=320)
    source: str | None = Field(default=None, max_length=100)
    campaign_id: str | None = None
    geo_id: str | None = None
    # who introduced it: a customer on file and, when known, the person there
    referrer_customer_id: str | None = None
    referrer_contact_id: str | None = None
    status: str | None = Field(default=None, max_length=50)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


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


class LeadRead(APIModel):
    id: str
    lead_no: str
    company_name: str | None = None
    contact_name: str | None = None
    phone: str | None = None
    wechat: str | None = None
    email: str | None = None
    source: str | None = None
    campaign_id: str | None = None
    geo_id: str | None = None
    referrer_customer_id: str | None = None
    referrer_contact_id: str | None = None
    employee_id: str
    status: str
    converted_customer_id: str | None = None
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


LeadListEnvelope = ListEnvelope[LeadRead]


LeadEnvelope = Envelope[LeadRead]


class OpportunityBase(RequestModel):
    customer_id: str | None = None
    customer_name_snapshot: str | None = Field(default=None, max_length=200)
    lead_id: str | None = None
    campaign_id: str | None = None
    probability: int | None = Field(default=None, ge=0, le=100)
    lost_reason: str | None = Field(default=None, max_length=50)
    competitor: str | None = Field(default=None, max_length=200)
    source: str | None = Field(default=None, max_length=100)
    expected_amount: float | None = Field(default=None, ge=0, le=999_999_999_999.99)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    expected_close_date: date | None = None
    status: str | None = Field(default=None, max_length=50)
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateOpportunityRequest(OpportunityBase):
    employee_id: str
    title: str = Field(min_length=1, max_length=200)
    opportunity_no: str | None = Field(default=None, max_length=64)


class UpdateOpportunityRequest(partial_model("UpdateOpportunityRequestFields", OpportunityBase)):
    # employee_id and opportunity_no are identity; closed_at is the
    # transition's stamp, never a field edit
    title: str | None = Field(default=None, min_length=1, max_length=200)


class OpportunityRead(APIModel):
    id: str
    opportunity_no: str
    title: str
    customer_id: str | None = None
    customer_name_snapshot: str | None = None
    lead_id: str | None = None
    campaign_id: str | None = None
    probability: int | None = None
    lost_reason: str | None = None
    competitor: str | None = None
    source: str | None = None
    employee_id: str
    expected_amount: float | None = None
    currency: str
    expected_close_date: date | None = None
    status: str
    closed_at: datetime | None = None
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


OpportunityListEnvelope = ListEnvelope[OpportunityRead]


OpportunityEnvelope = Envelope[OpportunityRead]


FinAccountStatus = Literal["active", "archived"]


FinAccountTransType = Literal[
    "adjustment", "deposit", "fee", "interest", "opening", "refund",
    "transfer_in", "transfer_out", "withdrawal",
]


class FinAccountBase(RequestModel):
    institution: str | None = Field(default=None, max_length=200)
    account_number: str | None = Field(default=None, max_length=64)
    # validated against the tenant's `fin_account_type` vocabulary at write
    account_type: str = Field(default="bank", max_length=50)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    status: FinAccountStatus = "active"
    remarks: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateFinAccountRequest(FinAccountBase):
    name: str = Field(min_length=1, max_length=200)
    # lands as the register's FIRST row (trans_type `opening`) — the balance
    # column is derived and nothing ever edits it
    opening_balance: float | None = Field(default=None, le=9_999_999_999.99, ge=-9_999_999_999.99)
    opening_date: date | None = None


class UpdateFinAccountRequest(partial_model("UpdateFinAccountRequestFields", FinAccountBase)):
    # no balance field on purpose: the register is the only way money moves
    name: str | None = Field(default=None, min_length=1, max_length=200)


class FinAccountRead(APIModel):
    id: str
    name: str
    institution: str | None = None
    account_number: str | None = None
    account_type: str
    currency: str
    current_balance: float
    status: FinAccountStatus
    remarks: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


FinAccountListEnvelope = ListEnvelope[FinAccountRead]


FinAccountEnvelope = Envelope[FinAccountRead]


class _FinTransAmounts(RequestModel):
    @model_validator(mode="after")
    def _money_holds_together(self):
        amount = getattr(self, "amount", None)
        if amount is not None and amount == 0:
            raise ValueError("a zero movement is not a movement — the register refuses it")
        gross, fee = getattr(self, "gross_amount", None), getattr(self, "fee_amount", None)
        if gross is not None and fee is not None and amount is not None:
            if round(gross - fee, 2) != round(amount, 2):
                raise ValueError(
                    f"amount must equal gross_amount - fee_amount "
                    f"({gross} - {fee} = {round(gross - fee, 2)}, not {amount})"
                )
        return self


class CreateFinAccountTransRequest(_FinTransAmounts):
    fin_account_id: str
    # omitted -> derived from the sign (deposit / withdrawal); state it for
    # fees, interest, transfers, refunds, adjustments
    trans_type: FinAccountTransType | None = None
    amount: float = Field(ge=-9_999_999_999.99, le=9_999_999_999.99)
    gross_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    fee_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    trans_date: date | None = None
    counterparty: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    reference_no: str | None = Field(default=None, max_length=128)
    payment_id: str | None = None
    entity_type: str | None = Field(default=None, max_length=50)
    entity_id: str | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class LinkFinAccountTransRequest(RequestModel):
    """The ONLY writable part of a register row after it lands: the
    reconciliation links. Everything else is the bank's fact — a wrong one is
    corrected by a counter-entry, and any other field here is a 422 by the
    strict-request rule, which is the immutability teaching itself."""

    payment_id: str | None = None
    # a batch: the reference_no the settled payments share (payroll run,
    # payment run) — the members must sum to this line exactly
    payment_reference_no: str | None = Field(default=None, max_length=100)
    entity_type: str | None = Field(default=None, max_length=50)
    entity_id: str | None = None


class FinAccountTransRead(APIModel):
    id: str
    fin_account_id: str
    trans_type: str
    amount: float
    gross_amount: float | None = None
    fee_amount: float | None = None
    trans_date: date | None = None
    counterparty: str | None = None
    description: str | None = None
    reference_no: str | None = None
    payment_id: str | None = None
    payment_reference_no: str | None = None
    # the account's status: `archived` marks the line as history
    account_status: str | None = None
    # derived on the link write: how many payments the batch link settles,
    # and what they sum to (equal to |amount| by construction)
    payments_settled: int | None = None
    payments_total: float | None = None
    entity_type: str | None = None
    entity_id: str | None = None
    created_by: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime


FinAccountTransListEnvelope = ListEnvelope[FinAccountTransRead]


FinAccountTransEnvelope = Envelope[FinAccountTransRead]


class BulkFinAccountTransRow(_FinTransAmounts):
    trans_date: date | None = None
    amount: float = Field(ge=-9_999_999_999.99, le=9_999_999_999.99)
    trans_type: FinAccountTransType | None = None
    gross_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    fee_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    counterparty: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    reference_no: str | None = Field(default=None, max_length=128)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class BulkFinAccountTransImportRequest(RequestModel):
    fin_account_id: str
    rows: list[BulkFinAccountTransRow] = Field(min_length=1, max_length=500)
    dry_run: bool = False
    on_error: Literal["abort", "skip"] = "abort"


ShipmentListEnvelope = ListEnvelope[ShipmentRead]


ShipmentEnvelope = Envelope[ShipmentRead]


ShipmentItemListEnvelope = ListEnvelope[ShipmentItemRead]


ShipmentItemEnvelope = Envelope[ShipmentItemRead]


class PostedStockLineRead(BaseModel):
    shipment_item_id: str
    inventory_item_id: str | None = None
    quantity_on_hand_diff: float | None = None
    # how much of this line's quantity was covered by a standing reservation
    # for the same (position, order) — released in the same posting, so ATP
    # is not deducted twice for goods already held
    reservation_released: float | None = None
    outcome: Literal["posted", "skipped_no_position"]


class PostShipmentStockRead(APIModel):
    shipment_id: str
    stock_posted_at: datetime
    lines: list[PostedStockLineRead]


PostShipmentStockEnvelope = Envelope[PostShipmentStockRead]


class BulkInventoryRow(RequestModel):
    """One stock-take line. Matches products by the tenant's own code, the
    stock position by (product-or-sku, facility, lot). `quantity` is what the
    person counted — the import records the DIFFERENCE from the system count
    as a ledger detail (`import_override`), never an edit of the item."""

    product_code: str = Field(min_length=1, max_length=64)
    sku_code: str | None = Field(default=None, max_length=64)
    facility: str = Field(default="", max_length=100)
    lot_id: str = Field(default="", max_length=64)
    quantity: float = Field(ge=-9_999_999.99, le=9_999_999.99)
    bin_number: str | None = Field(default=None, max_length=64)
    expire_date: date | None = None
    unit_cost: float | None = Field(default=None, ge=0, le=9_999_999.99)
    description: str | None = Field(default=None, max_length=500)


class BulkInventoryUpsertRequest(RequestModel):
    rows: list[BulkInventoryRow] = Field(min_length=1, max_length=BULK_MAX_ROWS)
    dry_run: bool = False
    on_error: Literal["abort", "skip"] = "abort"


class ResourceBase(RequestModel):
    resource_type: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, max_length=200)
    code: str | None = Field(default=None, max_length=64)
    location: str | None = Field(default=None, max_length=200)
    capacity: int | None = Field(default=None, ge=1)
    booking_mode: BookingMode = "exclusive"
    max_quantity: int | None = Field(default=None, ge=1)
    status: ResourceStatus = "active"
    metadata: dict[str, Any] = Field(default_factory=dict)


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


class TenantBase(RequestModel):
    name: str | None = Field(default=None, max_length=200)
    status: TenantStatus = "active"


class CreateTenantRequest(TenantBase):
    name: str = Field(max_length=200)
    initial_api_key_label: str | None = Field(default="default", max_length=200)


class TenantRead(APIModel):
    id: str
    name: str
    email_domain: str | None = None
    slug: str | None = None
    status: TenantStatus
    # Whether ORYH's hosted flow runner may advance this company's workflows.
    # Platform-set; the tenant's own per-family switch is FlowSubscription.enabled.
    flow_runner_enabled: bool = True
    created_at: datetime
    updated_at: datetime | None = None


class ApiKeyRead(APIModel):
    id: str
    tenant_id: str
    label: str | None = None
    user_id: str | None = None
    role: str
    # Tenant-level keys only: `tenant_service` is the tenant's own automation
    # credential, `hosted_flow_agent` is the platform-issued principal ORYH
    # operates. Read-only to tenants — issuance is a platform action.
    principal_kind: PrincipalKind = PRINCIPAL_TENANT_SERVICE
    # Present only on a hosted principal, where "what may this key do" is a
    # question the customer is owed a literal answer to. A tenant's own service
    # key has no grant set to report — it bypasses the permission layer — and a
    # user-bound key follows its owner's live role, reported by GET /auth/me.
    permissions: list[str] | None = None
    is_active: bool

    @field_validator("principal_kind", mode="before")
    @classmethod
    def default_unset_principal_kind(cls, value):
        # A key with nothing recorded is a tenant service key — the same rule
        # the migration backfills with, applied to rows read before it ran and
        # to instances not yet flushed (the column default is an INSERT default).
        return PRINCIPAL_TENANT_SERVICE if value is None else value

    @model_validator(mode="after")
    def describe_hosted_principal(self):
        # Derived, never stored. The default when the caller supplied nothing;
        # the key routes fill in the tenant's `hosted_flow_agent` role, which
        # is what the permission layer enforces.
        if self.principal_kind == PRINCIPAL_HOSTED_FLOW_AGENT and not self.permissions:
            self.permissions = sorted(HOSTED_FLOW_AGENT_PERMISSIONS)
        return self
    user_name: str | None = None
    user_email: str | None = None
    user_status: UserStatus | None = None
    # This is distinct from ``is_active``: an enabled user-bound key is still
    # unusable when its owner is disabled or no longer exists.
    effective_active: bool | None = None
    # Only usable keys have an effective role. User-bound keys follow the
    # active owner's current role; service keys use the role stored on the key.
    effective_role: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


ApiKeyListEnvelope = ListEnvelope[ApiKeyRead]


ApiKeyEnvelope = Envelope[ApiKeyRead]


class ApiKeyOwnerRead(APIModel):
    id: str
    name: str | None = None
    email: str
    role: str
    employee_id: str | None = None
    status: Literal["active"]


ApiKeyOwnerListEnvelope = ListEnvelope[ApiKeyOwnerRead]


class CreateApiKeyRequest(RequestModel):
    label: str | None = Field(default="default", max_length=200)
    user_id: str | None = None


class UpdateApiKeyRequest(RequestModel):
    label: str | None = Field(default=None, max_length=200)
    is_active: bool | None = None


class CreateTenantResponse(BaseModel):
    tenant: TenantRead
    api_key: ApiKeyRead
    plain_text_api_key: str


class CreateApiKeyResponse(BaseModel):
    api_key: ApiKeyRead
    plain_text_api_key: str


CreateApiKeyEnvelope = Envelope[CreateApiKeyResponse]


def _validated_email(value: str) -> str:
    return normalize_email_address(value)


class RegisterRequest(RequestModel):
    company_name: str = Field(min_length=2, max_length=200)
    email: str = Field(max_length=320)
    password: str = Field(min_length=8, max_length=200)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _validated_email(value)

    @field_validator("company_name")
    @classmethod
    def normalize_company_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("company name is too short")
        return normalized


class VerifyEmailRequest(RequestModel):
    token: str = Field(max_length=200)


class LoginRequest(RequestModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=200)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class DeviceStartRequest(RequestModel):
    # shown verbatim on the browser approval page so the person can tell
    # which agent is asking
    client_name: str | None = Field(default=None, max_length=200)


class DeviceTokenRequest(RequestModel):
    device_code: str = Field(max_length=200)


class SendNotificationRequest(RequestModel):
    """One work event, to one employee.

    No recipient address and no message body: the server resolves the first
    from the employee record and assembles the second. See
    app/api/notifications.py for why both are withheld from the caller.
    """

    employee_id: str
    event: str = Field(max_length=20)
    # Optional once `todo_ids` name the work: the todos' own titles are the
    # message then, and the caller has nothing to add that they do not say.
    title: str | None = Field(default=None, max_length=200)
    # The approver's own words, carried verbatim. Optional because an approval
    # rarely needs one and a return always does.
    detail: str | None = Field(default=None, max_length=4000)
    actor_name: str | None = Field(default=None, max_length=200)
    # What the message is about, for the audit trail's sake.
    entity_type: str | None = Field(default=None, max_length=50)
    entity_id: str | None = None
    # Checked to belong to this employee when given, so a link never points at
    # somebody else's queue item.
    todo_id: str | None = None
    # Everything one run assigned to this person, in one message. The rule is
    # one mail per recipient per run: the link goes to their queue, not to an
    # item, so thirteen payslips are one "13 items await you", never thirteen
    # mails — and never one mail with twelve of them squeezed into `title`,
    # which is what an agent improvised before this list existed.
    todo_ids: list[str] | None = Field(default=None, max_length=50)

    @model_validator(mode="after")
    def name_the_work(self):
        if self.todo_id and self.todo_ids is None:
            self.todo_ids = [self.todo_id]
        if not self.title and not self.todo_ids:
            raise ValueError("title is required unless todo_ids name the work")
        return self


class TokenRefreshRequest(RequestModel):
    refresh_token: str = Field(max_length=200)


class UserRead(APIModel):
    id: str
    tenant_id: str
    email: str
    name: str | None = None
    role: UserRole
    employee_id: str | None = None
    status: UserStatus
    invitation_pending: bool
    email_verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime | None = None


UserListEnvelope = ListEnvelope[UserRead]


UserEnvelope = Envelope[UserRead]


class DisplayNameResolveRequest(RequestModel):
    employee_ids: list[str] = Field(default_factory=list)
    actor_labels: list[str] = Field(default_factory=list)

    @field_validator("employee_ids", "actor_labels", mode="before")
    @classmethod
    def deduplicate_bounded_values(cls, value):
        if value is None:
            return []
        if not isinstance(value, list):
            return value
        # Reject an oversized raw collection before doing any de-duplication.
        # Besides making the API contract unambiguous, this keeps validation
        # linear even for an adversarial request full of unique values.
        if len(value) > 200:
            raise ValueError("at most 200 values are allowed")
        unique = []
        seen: set[str] = set()
        for item in value:
            # Let Pydantic produce the normal item-level validation error for
            # non-string JSON values instead of trying to hash them here.
            if not isinstance(item, str):
                return value
            if item not in seen:
                seen.add(item)
                unique.append(item)
        return unique


class DisplayNameResolutionRead(BaseModel):
    employees: dict[str, str]
    actors: dict[str, str]
    # Structural identity beside the display string, keyed by the same actor
    # label. Only principals that are more than a tenant-issued key appear here,
    # so a console can badge ORYH's hosted agent from the kind rather than from
    # text a tenant could have typed into a key label.
    actor_kinds: dict[str, PrincipalKind] = Field(default_factory=dict)


DisplayNameResolutionEnvelope = Envelope[DisplayNameResolutionRead]


class InvitationUserRead(UserRead):
    # Returned only by the console email backend, where no real email is
    # delivered. SMTP responses omit it so one-time tokens are never exposed
    # by the production API.
    invitation_url: str | None = None
    # The invitation is committed before delivery is attempted, so a mail
    # outage used to surface as a 500 on a request that had in fact created the
    # user and the token — the caller could not tell which half happened, and
    # retrying created nothing. False means: this invitation exists and the
    # person has not been told. Same contract `PasswordResetEmailRead` keeps.
    email_sent: bool = True


InvitationUserEnvelope = Envelope[InvitationUserRead]


class PasswordResetEmailRead(BaseModel):
    user: UserRead
    email_sent: bool


PasswordResetEmailEnvelope = Envelope[PasswordResetEmailRead]


class PasswordResetRequest(RequestModel):
    email: str = Field(max_length=320)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _validated_email(value)


class PasswordResetRequestRead(BaseModel):
    message: str


PasswordResetRequestEnvelope = Envelope[PasswordResetRequestRead]


class SessionResponse(BaseModel):
    session_token: str
    expires_at: datetime
    user: UserRead


class VerifyEmailResponse(BaseModel):
    tenant: TenantRead
    user: UserRead
    api_key: ApiKeyRead
    plain_text_api_key: str
    session_token: str


class PendingRegistrationRead(APIModel):
    id: str
    company_name: str
    email: str
    # None for a personal-mailbox registration: it claims no company domain.
    email_domain: str | None = None
    status: RegistrationStatus
    expires_at: datetime
    verification_sent_at: datetime
    verified_at: datetime | None = None
    reviewed_at: datetime | None = None
    reviewed_by: str | None = None
    rejection_reason: str | None = None
    tenant_id: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class CreateEnterprisePilotApplicationRequest(RequestModel):
    company_name: str = Field(min_length=2, max_length=200)
    email: str = Field(max_length=320)
    company_size: EnterprisePilotCompanySize
    agents: list[EnterprisePilotAgent] = Field(min_length=1, max_length=5)
    other_agents: str | None = Field(default=None, max_length=500)
    agent_management: EnterprisePilotAgentManagement
    weekly_active_agent_users: int | None = Field(default=None, ge=0, le=1_000_000)
    workflows: list[EnterprisePilotWorkflow] = Field(min_length=1, max_length=7)
    other_workflow: str | None = Field(default=None, max_length=500)
    agent_write_readiness: EnterprisePilotWriteReadiness
    executive_sponsor_role: str | None = Field(default=None, max_length=200)
    pilot_timing: EnterprisePilotTiming
    notes: str | None = Field(default=None, max_length=2000)
    privacy_accepted: Literal[True]

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _validated_email(value)

    @field_validator("company_name")
    @classmethod
    def normalize_company_name(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if len(normalized) < 2:
            raise ValueError("company name is too short")
        return normalized

    @field_validator("agents", "workflows")
    @classmethod
    def deduplicate_choices(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(values))

    @field_validator(
        "other_agents",
        "other_workflow",
        "executive_sponsor_role",
        "notes",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(cls, value):
        if value is None:
            return None
        normalized = " ".join(str(value).split())
        return normalized or None

    @model_validator(mode="after")
    def require_other_details(self):
        if "Other" in self.agents and not self.other_agents:
            raise ValueError("describe the other agent runtime")
        if "Other" in self.workflows and not self.other_workflow:
            raise ValueError("describe the other workflow")
        return self


class EnterprisePilotApplicationRead(APIModel):
    id: str
    company_name: str
    email: str
    email_domain: str
    company_size: EnterprisePilotCompanySize
    agents: list[EnterprisePilotAgent] = Field(validation_alias="agents_jsonb")
    other_agents: str | None = None
    agent_management: EnterprisePilotAgentManagement
    weekly_active_agent_users: int | None = None
    workflows: list[EnterprisePilotWorkflow] = Field(validation_alias="workflows_jsonb")
    other_workflow: str | None = None
    agent_write_readiness: EnterprisePilotWriteReadiness
    executive_sponsor_role: str | None = None
    pilot_timing: EnterprisePilotTiming
    notes: str | None = None
    privacy_policy_version: str
    privacy_accepted_at: datetime
    acknowledgement_sent_at: datetime | None = None
    status: EnterprisePilotApplicationStatus
    reviewed_at: datetime | None = None
    reviewed_by: str | None = None
    review_note: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


class CreateEnterprisePilotApplicationResponse(BaseModel):
    application: EnterprisePilotApplicationRead
    acknowledgement_email_sent: bool


class ReviewEnterprisePilotApplicationRequest(RequestModel):
    status: EnterprisePilotReviewStatus
    note: str | None = Field(default=None, max_length=1000)

    @field_validator("note", mode="before")
    @classmethod
    def normalize_note(cls, value):
        if value is None:
            return None
        normalized = " ".join(str(value).split())
        return normalized or None

    @model_validator(mode="after")
    def require_rejection_reason(self):
        if self.status == "rejected" and not self.note:
            raise ValueError("a rejection reason is required")
        return self


class ReviewEnterprisePilotApplicationResponse(BaseModel):
    application: EnterprisePilotApplicationRead
    notification_email_sent: bool


EnterprisePilotApplicationListEnvelope = ListEnvelope[EnterprisePilotApplicationRead]
CreateEnterprisePilotApplicationEnvelope = Envelope[CreateEnterprisePilotApplicationResponse]
ReviewEnterprisePilotApplicationEnvelope = Envelope[ReviewEnterprisePilotApplicationResponse]


class RegistrationVerificationResponse(BaseModel):
    registration: PendingRegistrationRead
    message: str


RegistrationVerificationEnvelope = Envelope[RegistrationVerificationResponse]


VerifyEmailEnvelope = Envelope[VerifyEmailResponse]


PendingRegistrationListEnvelope = ListEnvelope[PendingRegistrationRead]


class RejectRegistrationRequest(RequestModel):
    reason: str = Field(min_length=2, max_length=500)

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        return " ".join(value.split())


class ReviewRegistrationResponse(BaseModel):
    registration: PendingRegistrationRead
    tenant: TenantRead | None = None
    admin_user: UserRead | None = None
    email_sent: bool


ReviewRegistrationEnvelope = Envelope[ReviewRegistrationResponse]


class InviteUserRequest(RequestModel):
    email: str = Field(max_length=320)
    name: str | None = Field(default=None, max_length=200)
    role: UserRole = "member"
    employee_id: str | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _validated_email(value)


class AcceptInvitationRequest(RequestModel):
    token: str = Field(max_length=200)
    password: str = Field(min_length=8, max_length=200)
    name: str | None = Field(default=None, max_length=200)


class UpdateUserRequest(RequestModel):
    name: str | None = Field(default=None, max_length=200)
    # login identifier; like invitations, exempt from the corporate-domain
    # check (external collaborators). Uniqueness enforced in the endpoint.
    email: str | None = Field(default=None, max_length=320)
    role: UserRole | None = None
    status: Literal["active", "disabled"] | None = None
    employee_id: str | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        return _validated_email(value) if value is not None else None


class EmployeeBase(RequestModel):
    employee_code: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, max_length=200)
    email: str | None = Field(default=None, max_length=320)
    timezone: str | None = Field(default=None, max_length=100)
    # employment start date — what length of service is measured from, and therefore what a leave
    # entitlement is computed against. Null means nobody stated it, which an
    # agent should ask about rather than guess around.
    hire_date: date | None = None
    status: EmployeeStatus = "active"
    # the home cost centre: what this person's spending books against
    cost_center_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateEmployeeRequest(EmployeeBase):
    name: str = Field(max_length=200)


class UpdateEmployeeRequest(EmployeeBase):
    pass


class EmployeeRead(APIModel):
    id: str
    employee_code: str | None = None
    name: str
    email: str | None = None
    timezone: str | None = None
    hire_date: date | None = None
    status: EmployeeStatus
    cost_center_id: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None


EmployeeListEnvelope = ListEnvelope[EmployeeRead]


EmployeeEnvelope = Envelope[EmployeeRead]


class RoleRead(APIModel):
    id: str
    tenant_id: str
    name: str
    title: str | None = None
    description: str | None = None
    permissions_jsonb: list[str] = Field(
        validation_alias=AliasChoices("permissions_jsonb", "permissions"),
        serialization_alias="permissions",
    )
    is_system: bool
    # how many active people hold it. `$oryh-access-admin` must state the
    # headcount before widening or narrowing a role, and deriving it needed a
    # second call plus users.manage — a mandated sentence nobody could afford
    # to say correctly.
    user_count: int = 0
    created_at: datetime
    updated_at: datetime | None = None


RoleListEnvelope = ListEnvelope[RoleRead]


RoleEnvelope = Envelope[RoleRead]


class CreateRoleRequest(RequestModel):
    name: str = Field(max_length=50, pattern=r"^[a-z0-9_]+$")
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    permissions: list[str] = Field(default_factory=list)


class UpdateRoleRequest(RequestModel):
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    permissions: list[str] | None = None


class CapabilityRead(APIModel):
    id: str
    name: str
    kind: Literal["system", "custom"]
    title: str | None = None
    description: str | None = None
    scopable: bool
    # the API collections this capability governs (paths under /api/v1,
    # without the prefix); a scopable verb names its object type after the
    # colon instead
    collections: list[str] = Field(default_factory=list)
    created_at: datetime


class CapabilityCatalog(BaseModel):
    capabilities: list[CapabilityRead]
    object_types: list[str]


CapabilityCatalogEnvelope = Envelope[CapabilityCatalog]


CapabilityEnvelope = Envelope[CapabilityRead]


class CreateCapabilityRequest(RequestModel):
    name: str = Field(max_length=100, pattern=r"^[a-z0-9_.]+$")
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class TypeOptionRead(APIModel):
    id: str
    family: str
    name: str
    kind: Literal["system", "custom"]
    title: str | None = None
    description: str | None = None
    status: Literal["active", "archived"]
    created_at: datetime
    updated_at: datetime


class CreateTypeOptionRequest(RequestModel):
    family: str
    name: TypeOptionName
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class UpdateTypeOptionRequest(RequestModel):
    # status is editable on BOTH kinds (archiving a shipped value is the
    # tenant's call); title/description only on custom rows — system rows'
    # wording follows the catalog and would be overwritten on deploy
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: Literal["active", "archived"] | None = None


TypeOptionEnvelope = Envelope[TypeOptionRead]


TypeOptionListEnvelope = ListEnvelope[TypeOptionRead]


class PlatformAdminRead(APIModel):
    id: str
    email: str
    name: str | None = None
    status: Literal["active", "disabled"]
    created_at: datetime
    updated_at: datetime | None = None


class CreatePlatformAdminRequest(RequestModel):
    email: str = Field(max_length=320)
    password: str = Field(min_length=8, max_length=200)
    name: str | None = Field(default=None, max_length=200)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _validated_email(value)


class AdminSessionResponse(BaseModel):
    session_token: str
    expires_at: datetime
    admin: PlatformAdminRead


class RegistrationPolicyRead(APIModel):
    """The service-wide switch on who may self-register. On, only a corporate
    mailbox may open a company; off, any deliverable address may, and a
    personal one claims no company domain."""

    require_corporate_email: bool
    updated_at: datetime | None = None
    updated_by: str | None = None


class UpdateRegistrationPolicyRequest(RequestModel):
    require_corporate_email: bool


class RegistrationPolicyEnvelope(BaseModel):
    data: RegistrationPolicyRead


class UpdateTenantAdminRequest(RequestModel):
    name: str | None = Field(default=None, max_length=200)
    status: TenantStatus | None = None
    flow_runner_enabled: bool | None = None


class CreateTenantAdminRequest(RequestModel):
    """Platform-operator tenant provisioning: a tenant is never created
    without its first tenant admin. An initial password is generated and
    emailed to the admin; it is never returned in the API response."""

    name: str = Field(max_length=200)
    admin_email: str = Field(max_length=320)
    admin_name: str | None = Field(default=None, max_length=200)
    # The company's own domain, when the first admin's mailbox does not carry
    # it — an external consultant setting the workspace up, say. Omitted, the
    # domain is derived from admin_email as before.
    email_domain: str | None = Field(default=None, max_length=255)

    @field_validator("admin_email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return _validated_email(value)

    @field_validator("email_domain")
    @classmethod
    def normalize_domain(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return company_domain(value)


class CreateTenantAdminResponse(BaseModel):
    tenant: TenantRead
    admin_user: UserRead
    # False when SMTP delivery failed: the tenant exists, use the
    # reset-password action to retry credential delivery.
    email_sent: bool


class ResetPasswordResponse(BaseModel):
    user: UserRead
    email_sent: bool


class ResetLinkResponse(BaseModel):
    user: UserRead
    reset_link: str


class CreateObjectTypeDefinitionRequest(RequestModel):
    object_type: str = Field(max_length=100)
    entity_kind: EntityKind = "business_object"
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    json_schema: dict[str, Any] = Field(default_factory=dict)
    state_machine: dict[str, Any] | None = None
    created_by: str | None = Field(default=None, max_length=100)


class UpdateObjectTypeDefinitionRequest(RequestModel):
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    json_schema: dict[str, Any] | None = None
    state_machine: dict[str, Any] | None = None
    status: ObjectTypeDefinitionStatus | None = None


class ObjectTypeDefinitionRead(APIModel):
    id: str
    tenant_id: str
    entity_kind: EntityKind
    object_type: str
    title: str | None = None
    description: str | None = None
    json_schema: dict[str, Any]
    state_machine: dict[str, Any] | None = None
    version: int
    status: ObjectTypeDefinitionStatus
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime | None = None


ObjectTypeDefinitionListEnvelope = ListEnvelope[ObjectTypeDefinitionRead]


ObjectTypeDefinitionEnvelope = Envelope[ObjectTypeDefinitionRead]


class ObjectDirectoryEntryRead(BaseModel):
    entity_kind: EntityKind
    object_type: str
    count: int = Field(ge=0)
    title: str | None = None
    definition_status: ObjectTypeDefinitionStatus | None = None


ObjectDirectoryEnvelope = ListEnvelope[ObjectDirectoryEntryRead]


class BuiltinObjectTypeRead(APIModel):
    """One shipped collection, and the words that mean it.

    `also_called` carries the singular and the handful of synonyms people reach
    for — enough for an agent to recognise "create a Product object" as this, and
    short enough that it is a hint rather than a claim to have thought of
    everything. Semantic near-misses (`merchandise`, `goods`) are not in here and
    are not meant to be: that is the judgement this endpoint exists to inform,
    not to replace.
    """

    object_type: str
    path: str
    also_called: list[str] = Field(default_factory=list)


BuiltinObjectTypeEnvelope = ListEnvelope[BuiltinObjectTypeRead]


FlowRunTrigger = Literal["cadence", "signal", "manual"]
FlowRunStatus = Literal["running", "succeeded", "failed", "skipped"]


class FlowSubscriptionRead(APIModel):
    id: str
    tenant_id: str
    entity_type: str
    driver_skill: str
    queue_filter: dict[str, Any] = Field(
        validation_alias=AliasChoices("queue_filter", "queue_filter_jsonb")
    )
    cadence_seconds: int
    enabled: bool
    api_key_id: str | None = None
    created_by: str | None = None
    unmoved_runs: int = 0
    parked_at: datetime | None = None
    parked_reason: str | None = None
    # When a runner last reported anything for this subscription. An enabled
    # subscription writes at least an hourly "looked, nothing here" row, so a
    # last run long in the past means nobody is driving it — which `enabled`
    # alone cannot tell you, since that only says the tenant has not switched it
    # off. Reported as the fact; how stale counts as dead is the reader's call,
    # because the heartbeat interval is the runner's configuration and not
    # something the record layer knows.
    last_run_at: datetime | None = None
    # Where this subscription's work queue lives, and which workflow-definition
    # namespace its map is in. Told to the runner rather than looked up there:
    # the runner used to hold its own entity_type → path table, in a process
    # that cannot import this one, and it went stale exactly the way a second
    # copy does. An unlisted type fell through to `/business-objects`, which
    # answers nothing, which reads as an empty queue — so a subscription that
    # could never work was indistinguishable from one with nothing to do.
    queue_path: str | None = None
    entity_kind: str | None = None
    created_at: datetime
    updated_at: datetime | None = None

    @model_validator(mode="after")
    def _locate_queue(self) -> "FlowSubscriptionRead":
        """Derived here rather than at each of the seven call sites that
        serialize this, so the one added next month cannot omit it."""
        builtin_path = BUILTIN_QUEUE_PATHS.get(self.entity_type)
        self.queue_path = builtin_path or "/business-objects"
        self.entity_kind = "builtin" if builtin_path else "business_object"
        return self


FlowSubscriptionListEnvelope = ListEnvelope[FlowSubscriptionRead]
FlowSubscriptionEnvelope = Envelope[FlowSubscriptionRead]


class CreateFlowSubscriptionRequest(RequestModel):
    entity_type: str = Field(max_length=100)
    driver_skill: str = Field(max_length=150)
    queue_filter: dict[str, Any] = Field(default_factory=lambda: {"status": "submitted"})
    cadence_seconds: int = Field(default=300, ge=30, le=86_400)
    api_key_id: str | None = None


class UpdateFlowSubscriptionRequest(RequestModel):
    """Platform-side edits. The tenant's own PATCH accepts `enabled` only."""

    driver_skill: str | None = Field(default=None, max_length=150)
    queue_filter: dict[str, Any] | None = None
    cadence_seconds: int | None = Field(default=None, ge=30, le=86_400)
    enabled: bool | None = None
    api_key_id: str | None = None
    # The operator's "the reason is dealt with, let it spend again". The
    # endpoint has always read this field and the console has always sent it —
    # it was simply never declared, so `RequestModel`'s extra_forbidden made the
    # console's Clear park button raise before it reached the API and made the
    # JSON caller's `clear_park` silently vanish. A parked subscription could
    # only be revived by the tenant toggling it off and on, or by SQL.
    clear_park: bool = False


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


class AuditLogRead(APIModel):
    id: int
    action: str
    entity_type: str
    entity_id: str
    actor: str | None = None
    detail_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("detail_jsonb", "detail"),
        serialization_alias="detail",
    )
    created_at: datetime


_SKILL_NAME_RE = r"^[a-z0-9]+(-[a-z0-9]+)*$"


class TenantSkillBase(RequestModel):
    title: str | None = Field(default=None, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


DistributionMode = Literal["capability", "targeted"]


class CreateTenantSkillRequest(TenantSkillBase):
    name: str = Field(max_length=100, pattern=_SKILL_NAME_RE)
    files: dict[str, str]
    required_capability: str | None = Field(default=None, max_length=100)
    # new skills reach whoever the capability allows; narrowing to an audience
    # is a deliberate second step, never a default
    distribution_mode: DistributionMode = "capability"
    created_by: str | None = Field(default=None, max_length=100)


class UpdateTenantSkillRequest(TenantSkillBase):
    files: dict[str, str] | None = None
    required_capability: str | None = Field(default=None, max_length=100)
    distribution_mode: DistributionMode | None = None
    # The workspace's refinement of a skill it did not write. Unlike `files`,
    # setting this does NOT fork a product skill — that is the whole point:
    # a preference should not cost every future catalog update. Empty string
    # clears it.
    calibration: str | None = Field(default=None, max_length=4000)
    status: Literal["active", "archived"] | None = None


def _hosted_runner_holds(required_capability: str | None) -> bool:
    """Whether the hosted flow agent's fixed grant set covers this gate — the
    fact behind "this skill is the runner's": a person is out of its audience
    by default because the runner never was."""

    return bool(required_capability) and capability_covers(
        frozenset(HOSTED_FLOW_AGENT_PERMISSIONS), required_capability
    )


class TenantSkillRead(APIModel):
    id: str
    tenant_id: str
    name: str
    kind: Literal["product", "custom"]
    title: str | None = None
    description: str | None = None
    required_capability: str | None = None
    calibration: str | None = None
    # the shipped catalog's gate for a product skill (null on custom) — what
    # required_capability returns to if the tenant resets it to resume
    # tracking the catalog
    catalog_required_capability: str | None = None
    files_jsonb: dict[str, str] = Field(
        validation_alias=AliasChoices("files_jsonb", "files"),
        serialization_alias="files",
    )
    distribution_mode: DistributionMode = "capability"
    catalog_distribution_mode: DistributionMode | None = None
    # the hosted runner holds this skill's gate: "targeted · nobody" on such a
    # skill is the shipped default (the runner ignores audience), not a gap
    runs_unattended: bool = False
    version: int
    status: Literal["active", "archived"]
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    # who it is currently aimed at, so a detail view needs no second call
    audience: "SkillAudienceSummary | None" = None

    @model_validator(mode="after")
    def derive_runs_unattended(self):
        self.runs_unattended = _hosted_runner_holds(self.required_capability)
        return self


class SkillAudienceSummary(APIModel):
    """Enough for a list row: the role names, and how many individuals."""

    roles: list[str] = Field(default_factory=list)
    user_count: int = 0


class TenantSkillSummary(APIModel):
    id: str
    name: str
    kind: Literal["product", "custom"]
    title: str | None = None
    description: str | None = None
    required_capability: str | None = None
    distribution_mode: DistributionMode = "capability"
    runs_unattended: bool = False
    audience: SkillAudienceSummary | None = None

    @model_validator(mode="after")
    def derive_runs_unattended(self):
        self.runs_unattended = _hosted_runner_holds(self.required_capability)
        return self
    version: int
    status: Literal["active", "archived"]
    updated_at: datetime | None = None


class CreateSkillAssignmentRequest(RequestModel):
    subject_type: Literal["user", "role"]
    subject_id: str = Field(min_length=1, max_length=100)


class SkillAssignmentRead(APIModel):
    id: str
    skill_id: str
    subject_type: Literal["user", "role"]
    subject_id: str
    # resolved for display so the console never has to join by hand
    subject_label: str | None = None
    # people this row brings in who CANNOT run the skill — their role lacks
    # required_capability, so they would install it and 403 on every call
    blocked_members: list[str] = Field(default_factory=list)
    created_by: str | None = None
    created_at: datetime


class SkillAudienceImpact(APIModel):
    """What changing the audience would do, computed before anyone commits.

    `losing` is the one that gets missed: switching a skill from capability
    mode to targeted takes it away from everyone left out, and nobody
    complains about a skill they silently stopped receiving.
    """

    distribution_mode: DistributionMode
    reaches_now: list[str] = Field(default_factory=list)
    would_reach: list[str] = Field(default_factory=list)
    gaining: list[str] = Field(default_factory=list)
    losing: list[str] = Field(default_factory=list)
    blocked: list[str] = Field(default_factory=list)


class SkillAudienceRead(APIModel):
    assignments: list[SkillAssignmentRead] = Field(default_factory=list)
    impact: SkillAudienceImpact


SkillReachReason = Literal[
    # received
    "capability",  # passes required_capability, and the skill targets nobody
    "targeted_role",  # named through a role in the audience
    "targeted_user",  # named individually
    # withheld
    "missing_capability",  # role does not grant required_capability
    "not_in_audience",  # could run it, but the skill is targeted elsewhere
]


class SkillReachEntry(APIModel):
    name: str
    title: str | None = None
    # What the skill is FOR, in the words its author used. `title` is a label
    # ("Oryh Payroll"); this is the sentence an agent matches a request against
    # — "generate payslips for a period" is what makes prepare payroll find it. A withheld
    # entry without it is a name the agent cannot connect to anything it was
    # asked to do, which is the whole failure this field exists to prevent.
    description: str | None = None
    kind: Literal["product", "custom"]
    required_capability: str | None = None
    distribution_mode: DistributionMode
    received: bool
    # every reason that applies. A withheld skill can fail both axes at once,
    # and fixing only the one named leaves it exactly as unreachable.
    reasons: list[SkillReachReason]
    # which audience rows put the subject in scope ("user", "role:<name>")
    named_via: list[str] = Field(default_factory=list)
    # for missing_capability: roles in this tenant that DO hold the gate. A
    # fact for an admin deciding whom to copy — NOT a suggestion that the
    # subject ask to be made one of them, which is usually an escalation.
    granted_by_roles: list[str] = Field(default_factory=list)


class SkillReachRead(APIModel):
    """Which skills a person or role receives, and why not for the rest.

    The withheld half is the point. "Why doesn't my agent have that skill" is
    otherwise answerable only by deriving the capability matrix by hand.
    """

    subject_type: Literal["user", "role"]
    subject_id: str
    subject_label: str
    # the role whose grants were used; for a user subject, the role they hold
    role: str | None = None
    received: list[SkillReachEntry] = Field(default_factory=list)
    withheld: list[SkillReachEntry] = Field(default_factory=list)


SkillReachEnvelope = Envelope[SkillReachRead]
SkillAudienceEnvelope = Envelope[SkillAudienceRead]
SkillAssignmentEnvelope = Envelope[SkillAssignmentRead]
TenantSkillListEnvelope = ListEnvelope[TenantSkillSummary]


TenantSkillEnvelope = Envelope[TenantSkillRead]


class BusinessObjectBase(RequestModel):
    object_type: str | None = Field(default=None, max_length=100)
    title: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    payload: dict[str, Any] = Field(default_factory=dict)
    source_text: str | None = Field(default=None, max_length=10000)
    status: BusinessObjectStatus = "open"
    created_by: str | None = Field(default=None, max_length=100)


class CreateBusinessObjectRequest(BusinessObjectBase):
    object_type: str = Field(max_length=100)
    title: str = Field(max_length=200)


UpdateBusinessObjectRequest = partial_model("UpdateBusinessObjectRequest", BusinessObjectBase)


DeleteBusinessObjectRequest = delete_request_model("DeleteBusinessObjectRequest")


RestoreBusinessObjectRequest = restore_request_model("RestoreBusinessObjectRequest")


class BusinessObjectRead(APIModel):
    id: str
    object_type: str
    title: str
    summary: str | None = None
    payload_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("payload_jsonb", "payload"),
        serialization_alias="payload",
    )
    source_text: str | None = None
    status: BusinessObjectStatus
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    deleted_at: datetime | None = None
    deleted_by: str | None = None
    delete_reason: str | None = None


BusinessObjectListEnvelope = ListEnvelope[BusinessObjectRead]


BusinessObjectEnvelope = Envelope[BusinessObjectRead]


class ApprovalTargetBase(RequestModel):
    target_type: str | None = Field(default=None, max_length=100)
    title: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=2000)
    payload: dict[str, Any] = Field(default_factory=dict)
    source_text: str | None = Field(default=None, max_length=10000)
    status: ApprovalTargetStatus = "open"
    created_by: str | None = Field(default=None, max_length=100)


class CreateApprovalTargetRequest(ApprovalTargetBase):
    target_type: str = Field(max_length=100)
    title: str = Field(max_length=200)


UpdateApprovalTargetRequest = partial_model("UpdateApprovalTargetRequest", ApprovalTargetBase)


DeleteApprovalTargetRequest = DeleteBusinessObjectRequest
RestoreApprovalTargetRequest = RestoreBusinessObjectRequest


class ApprovalTargetRead(BusinessObjectRead):
    object_type: str = Field(
        validation_alias=AliasChoices("object_type", "target_type"),
        exclude=True,
    )
    target_type: str = Field(validation_alias=AliasChoices("object_type", "target_type"))


ApprovalTargetListEnvelope = ListEnvelope[ApprovalTargetRead]


ApprovalTargetEnvelope = Envelope[ApprovalTargetRead]


class CreateBusinessObjectLinkRequest(RequestModel):
    source_object_id: str
    target_object_id: str
    link_type: str = Field(max_length=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BusinessObjectLinkRead(APIModel):
    id: str
    source_object_id: str
    target_object_id: str
    link_type: str
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime


BusinessObjectLinkListEnvelope = ListEnvelope[BusinessObjectLinkRead]


BusinessObjectLinkEnvelope = Envelope[BusinessObjectLinkRead]


class ResourceBookingBase(RequestModel):
    resource_id: str | None = None
    booked_by_employee_id: str | None = None
    booking_type: str | None = Field(default=None, max_length=100)
    title: str | None = Field(default=None, max_length=200)
    start_at: datetime | None = None
    end_at: datetime | None = None
    quantity: int = Field(default=1, ge=1)
    status: ResourceBookingStatus = "confirmed"
    source_text: str | None = Field(default=None, max_length=10000)
    notes: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("end_at")
    @classmethod
    def validate_booking_period(cls, value: datetime | None, info):
        start = info.data.get("start_at")
        if value is not None and start is not None and value <= start:
            raise ValueError("end_at must be greater than start_at")
        return value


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


class TimesheetHeaderBase(RequestModel):
    employee_id: str | None = None
    period_start: date | None = None
    period_end: date | None = None
    status: TimesheetStatus | None = None
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)

    @field_validator("period_end")
    @classmethod
    def validate_period(cls, value: date | None, info):
        start = info.data.get("period_start")
        if value is not None and start is not None and value < start:
            raise ValueError("period_end must be greater than or equal to period_start")
        return value


class CreateTimesheetHeaderRequest(TimesheetHeaderBase):
    employee_id: str
    period_start: date
    period_end: date
    # the whole document in one request: rows ride the same transaction, so a
    # half-filled draft can no longer be left behind by a crash mid-entries,
    # and an agent stops spending one turn (~12s) per line
    entries: list[TimesheetEntryBase] = Field(default_factory=list, max_length=100)


UpdateTimesheetHeaderRequest = partial_model("UpdateTimesheetHeaderRequest", TimesheetHeaderBase, exclude=("employee_id", "period_start", "period_end"))


DeleteTimesheetHeaderRequest = delete_request_model("DeleteTimesheetHeaderRequest")


RestoreTimesheetHeaderRequest = restore_request_model("RestoreTimesheetHeaderRequest")


SubmitTimesheetRequest = submit_request_model("SubmitTimesheetRequest")


class TimesheetHeaderRead(APIModel):
    id: str
    employee_id: str
    # the person's name, read beside the id at answer time (never stored)
    employee_name: str | None = None
    period_start: date
    period_end: date
    status: TimesheetStatus
    submitted_at: datetime | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


TimesheetHeaderListEnvelope = ListEnvelope[TimesheetHeaderRead]


class CreateEmployeeLeaveRequest(RequestModel):
    """One absence. Note what is NOT here: any statement about entitlement.

    The server is not told, and does not ask, how many days this person has —
    that follows from the tenant's leave policy applied to their length of service and their
    other leave, and it is recomputed every time somebody wants to know. A
    request that exceeds the allowance is still a legal record of a request;
    whether it is granted is the approver's call, informed by the same
    computation.
    """

    employee_id: str
    # a `leave_type` type-option value, validated against the tenant's list
    leave_type: str = Field(max_length=50)
    from_date: date
    thru_date: date
    # Days, halves allowed. The agent computes it from the tenant's rules about
    # weekends and holidays BEFORE filing; the server records the figure that
    # was agreed rather than subtracting two dates itself.
    duration_days: float = Field(gt=0)
    reason: str | None = Field(default=None, max_length=2000)
    status: LeaveStatus | None = None
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class UpdateEmployeeLeaveRequest(RequestModel):
    leave_type: str | None = Field(default=None, max_length=50)
    from_date: date | None = None
    thru_date: date | None = None
    duration_days: float | None = Field(default=None, gt=0)
    reason: str | None = Field(default=None, max_length=2000)
    status: LeaveStatus | None = None
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] | None = None


DeleteEmployeeLeaveRequest = delete_request_model("DeleteEmployeeLeaveRequest")


class EmployeeLeaveRead(APIModel):
    id: str
    employee_id: str
    # the person's name, read beside the id at answer time (never stored)
    employee_name: str | None = None
    leave_type: str
    from_date: date
    thru_date: date
    duration_days: float
    reason: str | None = None
    status: LeaveStatus
    submitted_at: datetime | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


EmployeeLeaveListEnvelope = ListEnvelope[EmployeeLeaveRead]
EmployeeLeaveEnvelope = Envelope[EmployeeLeaveRead]


class TimesheetEntryBase(RequestModel):
    header_id: str | None = None
    employee_id: str | None = None
    work_date: date | None = None
    project_id: str | None = None
    project_name_snapshot: str | None = Field(default=None, max_length=200)
    client: str | None = Field(default=None, max_length=200)
    # a task of the entry's project; `task` stays the free-text name
    task_id: str | None = None
    task: str | None = Field(default=None, max_length=200)
    hours: float | None = Field(default=None, gt=0, le=24)
    work_type: WorkType = "regular"
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class SaveTimesheetDocumentEntry(RequestModel):
    id: str | None = None
    work_date: date
    hours: float = Field(gt=0, le=24)
    work_type: WorkType = "regular"
    project_id: str | None = None
    task_id: str | None = None
    task: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=2000)


class SaveTimesheetDocumentRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    intent_id: str = Field(min_length=1, max_length=100)
    period_start: date
    period_end: date
    source_report_text: str = Field(default="", max_length=10000)
    entries: list[SaveTimesheetDocumentEntry] = Field(min_length=1, max_length=100)


class CreateTimesheetEntryRequest(TimesheetEntryBase):
    header_id: str
    employee_id: str
    work_date: date
    hours: float = Field(gt=0, le=24)


UpdateTimesheetEntryRequest = partial_model("UpdateTimesheetEntryRequest", TimesheetEntryBase, exclude=("header_id", "employee_id", "work_date"))


class TimesheetEntryRead(APIModel):
    id: str
    header_id: str
    employee_id: str
    work_date: date
    project_id: str | None = None
    project_name_snapshot: str | None = None
    client: str | None = None
    task_id: str | None = None
    task: str | None = None
    hours: float
    work_type: WorkType
    notes: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


class ExpenseClaimBase(RequestModel):
    employee_id: str | None = None
    # the cost centre it books against; null takes the employee's home centre
    cost_center_id: str | None = None
    title: str | None = Field(default=None, max_length=200)
    claim_date: date | None = None
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    status: ExpenseStatus | None = None
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateExpenseClaimRequest(ExpenseClaimBase):
    employee_id: str
    items: list[ExpenseItemBase] = Field(default_factory=list, max_length=100)
    title: str = Field(max_length=200)


UpdateExpenseClaimRequest = partial_model("UpdateExpenseClaimRequest", ExpenseClaimBase, exclude=("employee_id",))


DeleteExpenseClaimRequest = delete_request_model("DeleteExpenseClaimRequest")


RestoreExpenseClaimRequest = restore_request_model("RestoreExpenseClaimRequest")


SubmitExpenseClaimRequest = submit_request_model("SubmitExpenseClaimRequest")


class ExpenseClaimRead(APIModel):
    id: str
    employee_id: str
    # the person's name, read beside the id at answer time (never stored)
    employee_name: str | None = None
    cost_center_id: str | None = None
    title: str
    claim_date: date | None = None
    currency: str
    status: ExpenseStatus
    submitted_at: datetime | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


ExpenseClaimListEnvelope = ListEnvelope[ExpenseClaimRead]


class ExpenseItemBase(RequestModel):
    claim_id: str | None = None
    employee_id: str | None = None
    expense_date: date | None = None
    category: ExpenseCategory = "other"
    amount: float | None = Field(default=None, gt=0, le=9_999_999.99)
    tax_amount: float | None = Field(default=None, ge=0, le=9_999_999.99)
    vendor_id: str | None = None
    merchant: str | None = Field(default=None, max_length=200)
    invoice_number: str | None = Field(default=None, max_length=100)
    invoice_type: InvoiceType | None = None
    project_id: str | None = None
    project_name_snapshot: str | None = Field(default=None, max_length=200)
    client: str | None = Field(default=None, max_length=200)
    attachment_id: str | None = None
    # the budget line this expense is sent to when no collection rule reaches it
    budget_line_id: str | None = None
    extracted_fields: dict[str, Any] = Field(default_factory=dict)
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateExpenseItemRequest(ExpenseItemBase):
    claim_id: str
    employee_id: str
    expense_date: date
    amount: float = Field(gt=0, le=9_999_999.99)


SaveExpenseItemRow = save_row_model("SaveExpenseItemRow", ExpenseItemBase)


class SaveExpenseClaimRequest(RequestModel):
    """`POST /expense-claims/{id}/save`: header fields stated are set, `items`
    is the claim's whole item list restated."""

    expected_revision: str = Field(min_length=64, max_length=64)
    title: str | None = Field(default=None, max_length=200)
    claim_date: date | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] | None = None
    items: list[SaveExpenseItemRow] = Field(max_length=100)


UpdateExpenseItemRequest = partial_model("UpdateExpenseItemRequest", ExpenseItemBase, exclude=("claim_id", "employee_id"))


class ExpenseItemRead(APIModel):
    id: str
    claim_id: str
    employee_id: str
    expense_date: date
    category: ExpenseCategory
    amount: float
    tax_amount: float | None = None
    vendor_id: str | None = None
    merchant: str | None = None
    invoice_number: str | None = None
    invoice_type: InvoiceType | None = None
    project_id: str | None = None
    project_name_snapshot: str | None = None
    client: str | None = None
    attachment_id: str | None = None
    extracted_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("extracted_fields_jsonb", "extracted_fields"),
        serialization_alias="extracted_fields",
    )
    budget_line_id: str | None = None
    notes: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


class ExpenseItemDetailRead(ExpenseItemRead):
    """Expense line enriched for review screens without changing the write model."""

    vendor_name: str | None = None


class PurchaseRequestBase(RequestModel):
    employee_id: str | None = None
    # the cost centre it books against; null takes the employee's home centre
    cost_center_id: str | None = None
    # the project it is for, when there is one
    project_id: str | None = None
    title: str | None = Field(default=None, max_length=200)
    request_date: date | None = None
    needed_by: date | None = None
    vendor_id: str | None = None
    vendor_name_snapshot: str | None = Field(default=None, max_length=200)
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    status: PurchaseStatus | None = None
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreatePurchaseRequestRequest(PurchaseRequestBase):
    employee_id: str
    title: str = Field(max_length=200)
    items: list[PurchaseRequestItemBase] = Field(default_factory=list, max_length=200)


UpdatePurchaseRequestRequest = partial_model("UpdatePurchaseRequestRequest", PurchaseRequestBase, exclude=("employee_id",))


DeletePurchaseRequestRequest = delete_request_model("DeletePurchaseRequestRequest")


RestorePurchaseRequestRequest = restore_request_model("RestorePurchaseRequestRequest")


SubmitPurchaseRequestRequest = submit_request_model("SubmitPurchaseRequestRequest")


class PurchaseRequestRead(APIModel):
    id: str
    employee_id: str
    # the person's name, read beside the id at answer time (never stored)
    employee_name: str | None = None
    cost_center_id: str | None = None
    project_id: str | None = None
    title: str
    request_date: date | None = None
    needed_by: date | None = None
    vendor_id: str | None = None
    vendor_name_snapshot: str | None = None
    currency: str
    status: PurchaseStatus
    submitted_at: datetime | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


PurchaseRequestListEnvelope = ListEnvelope[PurchaseRequestRead]


class PurchaseRequestItemBase(RequestModel):
    request_id: str | None = None
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=200)
    quantity: float | None = Field(default=None, gt=0, le=9_999_999.99)
    unit: str | None = Field(default=None, max_length=50)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    amount: float | None = Field(default=None, ge=0, le=9_999_999.99)
    # procure-to-order: the confirmed sales order line this purchase line fulfils
    sales_order_item_id: str | None = None
    # the budget line this spend is sent to; copied onto the order line
    budget_line_id: str | None = None
    attachment_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreatePurchaseRequestItemRequest(PurchaseRequestItemBase):
    request_id: str
    quantity: float = Field(gt=0, le=9_999_999.99)


class UpdatePurchaseRequestItemRequest(partial_model("UpdatePurchaseRequestItemRequestFields", PurchaseRequestItemBase, exclude=("request_id",))):
    # explicit null detaches the line from the sales order (back to stock)
    pass


class PurchaseRequestItemRead(APIModel):
    id: str
    request_id: str
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = None
    spec: str | None = None
    quantity: float
    unit: str | None = None
    unit_price: float | None = None
    amount: float | None = None
    sales_order_item_id: str | None = None
    attachment_id: str | None = None
    budget_line_id: str | None = None
    notes: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


class PurchaseProductReferenceRead(BaseModel):
    id: str
    product_code: str | None = None
    name: str
    spec: str | None = None
    unit: str | None = None


class PurchaseSkuReferenceRead(BaseModel):
    id: str
    product_id: str
    sku_code: str | None = None
    variant_attrs: dict[str, Any] = Field(default_factory=dict)


class PurchaseSalesOrderReferenceRead(BaseModel):
    """Where a procure-to-order line came from — the fact a purchase
    reviewer routes on (review procurement against the order)."""

    sales_order_item_id: str
    order_id: str
    order_no: str | None = None
    order_status: str
    customer_name_snapshot: str | None = None
    quantity: float


class LinkedPurchaseOrderItemRead(BaseModel):
    """A PO line ordering this request line — with the PO's status and the
    received progress, the two facts procure-to-order traceability runs on."""

    id: str
    po_id: str
    po_number: str
    po_status: str
    quantity: float
    received_quantity: float
    unit_price: float | None = None


class PurchaseRequestItemDetailRead(PurchaseRequestItemRead):
    """Purchase line plus tenant-scoped catalog labels used by reviewers."""

    product: PurchaseProductReferenceRead | None = None
    sku: PurchaseSkuReferenceRead | None = None
    sku_pending: bool = False
    # resolved when the line is pinned to a confirmed sales order line
    sales_order: PurchaseSalesOrderReferenceRead | None = None
    # PO lines ordering this line, oldest first
    purchase_order_items: list[LinkedPurchaseOrderItemRead] = Field(default_factory=list)


class CreateAttachmentRequest(RequestModel):
    filename: str = Field(max_length=255)
    content_type: str = Field(max_length=100)
    content_base64: str


class AttachmentRead(APIModel):
    id: str
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    uploaded_by: str | None = None
    created_at: datetime


class ApprovalHandoffRequest(RequestModel):
    """Who holds the document next, stated in the call that decides it.

    Same fields `POST /todos` takes, minus the two the approval fact already
    knows: what it points at. There is no `status` — a handoff opens work.
    """

    employee_id: str
    title: str = Field(max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    todo_type: str | None = Field(default=None, max_length=50)
    due_at: datetime | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateApprovalRecordRequest(RequestModel):
    entity_type: ApprovalEntityType
    entity_id: str
    round_no: int = Field(default=1, ge=1)
    sequence_no: int = Field(default=1, ge=1)
    action: ApprovalAction
    approver_id: str | None = None
    approver_role: str | None = Field(default=None, max_length=100)
    comment: str | None = Field(default=None, max_length=2000)
    source: SourceType | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    # The other two thirds of a round transition, optional and atomic.
    #
    # Recording a `returned` fact is one call; moving the document to
    # `returned` is a second; opening the submitter's rework todo is a third.
    # Every approval-flow skill spells all three out in order, and the first
    # one landing without the others is a document whose trail says one thing
    # and whose status says another, with nobody assigned to it — which is what
    # HKG-015 looked like from the console.
    #
    # The server still decides nothing here. Which status, and whose queue the
    # document lands in, are the flow agent's judgment exactly as before; this
    # only lets it state them in the call that already carries the decision, so
    # the three facts commit together or not at all.
    document_status: str | None = Field(default=None, max_length=30)
    handoff: ApprovalHandoffRequest | None = None
    # Omit it. The server stamps the moment of the call, which is what the
    # decision moment is for every approval made through this API.
    #
    # It was required, and a required timestamp is a question an agent cannot
    # answer — it has no clock, so it took the most plausible date in front of
    # it, usually one off the document being approved. That is how production
    # acquired approvals recorded before their target existed. Supply it only
    # when the person you act for said the decision happened at another time;
    # the server refuses a future time and one before the target existed.
    acted_at: datetime | None = None


class ApprovalRecordRead(APIModel):
    id: str
    entity_type: ApprovalEntityType
    entity_id: str
    round_no: int
    sequence_no: int
    action: ApprovalAction
    # Historical conflict closure is operator-only remediation metadata; the
    # create request deliberately has no matching field.
    historical_conflict_closed: bool = False
    approver_id: str | None = None
    approver_role: str | None = None
    comment: str | None = None
    source: SourceType | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    acted_at: datetime
    created_at: datetime


ApprovalRecordListEnvelope = ListEnvelope[ApprovalRecordRead]


ApprovalRecordEnvelope = Envelope[ApprovalRecordRead]


class UpdateTodoRequest(RequestModel):
    status: TodoStatus | None = None
    completed_by: str | None = Field(default=None, max_length=100)
    due_at: datetime | None = None
    # F-17: a next step that changed is the open todo re-titled, not a second row
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=2000)


class CreateTodoRequest(RequestModel):
    employee_id: str
    entity_type: TodoEntityType
    entity_id: str
    title: str = Field(max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    todo_type: str | None = Field(default=None, max_length=50)
    status: TodoStatus = "open"
    due_at: datetime | None = None
    created_by: str | None = Field(default=None, max_length=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class BulkTodoCreateRequest(RequestModel):
    """A routing decision applied to many records at once.

    The flow agent's only write was one todo per call, so a queue of three
    hundred timesheets that all follow the same map cost three hundred
    round-trips plus a round of reasoning apiece. Its reads were already
    batchable — the queue comes back in one list and `GET /approval-records`
    takes the entity type alone — so this was the one leg that stayed serial.

    `on_error` defaults to `skip` rather than `abort`, which is the opposite of
    master data and the same as document import, for a reason that is specific
    to assignment: the likely failure is one record having moved on since the
    agent read the queue, and aborting the batch for it would discard forty-nine
    correct assignments and then fail identically on the retry. Skipping leaves
    that one in the queue, where the next pass rediscovers it — the same
    self-healing the whole work-queue design rests on.

    Each item is the SAME `CreateTodoRequest` the single endpoint takes, and
    runs through the same guards. Descriptions stay per-record: what an approver
    needs to see is what this document says, and a shared sentence would make
    every todo in the batch equally uninformative.
    """

    items: list[CreateTodoRequest] = Field(min_length=1, max_length=BULK_MAX_ROWS)
    on_error: Literal["abort", "skip"] = "skip"


class BulkTodoRowResult(APIModel):
    """Per-item outcome, keyed by the entity the todo points at — that is what
    an agent matches back to its own list, the way a spreadsheet row is matched
    by its code."""

    index: int
    entity_id: str | None = None
    # `unchanged` is the idempotent case the single endpoint already has: the
    # same assignment already open, handed back rather than refused.
    outcome: Literal["created", "unchanged", "error"]
    id: str | None = None
    error: str | None = None


class BulkTodoSummary(APIModel):
    total: int
    created: int
    unchanged: int
    failed: int


class BulkTodoResult(APIModel):
    applied: bool
    summary: BulkTodoSummary
    results: list[BulkTodoRowResult]


BulkTodoEnvelope = Envelope[BulkTodoResult]


class TodoLastApproval(APIModel):
    """The newest approval fact on the todo's target — enough for the one-line
    "manager approved, finance review in progress" a briefing needs, without a per-todo detail call."""

    action: str
    round_no: int
    sequence_no: int
    approver_name: str | None = None
    approver_role: str | None = None
    comment: str | None = None
    acted_at: datetime | None = None


class TodoTargetSummary(APIModel):
    """What the todo points at, summarized. Requested with `?include=target`.

    The check-in used to spend one detail call per todo to learn exactly this
    much — the only part of it that grew with how busy the person was. The
    summary carries the same facts the target's own detail endpoint would show
    the same caller, so it widens nothing.
    """

    object_type: str
    title: str | None = None
    status: str | None = None
    employee_id: str | None = None
    employee_name: str | None = None
    # one number per family: document total, summed item amounts, or summed
    # hours for a timesheet — `unit` says which
    amount: float | None = None
    unit: str | None = None
    currency: str | None = None
    customer_name: str | None = None
    approval_count: int = 0
    last_approval: TodoLastApproval | None = None
    # no row of this type carries this id at all. Either the id never named
    # anything here, or the row was removed by something other than the API.
    # This is a data-integrity report, not a workflow state.
    missing: bool = False
    # the row exists and is soft-deleted, so its own detail endpoint answers
    # 404 while this list happily described it. That disagreement is what the
    # flag exists to end: an agent that reads a target here and then fetches it
    # got a summary and then nothing, with no way to tell a deletion from an
    # outage.
    #
    # Deleting a document cancels its open todos, so an open todo on a deleted
    # target is from before that was true, or from a route that bypassed the
    # API. Either way it is worth a person's attention rather than an agent's
    # cleanup — `_common/stale-todo-sweep.md` tells agents to report these and
    # not to close them.
    deleted: bool = False


class TodoRead(APIModel):
    id: str
    employee_id: str
    # the person's name, read beside the id at answer time (never stored)
    employee_name: str | None = None
    entity_type: TodoEntityType
    entity_id: str
    title: str
    description: str | None = None
    todo_type: str | None = None
    status: TodoStatus
    due_at: datetime | None = None
    created_by: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None
    completed_at: datetime | None = None
    completed_by: str | None = None
    # present only when the list was asked for it (?include=target)
    target: TodoTargetSummary | None = None


TodoListEnvelope = ListEnvelope[TodoRead]


TodoEnvelope = Envelope[TodoRead]


class BusinessObjectDetailRead(BaseModel):
    business_object: BusinessObjectRead
    links: list[BusinessObjectLinkRead]
    approval_records: list[ApprovalRecordRead]
    todos: list[TodoRead]
    audit_logs: list[AuditLogRead]
    object_type_definition: ObjectTypeDefinitionRead | None = None
    # every published or superseded rule scoped to this object's type, all kinds
    rules: list[BusinessRuleRead] = Field(default_factory=list)


BusinessObjectDetailEnvelope = Envelope[BusinessObjectDetailRead]


class TimesheetDetailRead(BaseModel):
    header: TimesheetHeaderRead
    entries: list[TimesheetEntryRead]
    approval_records: list[ApprovalRecordRead]


class ClaimInvoiceRead(APIModel):
    """One reimbursement invoice raised from this claim. The claim carries no
    stored list — a stored list drifts the moment an invoice is voided — so
    this is read from the invoices themselves each time."""

    id: str
    invoice_no: str
    status: str
    billed_total: float
    applied_amount: float
    outstanding_amount: float


class ExpenseClaimDetailRead(BaseModel):
    claim: ExpenseClaimRead
    items: list[ExpenseItemDetailRead]
    approval_records: list[ApprovalRecordRead]
    attachments: list[AttachmentRead]
    total_amount: float
    total_tax_amount: float
    # every reimbursement invoice raised from this claim, oldest first — a
    # claim is billed in instalments, so there may be several
    invoices: list[ClaimInvoiceRead]
    # what the invoices between them bill, and what is left. The claim's own
    # `applied_amount` stays zero forever now that money reaches it through the
    # invoices, so these are the numbers to route on — never the status.
    invoiced_amount: float
    uninvoiced_amount: float
    # what `POST …/save` takes as expected_revision
    revision: str | None = None


ExpenseClaimDetailEnvelope = Envelope[ExpenseClaimDetailRead]


class PurchaseRequestDetailRead(BaseModel):
    # a hash of the header, live lines and adjustments as read — what
    # `POST …/save` takes as expected_revision
    revision: str | None = None
    request: PurchaseRequestRead
    items: list[PurchaseRequestItemDetailRead]
    approval_records: list[ApprovalRecordRead]
    attachments: list[AttachmentRead]
    # pricing is optional per line, so the total is honest about coverage:
    # estimated_total sums the priced lines only
    estimated_total: float
    unpriced_item_count: int
    # lines whose product has SKUs but whose sku_id is still null — the
    # variant (size assortment etc.) is undecided, a fact for approvers and the flow
    pending_sku_count: int


PurchaseRequestDetailEnvelope = Envelope[PurchaseRequestDetailRead]


class SalesQuotationBase(RequestModel):
    employee_id: str | None = None
    # server-allocated when omitted; bring your own for tenant conventions
    quote_number: str | None = Field(default=None, max_length=64)
    opportunity_id: str | None = None
    customer_id: str | None = None
    customer_name_snapshot: str | None = Field(default=None, max_length=200)
    contact_name: str | None = Field(default=None, max_length=200)
    contact_phone: str | None = Field(default=None, max_length=50)
    contact_email: str | None = Field(default=None, max_length=320)
    title: str | None = Field(default=None, max_length=200)
    project_id: str | None = None
    quote_date: date | None = None
    valid_until: date | None = None
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    payment_terms: str | None = Field(default=None, max_length=2000)
    delivery_terms: str | None = Field(default=None, max_length=2000)
    total_amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    status: QuotationStatus | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateSalesQuotationRequest(SalesQuotationBase):
    employee_id: str
    # lines may ride the create: one call, one transaction, no half-built
    # draft. Each row follows CreateSalesQuotationItemRequest's rules minus
    # quotation_id, which is the document being created.
    items: list[SalesQuotationItemBase] = Field(default_factory=list, max_length=200)
    # stated with the document, as bulk import already allows (gap 6)
    adjustments: list[InlineAdjustmentRow] = Field(default_factory=list, max_length=50)
    title: str = Field(max_length=200)


class UpdateSalesQuotationRequest(partial_model("UpdateSalesQuotationRequestFields", SalesQuotationBase, exclude=("employee_id", "quote_number"))):
    outcome_note: str | None = Field(default=None, max_length=2000)


DeleteSalesQuotationRequest = delete_request_model("DeleteSalesQuotationRequest")


RestoreSalesQuotationRequest = restore_request_model("RestoreSalesQuotationRequest")


SubmitSalesQuotationRequest = submit_request_model("SubmitSalesQuotationRequest")


class SendSalesQuotationRequest(RequestModel):
    sent_by: str | None = None
    source: SourceType | None = None
    # F-43: when it actually went out; the call's moment otherwise
    sent_at: datetime | None = None


class CloseSalesQuotationRequest(RequestModel):
    outcome: QuotationOutcome
    outcome_note: str | None = Field(default=None, max_length=2000)
    closed_by: str | None = None
    source: SourceType | None = None


class ReviseSalesQuotationRequest(RequestModel):
    reason: str | None = Field(default=None, max_length=2000)
    revised_by: str | None = None
    source: SourceType | None = None


class ReviseSalesOrderRequest(RequestModel):
    # why the confirmed order could not ship as written — recorded on the
    # audit trail of the cancelled source, and as the new draft's remark
    reason: str | None = Field(default=None, max_length=2000)


class SalesQuotationRead(APIModel):
    id: str
    quote_number: str
    revision_no: int
    revision_of_id: str | None = None
    opportunity_id: str | None = None
    employee_id: str
    customer_id: str | None = None
    customer_name_snapshot: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    title: str
    project_id: str | None = None
    quote_date: date | None = None
    valid_until: date | None = None
    currency: str
    payment_terms: str | None = None
    delivery_terms: str | None = None
    total_amount: float | None = None
    status: QuotationStatus
    submitted_at: datetime | None = None
    sent_at: datetime | None = None
    closed_at: datetime | None = None
    outcome_note: str | None = None
    remarks: str | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


SalesQuotationListEnvelope = ListEnvelope[SalesQuotationRead]




class SalesQuotationItemBase(RequestModel):
    quotation_id: str | None = None
    line_no: int | None = Field(default=None, ge=1)
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=200)
    quantity: float | None = Field(default=None, gt=0, le=9_999_999.99)
    unit: str | None = Field(default=None, max_length=50)
    list_price_snapshot: float | None = Field(default=None, ge=0, le=9_999_999.99)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    amount: float | None = Field(default=None, ge=0, le=9_999_999.99)
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    is_gift: bool = False
    lead_time: str | None = Field(default=None, max_length=100)
    attachment_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    # the price rule this line's price came from; refused (422, with the
    # reasons) unless it applied to the line on the document's day
    price_rule_id: str | None = None


class CreateSalesQuotationItemRequest(SalesQuotationItemBase):
    quotation_id: str
    quantity: float = Field(gt=0, le=9_999_999.99)


UpdateSalesQuotationItemRequest = partial_model("UpdateSalesQuotationItemRequest", SalesQuotationItemBase, exclude=("quotation_id",))


class SalesQuotationItemRead(APIModel):
    id: str
    quotation_id: str
    line_no: int | None = None
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = None
    spec: str | None = None
    quantity: float
    unit: str | None = None
    list_price_snapshot: float | None = None
    unit_price: float | None = None
    amount: float | None = None
    tax_rate: float | None = None
    is_gift: bool
    lead_time: str | None = None
    attachment_id: str | None = None
    notes: str | None = None
    price_rule_id: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


SalesQuotationItemListEnvelope = ListEnvelope[SalesQuotationItemRead]
SalesQuotationItemEnvelope = Envelope[SalesQuotationItemRead]


class QuotationProductReferenceRead(BaseModel):
    id: str
    product_code: str | None = None
    name: str
    spec: str | None = None
    unit: str | None = None
    list_price: float | None = None


class QuotationSkuReferenceRead(BaseModel):
    id: str
    product_id: str
    sku_code: str | None = None
    variant_attrs: dict[str, Any] = Field(default_factory=dict)
    list_price: float | None = None


class SalesQuotationItemDetailRead(SalesQuotationItemRead):
    """Quotation line plus tenant-scoped catalog labels used by reviewers."""

    product: QuotationProductReferenceRead | None = None
    sku: QuotationSkuReferenceRead | None = None
    sku_pending: bool = False


# The shipped catalog (discount/promotion/tax/shipping/fee/surcharge/
# rounding/other) plus whatever the tenant defined via /type-options.
SalesAdjustmentType = TypeOptionName


class SalesQuotationAdjustmentBase(RequestModel):
    adjustment_type: SalesAdjustmentType
    description: str | None = Field(default=None, max_length=500)
    # signed: negative reduces the total, positive adds to it
    amount: float = Field(ge=-9_999_999.99, le=9_999_999.99)
    source_percentage: float | None = Field(default=None, ge=0, le=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class InlineAdjustmentRow(RequestModel):
    """An adjustment stated with the document it belongs to: the same fields
    the standalone create takes, and `item_index` (0-based into the same
    request's `items`) instead of a line id that does not exist yet. Omitted
    = a header-level adjustment."""
    adjustment_type: SalesAdjustmentType
    description: str | None = Field(default=None, max_length=500)
    amount: float = Field(ge=-9_999_999.99, le=9_999_999.99)
    source_percentage: float | None = Field(default=None, ge=0, le=100)
    metadata: dict[str, Any] = Field(default_factory=dict)
    item_index: int | None = Field(default=None, ge=0, le=199)


class SaveAdjustmentRow(InlineAdjustmentRow):
    # an existing adjustment's id keeps it (and updates it); no id adds one;
    # an adjustment not listed is removed
    id: str | None = None


class CreateSalesQuotationAdjustmentRequest(SalesQuotationAdjustmentBase):
    quotation_id: str
    # pins the adjustment to one line; omitted = a header-level adjustment
    quotation_item_id: str | None = None


class UpdateSalesQuotationAdjustmentRequest(partial_model("UpdateSalesQuotationAdjustmentRequestFields", SalesQuotationAdjustmentBase)):
    # explicit null detaches the adjustment back to header level
    quotation_item_id: str | None = None


class SalesQuotationAdjustmentRead(APIModel):
    id: str
    quotation_id: str
    quotation_item_id: str | None = None
    adjustment_type: SalesAdjustmentType
    description: str | None = None
    amount: float
    source_percentage: float | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


SalesQuotationAdjustmentEnvelope = Envelope[SalesQuotationAdjustmentRead]


SalesQuotationAdjustmentListEnvelope = ListEnvelope[SalesQuotationAdjustmentRead]


class SalesOrderAdjustmentBase(RequestModel):
    adjustment_type: SalesAdjustmentType
    description: str | None = Field(default=None, max_length=500)
    amount: float = Field(ge=-9_999_999.99, le=9_999_999.99)
    source_percentage: float | None = Field(default=None, ge=0, le=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreateSalesOrderAdjustmentRequest(SalesOrderAdjustmentBase):
    order_id: str
    order_item_id: str | None = None


class UpdateSalesOrderAdjustmentRequest(partial_model("UpdateSalesOrderAdjustmentRequestFields", SalesOrderAdjustmentBase)):
    order_item_id: str | None = None


class SalesOrderAdjustmentRead(APIModel):
    id: str
    order_id: str
    order_item_id: str | None = None
    adjustment_type: SalesAdjustmentType
    description: str | None = None
    amount: float
    source_percentage: float | None = None
    # a `points` discount: the redemption that paid for it
    billing_account_entry_id: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


SalesOrderAdjustmentEnvelope = Envelope[SalesOrderAdjustmentRead]


class RedeemPointsRequest(RequestModel):
    """Points spent for a discount on this order, as one act: the customer's
    points account is drawn down by `points` (`redeemed`) and the order gains
    a `points` discount of `discount_amount` naming that entry. The rate
    between them is the workspace's rule — the server converts nothing."""

    billing_account_id: str
    points: float = Field(gt=0, le=999_999_999.99)
    discount_amount: float = Field(gt=0, le=9_999_999.99)
    # a line's discount, or the whole order's when null
    order_item_id: str | None = None
    description: str | None = Field(default=None, max_length=500)


class RestorePointsRequest(RequestModel):
    """Points given back from a redemption on this order (`redemption_reversed`,
    naming it). `remove_discount` also takes the discount off an order still
    being edited; `points` says how many come back with it (default all not
    yet given back, 0 for none) — the workspace's rule, not the server's.
    Without it the discount stays (a return after billing gives back part of
    the points; the credit note handles the money)."""

    entry_id: str | None = None
    points: float | None = Field(default=None, ge=0, le=999_999_999.99)
    remove_discount: bool = False
    # points given back are a fresh batch: their expiry is the workspace's rule
    expires_at: datetime | None = None
    description: str | None = Field(default=None, max_length=500)


class PointsRedemptionRead(APIModel):
    entry_id: str
    billing_account_id: str
    order_id: str
    points: float
    given_back: float
    outstanding: float
    adjustment: SalesOrderAdjustmentRead | None = None
    balance: float


PointsRedemptionEnvelope = Envelope[PointsRedemptionRead]


SalesOrderAdjustmentListEnvelope = ListEnvelope[SalesOrderAdjustmentRead]


# --- purchase orders: the commitment to a vendor ---------------------------


class PurchaseOrderBase(RequestModel):
    # server-allocated when omitted; bring your own for tenant conventions
    po_number: str | None = Field(default=None, max_length=64)
    # the purchase (or OEM) contract this order executes, when there is one
    contract_id: str | None = None
    vendor_name_snapshot: str | None = Field(default=None, max_length=200)
    employee_id: str | None = None
    # the cost centre it books against; null takes the purchase request's
    cost_center_id: str | None = None
    # the project it is for; never taken from the purchase request
    project_id: str | None = None
    title: str | None = Field(default=None, max_length=200)
    contract_no: str | None = Field(default=None, max_length=64)
    order_date: date | None = None
    promised_date: date | None = None
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    payment_terms: str | None = Field(default=None, max_length=2000)
    delivery_terms: str | None = Field(default=None, max_length=2000)
    total_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    status: str | None = Field(default=None, max_length=30)
    remarks: str | None = Field(default=None, max_length=2000)
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreatePurchaseOrderRequest(PurchaseOrderBase):
    # the counterparty is the point of the document — required
    vendor_id: str
    billing_account_id: str | None = None
    employee_id: str | None = None
    # 'return' records goods going back to the vendor, in this same table
    # under its own state machine; identity, not editable after create
    order_kind: Literal["order", "return"] = "order"
    # returns only: the purchase order this return reverses
    original_order_id: str | None = None
    # lines ride the create, as on every other document family: one call, one
    # transaction, and a bad row rolls the order back instead of leaving an
    # empty PO behind
    items: list[PurchaseOrderItemBase] = Field(default_factory=list, max_length=200)
    # stated with the document, as bulk import already allows (gap 6)
    adjustments: list[InlineAdjustmentRow] = Field(default_factory=list, max_length=50)


class UpdatePurchaseOrderRequest(partial_model("UpdatePurchaseOrderRequestFields", PurchaseOrderBase, exclude=("po_number", "employee_id", "source_report_text"))):
    # returns only: linkage recorded later; order_kind is identity, no field
    original_order_id: str | None = None
    vendor_id: str | None = None
    billing_account_id: str | None = None


class PurchaseOrderRead(APIModel):
    id: str
    po_number: str
    contract_id: str | None = None
    cost_center_id: str | None = None
    project_id: str | None = None
    order_kind: str
    original_order_id: str | None = None
    vendor_id: str
    billing_account_id: str | None = None
    vendor_name_snapshot: str | None = None
    employee_id: str | None = None
    title: str | None = None
    contract_no: str | None = None
    order_date: date | None = None
    promised_date: date | None = None
    currency: str
    payment_terms: str | None = None
    delivery_terms: str | None = None
    total_amount: float | None = None
    status: str
    remarks: str | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


PurchaseOrderListEnvelope = ListEnvelope[PurchaseOrderRead]


PurchaseOrderEnvelope = Envelope[PurchaseOrderRead]


class PurchaseOrderCreatedRead(PurchaseOrderRead):
    """Reads back the lines and adjustments that rode the create call."""

    items: list[PurchaseOrderItemRead] = Field(default_factory=list)
    adjustments: list["PurchaseOrderAdjustmentRead"] = Field(default_factory=list)


PurchaseOrderCreatedEnvelope = Envelope[PurchaseOrderCreatedRead]


class PurchaseOrderItemBase(RequestModel):
    po_id: str | None = None
    line_no: int | None = Field(default=None, ge=1)
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=200)
    quantity: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    unit: str | None = Field(default=None, max_length=50)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    amount: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    promised_date: date | None = None
    # procure-to-order: the approved request line this PO line orders
    purchase_request_item_id: str | None = None
    # the budget line this spend is sent to; inherited from the request line
    budget_line_id: str | None = None
    attachment_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)

    @field_validator("quantity")
    @classmethod
    def _quantity_non_zero(cls, v: float | None) -> float | None:
        if v is not None and v == 0:
            raise ValueError("quantity must be non-zero")
        return v


class CreatePurchaseOrderItemRequest(PurchaseOrderItemBase):
    po_id: str
    quantity: float = Field(ge=-9_999_999.99, le=9_999_999.99)


class UpdatePurchaseOrderItemRequest(partial_model("UpdatePurchaseOrderItemRequestFields", PurchaseOrderItemBase, exclude=("po_id",))):
    # explicit null detaches the line from the request (direct purchase)
    pass


class PurchaseOrderItemRead(APIModel):
    id: str
    po_id: str
    line_no: int | None = None
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = None
    spec: str | None = None
    quantity: float
    unit: str | None = None
    unit_price: float | None = None
    amount: float | None = None
    tax_rate: float | None = None
    promised_date: date | None = None
    purchase_request_item_id: str | None = None
    received_quantity: float
    attachment_id: str | None = None
    budget_line_id: str | None = None
    notes: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


PurchaseOrderItemListEnvelope = ListEnvelope[PurchaseOrderItemRead]


PurchaseOrderItemEnvelope = Envelope[PurchaseOrderItemRead]


class PurchaseOrderAdjustmentBase(RequestModel):
    adjustment_type: SalesAdjustmentType
    description: str | None = Field(default=None, max_length=500)
    amount: float = Field(ge=-9_999_999.99, le=9_999_999.99)
    source_percentage: float | None = Field(default=None, ge=0, le=100)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CreatePurchaseOrderAdjustmentRequest(PurchaseOrderAdjustmentBase):
    po_id: str
    po_item_id: str | None = None


class UpdatePurchaseOrderAdjustmentRequest(partial_model("UpdatePurchaseOrderAdjustmentRequestFields", PurchaseOrderAdjustmentBase)):
    po_item_id: str | None = None


class PurchaseOrderAdjustmentRead(APIModel):
    id: str
    po_id: str
    po_item_id: str | None = None
    adjustment_type: SalesAdjustmentType
    description: str | None = None
    amount: float
    source_percentage: float | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


PurchaseOrderAdjustmentEnvelope = Envelope[PurchaseOrderAdjustmentRead]


PurchaseOrderAdjustmentListEnvelope = ListEnvelope[PurchaseOrderAdjustmentRead]


class PurchaseOrderRequestReferenceRead(BaseModel):
    """The request line a PO line orders — with the request's status, so a
    reviewer sees the demand behind the commitment."""

    purchase_request_item_id: str
    request_id: str
    request_status: str
    quantity: float


class PurchaseOrderItemDetailRead(PurchaseOrderItemRead):
    product: PurchaseProductReferenceRead | None = None
    sku: PurchaseSkuReferenceRead | None = None
    # a variant product ordered at product level — the SKU decision is open
    sku_pending: bool = False
    purchase_request: PurchaseOrderRequestReferenceRead | None = None


class PurchaseOrderDetailRead(BaseModel):
    # a hash of the header, live lines and adjustments as read — what
    # `POST …/save` takes as expected_revision
    revision: str | None = None
    po: PurchaseOrderRead
    items: list[PurchaseOrderItemDetailRead]
    adjustments: list[PurchaseOrderAdjustmentRead]
    approval_records: list[ApprovalRecordRead]
    computed_total: float
    adjustments_total: float
    adjusted_total: float
    # ordered vs received across all live lines — the receiving progress
    ordered_quantity: float
    received_quantity: float


PurchaseOrderDetailEnvelope = Envelope[PurchaseOrderDetailRead]


class ReceivePurchaseOrderLine(RequestModel):
    po_item_id: str
    quantity: float = Field(gt=0, le=9_999_999.99)
    # give a facility to land the goods in the inventory ledger; omit it for
    # drop-ship/zero-inventory receipts that never touch stock
    facility: str | None = Field(default=None, max_length=100)
    lot_id: str | None = Field(default=None, max_length=64)
    bin_number: str | None = Field(default=None, max_length=64)
    expire_date: date | None = None
    unit_cost: float | None = Field(default=None, ge=0, le=9_999_999.99)


class ReceivePurchaseOrderRequest(RequestModel):
    lines: list[ReceivePurchaseOrderLine] = Field(min_length=1, max_length=200)


class ReceivedLineRead(BaseModel):
    po_item_id: str
    received_quantity: float
    inventory_item_id: str | None = None


class ReceivePurchaseOrderResult(BaseModel):
    lines: list[ReceivedLineRead]


ReceivePurchaseOrderEnvelope = Envelope[ReceivePurchaseOrderResult]


class InvoiceBase(RequestModel):
    # server-allocated when omitted; bring your own for tenant conventions
    invoice_no: str | None = Field(default=None, max_length=64)
    # the contract this invoice bills under, when there is one
    contract_id: str | None = None
    invoice_type: InvoiceTypeOption | None = None
    employee_id: str | None = None
    # the cost centre it books against; null takes the order's, or a payslip's payee's home centre
    cost_center_id: str | None = None
    customer_id: str | None = None
    # charged to the counterparty's standing account — see billing-accounts.md
    billing_account_id: str | None = None
    vendor_id: str | None = None
    # payslip: the person being paid. `employee_id` above is whoever ran payroll.
    payee_employee_id: str | None = None
    counterparty_name_snapshot: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=200)
    # the pay period a payslip covers — required on payroll, meaningless elsewhere
    period_start: date | None = None
    period_end: date | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    # signed by kind: an invoice or debit note states a total of 0 or more, a
    # credit note one of 0 or less
    total_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    tax_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    # the tax document's own identity — absent until the invoice is issued or
    # the vendor's copy is entered, which is a normal fact, not an error
    tax_invoice_code: str | None = Field(default=None, max_length=32)
    tax_invoice_number: str | None = Field(default=None, max_length=64)
    extracted_fields: dict[str, Any] = Field(default_factory=dict)
    attachment_id: str | None = None
    sales_order_id: str | None = None
    purchase_order_id: str | None = None
    project_id: str | None = None
    status: str | None = Field(default=None, max_length=30)
    remarks: str | None = Field(default=None, max_length=2000)
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


DeleteInvoiceRequest = delete_request_model("DeleteInvoiceRequest")


class CreateInvoiceRequest(InvoiceBase):
    # the direction decides which counterparty is required; the route says so
    # with a message that names the missing field
    direction: InvoiceDirection
    employee_id: str
    title: str = Field(max_length=200)
    # Lines ride the create, as on quotations and orders: an invoice is raised
    # WITH what it bills, not assembled from an empty shell. One call, one
    # transaction — a bad row rolls the whole document back rather than leaving
    # a half-built draft. Each row follows CreateInvoiceItemRequest's rules
    # minus invoice_id, which is the document being created.
    items: list[InvoiceItemBase] = Field(default_factory=list, max_length=200)
    # a note corrects an earlier invoice and names it; fixed once written
    invoice_kind: Literal["invoice", "credit_note", "debit_note"] = "invoice"
    original_invoice_id: str | None = None

    @model_validator(mode="after")
    def _kind(self) -> "CreateInvoiceRequest":
        if (self.invoice_kind == "invoice") != (self.original_invoice_id is None):
            raise ValueError("a credit or debit note names the invoice it corrects (original_invoice_id); "
                             "an invoice names none")
        return self


class UpdateInvoiceRequest(partial_model("UpdateInvoiceRequestFields", InvoiceBase, exclude=("invoice_no", "employee_id", "source_report_text"))):
    pass


class InvoiceRead(APIModel):
    id: str
    invoice_no: str
    contract_id: str | None = None
    cost_center_id: str | None = None
    direction: InvoiceDirection
    invoice_kind: str = "invoice"
    original_invoice_id: str | None = None
    # present on `reimbursement`: the approved claim this was raised from
    expense_claim_id: str | None = None
    invoice_type: str | None = None
    employee_id: str
    customer_id: str | None = None
    billing_account_id: str | None = None
    vendor_id: str | None = None
    payee_employee_id: str | None = None
    counterparty_name_snapshot: str | None = None
    title: str
    period_start: date | None = None
    period_end: date | None = None
    invoice_date: date | None = None
    due_date: date | None = None
    currency: str
    total_amount: float | None = None
    tax_amount: float | None = None
    # running sum of this invoice's payment applications
    applied_amount: float
    tax_invoice_code: str | None = None
    tax_invoice_number: str | None = None
    extracted_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("extracted_fields_jsonb", "extracted_fields"),
        serialization_alias="extracted_fields",
    )
    attachment_id: str | None = None
    sales_order_id: str | None = None
    purchase_order_id: str | None = None
    project_id: str | None = None
    status: str
    submitted_at: datetime | None = None
    issued_at: datetime | None = None
    remarks: str | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


InvoiceListEnvelope = ListEnvelope[InvoiceRead]


InvoiceEnvelope = Envelope[InvoiceRead]


class InvoiceCreatedRead(InvoiceRead):
    """The create response reads back the lines that rode the call, so the
    caller sees what landed without a second request."""

    items: list[InvoiceItemRead] = Field(default_factory=list)


InvoiceCreatedEnvelope = Envelope[InvoiceCreatedRead]


class InvoiceItemBase(RequestModel):
    invoice_id: str | None = None
    line_no: int | None = Field(default=None, ge=1)
    invoice_item_type: InvoiceItemType = "goods"
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=200)
    # both optional: a pure charge line (freight 300) has neither
    quantity: float | None = Field(default=None, gt=0, le=9_999_999.99)
    unit: str | None = Field(default=None, max_length=50)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    # signed, because a discount line is a negative amount
    amount: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    tax_amount: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    sales_order_item_id: str | None = None
    purchase_order_item_id: str | None = None
    # a payslip's salary line names the pay_histories row it was computed from
    pay_history_id: str | None = None
    # purchase invoices only: the budget line this spend is sent to;
    # inherited from the purchase order line
    budget_line_id: str | None = None
    # a `points` line: the order's redemption it bills
    billing_account_entry_id: str | None = None
    # on a credit or debit note: the original invoice's line this corrects
    original_invoice_item_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateInvoiceItemRequest(InvoiceItemBase):
    invoice_id: str


SaveInvoiceItemRow = save_row_model("SaveInvoiceItemRow", InvoiceItemBase)


class SaveInvoiceLinesRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveInvoiceItemRow] = Field(max_length=200)


class UpdateInvoiceItemRequest(partial_model("UpdateInvoiceItemRequestFields", InvoiceItemBase, exclude=("invoice_id",))):
    # explicit null detaches the line from the order it billed
    pass


class InvoiceItemRead(APIModel):
    id: str
    invoice_id: str
    original_invoice_item_id: str | None = None
    line_no: int | None = None
    invoice_item_type: str
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = None
    spec: str | None = None
    quantity: float | None = None
    unit: str | None = None
    unit_price: float | None = None
    amount: float | None = None
    tax_rate: float | None = None
    tax_amount: float | None = None
    sales_order_item_id: str | None = None
    purchase_order_item_id: str | None = None
    pay_history_id: str | None = None
    budget_line_id: str | None = None
    billing_account_entry_id: str | None = None
    notes: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


InvoiceItemListEnvelope = ListEnvelope[InvoiceItemRead]


InvoiceItemEnvelope = Envelope[InvoiceItemRead]


class CreatePayHistoryRequest(RequestModel):
    """Setting or changing one term of someone's pay.

    There is no "change the amount" call. Posting a new record from a date
    closes whatever was in force for that COMPONENT the day before and opens
    this one, in a single transaction — as two calls they would eventually
    drift, and a compensation history with a hole in it cannot explain a
    payslip.

    State the term in whichever shape fits: an `amount` (12000 a month), a
    `rate` with the `basis` it applies to (3% of collections), or a `formula` in
    words. At least one is required, and a rate without a basis is refused —
    a proportion with nothing to apply it to is not a rule."""

    employee_id: str
    effective_from: date
    component: PayComponentType = "base_salary"
    amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    rate: float | None = Field(default=None, ge=0, le=1000)
    basis: str | None = Field(default=None, max_length=200)
    formula: str | None = Field(default=None, max_length=4000)
    period_type: PayPeriodType = "month"
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    # only for closing a record with no successor (someone leaving)
    effective_thru: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    # the person's own facts that are not the term itself — social-insurance contribution base lives
    # here, where it inherits this table's effective dating for free
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class UpdatePayHistoryRequest(RequestModel):
    """Correcting a mistake, not recording a change — a change is a new record.
    Refused once a payslip has cited this one."""

    amount: float | None = Field(default=None, ge=0, le=9_999_999_999.99)
    rate: float | None = Field(default=None, ge=0, le=1000)
    basis: str | None = Field(default=None, max_length=200)
    formula: str | None = Field(default=None, max_length=4000)
    period_type: PayPeriodType | None = None
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    effective_from: date | None = None
    effective_thru: date | None = None
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] | None = None


class PayHistoryRead(APIModel):
    id: str
    employee_id: str
    component: str
    effective_from: date
    effective_thru: date | None = None
    amount: float | None = None
    rate: float | None = None
    basis: str | None = None
    formula: str | None = None
    period_type: str
    currency: str
    notes: str | None = None
    created_by: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


PayHistoryListEnvelope = ListEnvelope[PayHistoryRead]


PayHistoryEnvelope = Envelope[PayHistoryRead]


class PayHistoryChangeRead(BaseModel):
    """What a raise actually did: the record it opened, and the one it closed."""

    current: PayHistoryRead
    superseded: PayHistoryRead | None = None


PayHistoryChangeEnvelope = Envelope[PayHistoryChangeRead]


PolicyCategory = TypeOptionName


class PublishBusinessRuleRequest(RequestModel):
    """`effective_from` may be moved at publication — a policy approved today
    and applying next month is the ordinary case, not an exception."""

    effective_from: date | None = None
    note: str | None = Field(default=None, max_length=2000)


class RescopeBusinessRuleRequest(RequestModel):
    """Who may read a policy, changed after it was published.

    What the rule SAYS is frozen once published — that is what makes the
    handbook answerable about what people were told. Who may read it is not the
    same kind of fact: it is a standing administrative decision that outlives
    the publication and legitimately changes when a department reorganizes, or
    when a rule announced to management becomes company-wide.

    Treating the two as one thing left a workspace with no remedy at all for a
    policy published to a wider audience than intended: the edit is refused, a
    published policy cannot be deleted, and repealing it retires a rule that is
    still in force. The only way to close it was to stop applying it.
    """

    visibility: Literal["internal", "restricted", "public"]
    required_capability: str | None = Field(default=None, max_length=100)
    note: str | None = Field(default=None, max_length=2000)


class RepealBusinessRuleRequest(RequestModel):
    """Repeal. `effective_thru` is when it STOPS applying, which is usually today
    but need not be — a policy can be repealed retroactively to the day a law
    changed."""

    effective_thru: date | None = None
    note: str | None = Field(default=None, max_length=2000)


RuleKind = Literal["policy", "approval_flow", "data_rule", "linkage"]
SCOPED_RULE_KINDS: tuple[str, ...] = ("approval_flow", "data_rule", "linkage")


class CreateBusinessRuleRequest(RequestModel):
    """Drafting a rule. Publishing is a separate call and, for a policy, a
    separate capability.

    A `policy` needs its own `code` and `category`. A scoped kind needs
    `object_type` (and `entity_kind`, default builtin); its `code` is generated
    from the scope unless given, and `name` separates several sequences on one
    scope (`default` is the one every reader follows)."""

    kind: RuleKind = "policy"
    code: str | None = Field(default=None, min_length=1, max_length=50)
    entity_kind: EntityKind | None = None
    object_type: str | None = Field(default=None, max_length=100)
    name: str | None = Field(default=None, max_length=100)
    category: PolicyCategory | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str = Field(min_length=1)
    summary: str | None = Field(default=None, max_length=2000)
    # the same rule in whatever structure suits an agent that would rather read
    # a figure than a paragraph. Never interpreted by the server.
    rules_json: dict[str, Any] | None = None
    visibility: Literal["internal", "restricted", "public"] = "internal"
    required_capability: str | None = Field(default=None, max_length=100)
    effective_from: date | None = None
    effective_thru: date | None = None
    attachment_id: str | None = None
    owner_employee_id: str | None = None
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class PublishNowBusinessRuleRequest(CreateBusinessRuleRequest):
    """Draft and publish in one transaction — what publishing a workflow
    definition always was. `effective_from` defaults to today."""

    note: str | None = Field(default=None, max_length=2000)


class UpdateBusinessRuleRequest(RequestModel):
    """Drafts only; kind and scope are the row's identity and do not move."""

    category: PolicyCategory | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, min_length=1)
    summary: str | None = Field(default=None, max_length=2000)
    rules_json: dict[str, Any] | None = None
    visibility: Literal["internal", "restricted", "public"] | None = None
    required_capability: str | None = Field(default=None, max_length=100)
    effective_from: date | None = None
    effective_thru: date | None = None
    attachment_id: str | None = None
    owner_employee_id: str | None = None
    custom_fields: dict[str, Any] | None = None




class BusinessRuleRead(APIModel):
    id: str
    kind: str
    code: str
    version: int
    entity_kind: str | None = None
    object_type: str | None = None
    name: str | None = None
    origin: str
    catalog_hash: str | None = None
    category: str | None = None
    title: str
    summary: str | None = None
    body: str
    rules_json: dict[str, Any] | None = None
    visibility: str
    required_capability: str | None = None
    status: str
    effective_from: date | None = None
    effective_thru: date | None = None
    published_at: datetime | None = None
    published_by: str | None = None
    supersedes_id: str | None = None
    attachment_id: str | None = None
    owner_employee_id: str | None = None
    created_by: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


BusinessRuleListEnvelope = ListEnvelope[BusinessRuleRead]


BusinessRuleEnvelope = Envelope[BusinessRuleRead]


class BusinessRulePublishRead(BaseModel):
    """What publishing did: the version now in force, and the one it closed."""

    current: BusinessRuleRead
    superseded: BusinessRuleRead | None = None


BusinessRulePublishEnvelope = Envelope[BusinessRulePublishRead]


class BillingAccountBase(RequestModel):
    account_code: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, max_length=200)
    unit: str | None = Field(default=None, max_length=30)
    customer_id: str | None = None
    vendor_id: str | None = None
    employee_id: str | None = None
    owner_name_snapshot: str | None = Field(default=None, max_length=200)
    # how far the balance may go negative; 0 means no overdraft
    credit_limit: float = Field(default=0, ge=0, le=9_999_999_999.99)
    valid_from: date | None = None
    valid_until: date | None = None
    status: BillingAccountStatus = "active"
    external_account_id: str | None = Field(default=None, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    remarks: str | None = Field(default=None, max_length=2000)
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateBillingAccountRequest(BillingAccountBase):
    name: str = Field(max_length=200)
    # decides which owner is required, which vocabulary `unit` is checked
    # against, and whether a payment may ever settle against this account
    unit_type: BillingAccountUnitType
    unit: str = Field(max_length=30)
    # an opening balance is recorded as the account's first entry, never as a
    # column — the balance must always be the ledger's sum
    opening_balance: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)


UpdateBillingAccountRequest = partial_model("UpdateBillingAccountRequest", BillingAccountBase, exclude=("account_code", "unit", "customer_id", "vendor_id", "employee_id", "source_report_text"))


DeleteBillingAccountRequest = delete_request_model("DeleteBillingAccountRequest")


class BillingAccountRead(APIModel):
    id: str
    account_code: str
    name: str
    unit_type: BillingAccountUnitType
    unit: str
    customer_id: str | None = None
    vendor_id: str | None = None
    employee_id: str | None = None
    owner_name_snapshot: str | None = None
    credit_limit: float
    # running sum of this account's entries
    balance: float
    # balance + credit_limit: what may still be spent
    available_amount: float
    valid_from: date | None = None
    valid_until: date | None = None
    status: BillingAccountStatus
    external_account_id: str | None = None
    description: str | None = None
    remarks: str | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


BillingAccountListEnvelope = ListEnvelope[BillingAccountRead]


BillingAccountEnvelope = Envelope[BillingAccountRead]


class BillingAccountEntryRead(APIModel):
    """One movement. Rows are immutable — a correction is a second row with the
    opposite sign, never an edit of this one."""

    id: str
    billing_account_id: str
    amount: float
    reason: str
    description: str | None = None
    entity_type: str | None = None
    entity_id: str | None = None
    expires_at: datetime | None = None
    effective_at: datetime
    idempotency_key: str | None = None
    created_by: str | None = None
    created_at: datetime


BillingAccountEntryListEnvelope = ListEnvelope[BillingAccountEntryRead]


class PostBillingAccountEntryLine(RequestModel):
    # signed: positive adds, negative spends or reverses — at most two
    # decimals, the ledger's own precision: a half-cent that the running
    # balance rounds one way and the row another is how the sum and the
    # total parted company (review R09)
    amount: float = Field(ge=-9_999_999_999.99, le=9_999_999_999.99)

    @field_validator("amount")
    @classmethod
    def _two_decimals(cls, v: float) -> float:
        from decimal import Decimal

        if Decimal(str(v)).as_tuple().exponent < -2:
            raise ValueError("amount carries more than two decimals — the ledger records cents, quantise before posting")
        return v
    reason: BillingAccountEntryReason
    description: str | None = Field(default=None, max_length=500)
    # what caused this movement, when it is a record in the system
    entity_type: str | None = Field(default=None, max_length=50)
    entity_id: str | None = None
    # only meaningful on a points account
    expires_at: datetime | None = None
    effective_at: datetime | None = None


class ExpireBillingAccountEntryLine(RequestModel):
    # the earn batch that lapses, and how much of it — at most the batch
    entry_id: str
    amount: float = Field(gt=0, le=9_999_999_999.99)
    description: str | None = Field(default=None, max_length=500)


class ExpireBillingAccountEntriesRequest(RequestModel):
    lines: list[ExpireBillingAccountEntryLine] = Field(min_length=1, max_length=200)


class PostBillingAccountEntriesResult(BaseModel):
    entries: list[BillingAccountEntryRead]
    balance: float
    available_amount: float


PostBillingAccountEntriesEnvelope = Envelope[PostBillingAccountEntriesResult]


class ChargedDocumentRead(BaseModel):
    """One document still drawing on an account's credit: a charged order not
    yet fully billed, or a charged invoice not yet settled. `occupied` is the
    part still counted against the account; `consumed` is what has already
    moved on (billed by same-account invoices, or settled by payments)."""

    id: str
    kind: str
    number: str | None = None
    title: str | None = None
    total: float
    consumed: float
    occupied: float


class BillingAccountDetailRead(BaseModel):
    account: BillingAccountRead
    # most recent movements first
    entries: list[BillingAccountEntryRead]
    balance: float
    credit_limit: float
    # balance + credit_limit - exposure: what one more charge is measured
    # against. Exposure was always zero before charging existed, so old
    # readers keep seeing the number they always saw.
    available_amount: float
    exposure_amount: float = 0.0
    charged_orders: list[ChargedDocumentRead] = []
    charged_invoices: list[ChargedDocumentRead] = []
    # positive entries past or nearing expiry that nothing has expired yet —
    # empty on a money account
    expiring_amount: float
    expiring_entry_count: int


BillingAccountDetailEnvelope = Envelope[BillingAccountDetailRead]


class ExpiringBillingAccountEntriesRead(BaseModel):
    """What the expiry sweep works from: earn entries whose `expires_at` has
    passed the given date and which no `expired` entry points at yet."""

    billing_account_id: str
    unit: str
    balance: float
    before: datetime
    entries: list[BillingAccountEntryRead]
    # the sum of those entries, NOT the amount that should be expired — how much
    # of each batch survives redemption is the tenant's FIFO question, answered
    # by the agent against the workflow definition
    expiring_amount: float


ExpiringBillingAccountEntriesEnvelope = Envelope[ExpiringBillingAccountEntriesRead]


class PaymentApplicationRead(APIModel):
    """One settlement application fact. Rows are immutable — a correction is a second row with a
    negative amount, never an edit of this one."""

    id: str
    payment_id: str
    applied_to_type: PaymentApplicationTarget
    applied_to_id: str
    invoice_item_id: str | None = None
    amount_applied: float
    # across currencies: what it settled on the target, in the target's
    # currency, and the rate stated (one unit of the payment's currency)
    target_amount: float | None = None
    exchange_rate: float | None = None
    exchange_rate_id: str | None = None
    note: str | None = None
    idempotency_key: str | None = None
    applied_at: datetime
    created_by: str | None = None
    created_at: datetime


PaymentApplicationListEnvelope = ListEnvelope[PaymentApplicationRead]


class InvoiceItemDetailRead(InvoiceItemRead):
    product: PurchaseProductReferenceRead | None = None
    sku: PurchaseSkuReferenceRead | None = None


class InvoiceOrderMatchLineRead(BaseModel):
    """One order line, against everything invoiced for it. `received_quantity`
    is present only on the purchase side — the sales side has no receiving
    fact, so a two-way match is all there is to report there."""

    order_item_id: str
    line_no: int | None = None
    product_name: str | None = None
    ordered_quantity: float
    ordered_amount: float | None = None
    received_quantity: float | None = None
    # summed across EVERY invoice pinned to this order line, not just this one
    billed_quantity: float
    billed_amount: float
    # billed - ordered, and billed - received; positive means over-billed
    quantity_variance: float
    receipt_variance: float | None = None


class InvoiceOrderMatchRead(BaseModel):
    """Three-way matching as facts, not as a verdict. The server reports what was ordered,
    what arrived and what has been billed; whether a gap is acceptable is the
    agent's judgment against the tenant's workflow definition — a tolerance
    baked in here would be business policy in the record layer."""

    order_type: Literal["sales_order", "purchase_order"]
    order_id: str
    order_no: str
    order_status: str
    lines: list[InvoiceOrderMatchLineRead]
    # document-level roll-up across every invoice against this order
    ordered_total: float
    billed_total: float
    unbilled_total: float
    # lines this invoice bills that are not pinned to any order line — they
    # cannot be matched, and saying so is more useful than omitting them
    unmatched_line_count: int


class InvoiceDetailRead(BaseModel):
    # what `POST …/save` takes as expected_revision
    revision: str | None = None
    invoice: InvoiceRead
    items: list[InvoiceItemDetailRead]
    approval_records: list[ApprovalRecordRead]
    # present when the invoice names the order it bills
    order_match: InvoiceOrderMatchRead | None = None
    # every settlement application against this invoice, oldest first — including counter-entries
    applications: list[PaymentApplicationRead]
    # the line sum; the declared header total may legitimately differ (rounding adjustment,
    # a header-only invoice with no lines at all) — /detail reports both and
    # the agent judges the gap, as on quotations and orders
    computed_total: float
    computed_tax_total: float
    # what settlement is measured against: the declared total when there is
    # one, else the line sum
    billed_total: float
    applied_amount: float
    # billed_total - applied_amount; the number aging and collection work from
    outstanding_amount: float


InvoiceDetailEnvelope = Envelope[InvoiceDetailRead]


class PaymentBase(RequestModel):
    payment_no: str | None = Field(default=None, max_length=64)
    # the contract this payment settles or prepays (a deposit), when any
    contract_id: str | None = None
    payment_method: PaymentMethod | None = None
    employee_id: str | None = None
    customer_id: str | None = None
    vendor_id: str | None = None
    payee_employee_id: str | None = None
    counterparty_name_snapshot: str | None = Field(default=None, max_length=200)
    payment_date: date | None = None
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    bank_account: str | None = Field(default=None, max_length=200)
    # the account the money is going to / came from — what a payment approver
    # compares against the vendor's master record before releasing funds
    counterparty_account: str | None = Field(default=None, max_length=200)
    reference_no: str | None = Field(default=None, max_length=100)
    attachment_id: str | None = None
    status: str | None = Field(default=None, max_length=30)
    remarks: str | None = Field(default=None, max_length=2000)
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreatePaymentRequest(PaymentBase):
    direction: PaymentDirection
    employee_id: str | None = None
    amount: float = Field(gt=0, le=9_999_999_999.99)


class UpdatePaymentRequest(partial_model("UpdatePaymentRequestFields", PaymentBase, exclude=("payment_no", "employee_id", "source_report_text"))):
    amount: float | None = Field(default=None, gt=0, le=9_999_999_999.99)


DeletePaymentRequest = delete_request_model("DeletePaymentRequest")


class PaymentRead(APIModel):
    id: str
    payment_no: str
    contract_id: str | None = None
    direction: PaymentDirection
    payment_method: str | None = None
    employee_id: str | None = None
    customer_id: str | None = None
    vendor_id: str | None = None
    payee_employee_id: str | None = None
    counterparty_name_snapshot: str | None = None
    payment_date: date | None = None
    amount: float
    currency: str
    # amount - applied_amount is the advance receipt/prepayment balance still looking for a home
    applied_amount: float
    bank_account: str | None = None
    counterparty_account: str | None = None
    reference_no: str | None = None
    attachment_id: str | None = None
    status: str
    submitted_at: datetime | None = None
    paid_at: datetime | None = None
    remarks: str | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime


PaymentListEnvelope = ListEnvelope[PaymentRead]


PaymentEnvelope = Envelope[PaymentRead]


class SettlementTargetRead(BaseModel):
    """What one document looks like after the applications against it — the
    numbers a collection or payables agent reasons over.

    A billing account reports the last two fields instead of the first three: a
    deposit is not a claim, so it has no total to settle and nothing
    outstanding — it has a balance and a spendable amount."""

    applied_to_type: PaymentApplicationTarget
    applied_to_id: str
    label: str
    currency: str
    settleable_total: float | None = None
    applied_amount: float | None = None
    outstanding_amount: float | None = None
    # accounts only
    balance: float | None = None
    available_amount: float | None = None


class PaymentApplicationDetailRead(PaymentApplicationRead):
    target: SettlementTargetRead | None = None


class PaymentLandingRead(BaseModel):
    """One register line that carries the payment: its own line (`direct`)
    or the line that settles its batch (`batch`). The bank's facts about this
    payment only — never the account's balance or its other lines."""

    trans_id: str
    via: Literal["direct", "batch"]
    fin_account_id: str
    fin_account_name: str | None = None
    trans_date: date | None = None
    amount: float
    gross_amount: float | None = None
    fee_amount: float | None = None
    reference_no: str | None = None


class PaymentDetailRead(BaseModel):
    payment: PaymentRead
    approval_records: list[ApprovalRecordRead]
    # every application this payment made, oldest first, including reversals
    applications: list[PaymentApplicationDetailRead]
    applied_amount: float
    # what is still looking for a document to settle: advance receipt on an inbound
    # payment, advance payment on an outbound one
    unapplied_amount: float
    # where the bank carried it (review 2026-10-26, finding 4): the register
    # lines linked to it, what they carry, and what no bank line shows yet
    cash_landings: list[PaymentLandingRead] = Field(default_factory=list)
    landed_amount: float = 0.0
    unlanded_amount: float = 0.0


PaymentDetailEnvelope = Envelope[PaymentDetailRead]


def require_cents(value: float, field: str) -> float:
    """Money is kept to the cent (NUMERIC(12,2)). A finer value would be
    rounded by the database row by row after the API had already summed the
    unrounded figures, and the running total would stop equalling its rows
    (deep-test F4, 2026-09-24: two lines of 0.016 stored as 0.02 + 0.02 under
    a total of 0.03). Refused at the boundary, so what is summed is what is
    stored."""
    if Decimal(str(value)).as_tuple().exponent < -2:
        raise ValueError(f"{field} has more than two decimals ({value}); money is recorded to the cent")
    return value


class ApplyPaymentLine(RequestModel):
    applied_to_type: PaymentApplicationTarget
    applied_to_id: str
    # signed: a negative amount is the counter-entry that reverses an earlier
    # application. Zero would be a no-op row in an append-only ledger.
    amount_applied: float = Field(ge=-9_999_999_999.99, le=9_999_999_999.99)
    # optional line-level refinement when the target is an invoice
    invoice_item_id: str | None = None
    note: str | None = Field(default=None, max_length=500)
    # Only when the payment and the target are in different currencies
    # (an invoice or an expense claim): what this settles on the target, in
    # the target's currency, same sign as amount_applied; and the rate the
    # bank used — one unit of the payment's currency in the target's. The
    # server checks amount_applied × exchange_rate = target_amount to the cent
    # and never converts on its own.
    target_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    exchange_rate: float | None = Field(default=None, gt=0)
    # the rate fact cited (GET /exchange-rates/lookup), when there is one
    exchange_rate_id: str | None = None

    @field_validator("amount_applied")
    @classmethod
    def _to_the_cent(cls, value: float) -> float:
        return require_cents(value, "amount_applied")

    @model_validator(mode="after")
    def _converted_together(self) -> "ApplyPaymentLine":
        if (self.target_amount is None) != (self.exchange_rate is None):
            raise ValueError("a cross-currency line states target_amount and exchange_rate together")
        if self.exchange_rate_id is not None and self.exchange_rate is None:
            raise ValueError("exchange_rate_id cites the rate a cross-currency line states in exchange_rate")
        if self.target_amount is not None:
            require_cents(self.target_amount, "target_amount")
            if (self.target_amount > 0) != (self.amount_applied > 0) or self.target_amount == 0:
                raise ValueError("target_amount has the same sign as amount_applied")
        return self


class ApplyPaymentRequest(RequestModel):
    lines: list[ApplyPaymentLine] = Field(min_length=1, max_length=200)
    # agents retry, and this writes money: repeating a call with the same key
    # returns what was recorded instead of applying twice
    idempotency_key: str | None = Field(default=None, max_length=64)


class ApplyPaymentResult(BaseModel):
    applications: list[PaymentApplicationRead]
    # the payment after this call
    applied_amount: float
    unapplied_amount: float
    # and each document it touched
    targets: list[SettlementTargetRead]
    # true when an idempotency key replayed an earlier call — nothing was written
    replayed: bool = False


ApplyPaymentEnvelope = Envelope[ApplyPaymentResult]


class SalesQuotationDetailRead(BaseModel):
    # a hash of the header, live lines and adjustments as read — what
    # `POST …/save` takes as expected_revision
    revision: str | None = None
    quotation: SalesQuotationRead
    items: list[SalesQuotationItemDetailRead]
    approval_records: list[ApprovalRecordRead]
    attachments: list[AttachmentRead]
    # every revision sharing this quote_number, oldest first — the negotiation
    # trail is a fact agents reason over
    revisions: list[SalesQuotationRead]
    # F-38: the approval facts of the revisions this one superseded — a
    # condition attached to v1 is read here when v2 is quoted and ordered
    prior_approval_records: list[ApprovalRecordRead] = Field(default_factory=list)
    # header- and line-level adjustments, oldest first
    adjustments: list[SalesQuotationAdjustmentRead]
    # pricing facts for the approval-flow agent's calibration: the line sum
    # is arithmetic, the declared header total may legitimately differ (rounding adjustment)
    # — judging the gap is the agent's job
    computed_total: float
    # signed sum of adjustments, and the line sum with adjustments applied —
    # the number the declared total_amount should now match; any residual
    # gap is undocumented and worth an approver's question
    adjustments_total: float
    adjusted_total: float
    unpriced_item_count: int
    # lines whose product has SKUs but whose sku_id is still null
    pending_sku_count: int


SalesQuotationDetailEnvelope = Envelope[SalesQuotationDetailRead]


class SalesOrderBase(RequestModel):
    employee_id: str | None = None
    # server-allocated when omitted; bring your own for tenant conventions
    order_no: str | None = Field(default=None, max_length=64)
    quotation_id: str | None = None
    opportunity_id: str | None = None
    source_quote_number: str | None = Field(default=None, max_length=64)
    customer_id: str | None = None
    customer_identity_id: str | None = None
    billing_account_id: str | None = None
    customer_name_snapshot: str | None = Field(default=None, max_length=200)
    store_id: str | None = None
    contract_id: str | None = None
    contact_name: str | None = Field(default=None, max_length=200)
    contact_phone: str | None = Field(default=None, max_length=50)
    ship_to_address: str | None = Field(default=None, max_length=500)
    title: str | None = Field(default=None, max_length=200)
    project_id: str | None = None
    contract_no: str | None = Field(default=None, max_length=64)
    order_date: date | None = None
    promised_date: date | None = None
    currency: str = Field(default="CNY", min_length=3, max_length=3)
    payment_terms: str | None = Field(default=None, max_length=2000)
    delivery_terms: str | None = Field(default=None, max_length=2000)
    total_amount: float | None = Field(default=None, ge=-9_999_999_999.99, le=9_999_999_999.99)
    status: OrderStatus | None = None
    logistics_company: str | None = Field(default=None, max_length=100)
    logistics_tracking_no: str | None = Field(default=None, max_length=100)
    remarks: str | None = Field(default=None, max_length=2000)
    source_report_text: str | None = Field(default=None, max_length=10000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)


class CreateSalesOrderRequest(SalesOrderBase):
    employee_id: str | None = None
    title: str = Field(max_length=200)
    # 'return' records a customer return in this same table under its own
    # state machine; identity, not editable after create
    order_kind: Literal["order", "return"] = "order"
    # returns only: the order this return reverses (one order, many returns)
    original_order_id: str | None = None
    items: list[SalesOrderItemBase] = Field(default_factory=list, max_length=200)
    # stated with the document, as bulk import already allows (gap 6)
    adjustments: list[InlineAdjustmentRow] = Field(default_factory=list, max_length=50)


class UpdateSalesOrderRequest(partial_model("UpdateSalesOrderRequestFields", SalesOrderBase, exclude=("employee_id", "order_no", "opportunity_id"))):
    # returns only: a return recorded before its order was known gains the
    # linkage later. order_kind is identity and has no update field.
    original_order_id: str | None = None
    # F-65: the business moments, when they differ from the PATCH's own
    shipped_at: datetime | None = None
    signed_at: datetime | None = None


DeleteSalesOrderRequest = delete_request_model("DeleteSalesOrderRequest")


RestoreSalesOrderRequest = restore_request_model("RestoreSalesOrderRequest")


SubmitSalesOrderRequest = submit_request_model("SubmitSalesOrderRequest")


class SalesOrderRead(APIModel):
    id: str
    order_no: str
    order_kind: str
    original_order_id: str | None = None
    supersedes_order_id: str | None = None
    opportunity_id: str | None = None
    quotation_id: str | None = None
    source_quote_number: str | None = None
    employee_id: str | None = None
    customer_id: str | None = None
    customer_identity_id: str | None = None
    billing_account_id: str | None = None
    customer_name_snapshot: str | None = None
    store_id: str | None = None
    store_name: str | None = None
    contract_id: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    ship_to_address: str | None = None
    title: str
    project_id: str | None = None
    contract_no: str | None = None
    order_date: date | None = None
    promised_date: date | None = None
    currency: str
    payment_terms: str | None = None
    delivery_terms: str | None = None
    total_amount: float | None = None
    applied_amount: float = 0.0
    status: OrderStatus
    submitted_at: datetime | None = None
    shipped_at: datetime | None = None
    signed_at: datetime | None = None
    logistics_company: str | None = None
    logistics_tracking_no: str | None = None
    remarks: str | None = None
    source_report_text: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


SalesOrderListEnvelope = ListEnvelope[SalesOrderRead]




SalesOrderItemAttributionStatus = Literal["attributed", "unattributed"]


class SalesOrderItemAttributionRow(RequestModel):
    """One staff attribution share on a sales order line."""

    employee_id: str | None = None
    attribution_status: SalesOrderItemAttributionStatus | None = None
    share_ratio: float = Field(gt=0, le=1)
    share_amount: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    eligible_for_ranking: bool | None = None
    role: str | None = Field(default=None, max_length=50)
    notes: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ReplaceSalesOrderItemAttributionsRequest(RequestModel):
    attributions: list[SalesOrderItemAttributionRow] = Field(default_factory=list, max_length=50)


class SalesOrderItemAttributionRead(APIModel):
    id: str
    order_item_id: str
    order_id: str | None = None
    employee_id: str | None = None
    employee_name: str | None = None
    attribution_status: SalesOrderItemAttributionStatus
    share_ratio: float
    share_amount: float | None = None
    eligible_for_ranking: bool
    role: str | None = None
    notes: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime | None = None


SalesOrderItemAttributionListEnvelope = ListEnvelope[SalesOrderItemAttributionRead]


class SalesOrderItemBase(RequestModel):
    order_id: str | None = None
    original_order_item_id: str | None = None
    line_no: int | None = Field(default=None, ge=1)
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = Field(default=None, max_length=200)
    spec: str | None = Field(default=None, max_length=200)
    quantity: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    unit: str | None = Field(default=None, max_length=50)
    list_price_snapshot: float | None = Field(default=None, ge=0, le=9_999_999.99)
    unit_price: float | None = Field(default=None, ge=0, le=9_999_999.99)
    amount: float | None = Field(default=None, ge=-9_999_999.99, le=9_999_999.99)
    preserve_amount_variance: bool = False
    tax_rate: float | None = Field(default=None, ge=0, le=100)
    is_gift: bool = False
    promised_date: date | None = None
    attachment_id: str | None = None
    notes: str | None = Field(default=None, max_length=2000)
    custom_fields: dict[str, Any] = Field(default_factory=dict)
    attributions: list[SalesOrderItemAttributionRow] = Field(default_factory=list, max_length=50)
    # the price rule this line's price came from; refused (422, with the
    # reasons) unless it applied to the line on the order's day
    price_rule_id: str | None = None

    @field_validator("quantity")
    @classmethod
    def _quantity_non_zero(cls, v: float | None) -> float | None:
        if v is not None and v == 0:
            raise ValueError("quantity must be non-zero")
        return v


class CreateSalesOrderItemRequest(SalesOrderItemBase):
    order_id: str
    quantity: float = Field(ge=-9_999_999.99, le=9_999_999.99)


UpdateSalesOrderItemRequest = partial_model("UpdateSalesOrderItemRequest", SalesOrderItemBase, exclude=("order_id",))


class SalesOrderItemRead(APIModel):
    id: str
    order_id: str
    original_order_item_id: str | None = None
    # the order's own number, read beside its id at answer time
    order_no: str | None = None
    line_no: int | None = None
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = None
    spec: str | None = None
    quantity: float
    unit: str | None = None
    list_price_snapshot: float | None = None
    unit_price: float | None = None
    amount: float | None = None
    tax_rate: float | None = None
    is_gift: bool
    promised_date: date | None = None
    attachment_id: str | None = None
    notes: str | None = None
    price_rule_id: str | None = None
    custom_fields_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("custom_fields_jsonb", "custom_fields"),
        serialization_alias="custom_fields",
    )
    created_at: datetime
    updated_at: datetime | None = None


class LinkedPurchaseItemRead(BaseModel):
    """A purchase line filed to fulfil this order line (procure-to-order). The
    request's status is the supply signal a fulfilment agent reads before
    shipping — a zero-inventory order line with no ordered purchase behind it has
    nothing to ship."""

    id: str
    request_id: str
    request_status: str
    quantity: float
    unit_price: float | None = None


SalesOrderItemListEnvelope = ListEnvelope[SalesOrderItemRead]
SalesOrderItemEnvelope = Envelope[SalesOrderItemRead]


class SalesOrderItemDetailRead(SalesOrderItemRead):
    """Order line plus tenant-scoped catalog labels used by reviewers."""

    product: QuotationProductReferenceRead | None = None
    sku: QuotationSkuReferenceRead | None = None
    sku_pending: bool = False
    # procure-to-order lines filed against this line, oldest first
    purchase_items: list[LinkedPurchaseItemRead] = Field(default_factory=list)
    # multi-staff attributions on this line (empty when single-owner/unsplit)
    attributions: list[SalesOrderItemAttributionRead] = Field(default_factory=list)


class QuoteDriftRead(BaseModel):
    """What was agreed, against what was ordered — as arithmetic, not a verdict.

    A live E2E found an order 10.29% above its quotation confirmed with nobody
    looking. The agent had disclosed the gap in prose, which is the weakest
    place for a number to live: it could be computed, so it could also be
    computed differently, or not at all.

    So the server states it. It does NOT decide what an acceptable gap is —
    that is the tenant's, written in the workflow definition the flow agent
    reads — and it does not gate anything on it. Both bases are reported
    because the comparison is only meaningful if you can see what was
    compared: a document's total is its declared `total_amount` when it has
    one, and its line sum when it does not, and comparing a declared total
    against a line sum is a different question from comparing like with like.
    """

    quote_total: float
    # "declared" (the header's own total_amount) or "line_sum" (lines plus
    # adjustments, which is what the total means when none was declared)
    quote_basis: str
    order_total: float
    order_basis: str
    # order − quote: positive means the customer is being charged more than
    # the quotation they accepted
    amount: float
    # null when the quotation totals zero — a percentage of nothing is not 0%,
    # it is undefined, and reporting 0 there would read as "no drift"
    percent: float | None = None


class FulfilmentLineRead(BaseModel):
    """One order line against what has left the warehouse for it: shipped
    is the sum of posted outbound shipment lines for the same product and
    SKU, allocated to order lines in line order when several share one."""
    order_item_id: str
    line_no: int | None = None
    product_id: str | None = None
    sku_id: str | None = None
    product_name_snapshot: str | None = None
    ordered: float
    shipped: float
    outstanding: float


class FulfilmentBacklogRowRead(BaseModel):
    """A confirmed order the warehouse has not fully shipped — the
    structured shortage the flow chases (E-22/E-27), with or without a
    promised date."""
    order_id: str
    order_no: str
    status: str
    employee_id: str | None = None
    store_id: str | None = None
    customer_name_snapshot: str | None = None
    promised_date: date | None = None
    submitted_at: datetime | None = None
    days_waiting: int
    shipments_posted: int
    open_todo_count: int
    lines: list[FulfilmentLineRead]


FulfilmentBacklogEnvelope = ListEnvelope[FulfilmentBacklogRowRead]


# --- whole-document saves: lines and adjustments restated in one call ------------
#
# `POST /<collection>/{id}/save` restates a document's live lines (and, where
# the family has them, its adjustments) as a DIFF against what is there: a row
# with an id updates that line, a row without one adds a line, a live line
# not listed is removed. The header stays with PATCH. `expected_revision` is
# the detail's `revision` when the caller read it; a stale one is a 409, so
# two agents editing one draft cannot overwrite each other blind. The gates
# are the single-row paths' gates: editable state, owner, capability.


class SaveSalesQuotationItem(SalesQuotationItemBase):
    id: str | None = None


class SaveSalesOrderItem(SalesOrderItemBase):
    id: str | None = None


class SavePurchaseOrderItem(PurchaseOrderItemBase):
    id: str | None = None


class SavePurchaseRequestItem(PurchaseRequestItemBase):
    id: str | None = None


class SaveSalesQuotationRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveSalesQuotationItem] = Field(min_length=1, max_length=200)
    adjustments: list[SaveAdjustmentRow] = Field(default_factory=list, max_length=50)


class SaveSalesOrderRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SaveSalesOrderItem] = Field(min_length=1, max_length=200)
    adjustments: list[SaveAdjustmentRow] = Field(default_factory=list, max_length=50)


class SavePurchaseOrderRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SavePurchaseOrderItem] = Field(min_length=1, max_length=200)
    adjustments: list[SaveAdjustmentRow] = Field(default_factory=list, max_length=50)


class SavePurchaseRequestRequest(RequestModel):
    expected_revision: str = Field(min_length=64, max_length=64)
    items: list[SavePurchaseRequestItem] = Field(min_length=1, max_length=200)


class SavedLinesRead(BaseModel):
    id: str
    revision: str
    items: list[dict[str, Any]]
    adjustments: list[dict[str, Any]] = Field(default_factory=list)


SavedLinesEnvelope = Envelope[SavedLinesRead]


class SalesOrderDetailRead(BaseModel):
    # a hash of the header, live lines and adjustments as read — what
    # `POST …/save` takes as expected_revision
    revision: str | None = None
    order: SalesOrderRead
    items: list[SalesOrderItemDetailRead]
    # what has shipped against each line (posted outbound legs) — the fact
    # behind "all lines shipped" and "partially shipped", per line
    fulfilment: list[FulfilmentLineRead]
    # the live draft that replaced this order, when `/revise` was used on it —
    # the reverse of `supersedes_order_id`, so a cancelled order says where
    # its work went without a second list call
    superseded_by: SalesOrderRead | None = None
    approval_records: list[ApprovalRecordRead]
    attachments: list[AttachmentRead]
    # the won quotation this order fulfils, when linked — the closure fact
    quotation: SalesQuotationRead | None = None
    # present only when a quotation is linked: there is no baseline otherwise,
    # and a drift of 0 against nothing would be a lie
    quote_drift: QuoteDriftRead | None = None
    # header- and line-level adjustments, oldest first
    adjustments: list[SalesOrderAdjustmentRead]
    computed_total: float
    adjustments_total: float
    adjusted_total: float
    unpriced_item_count: int
    pending_sku_count: int


SalesOrderDetailEnvelope = Envelope[SalesOrderDetailRead]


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


class CustomerRelationBase(RequestModel):
    related_customer_id: str | None = None
    # the workspace's customer_relation_type vocabulary, said from the
    # subject's side: customer_id IS the relation_type OF related_customer_id
    relation_type: str | None = Field(default=None, max_length=50)
    effective_from: date | None = None
    effective_to: date | None = None
    remarks: str | None = Field(default=None, max_length=2000)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _period(self) -> "CustomerRelationBase":
        f, t = self.effective_from, self.effective_to
        if f is not None and t is not None and t < f:
            raise ValueError("effective_to must not precede effective_from")
        return self


class CreateCustomerRelationRequest(CustomerRelationBase):
    customer_id: str
    related_customer_id: str
    relation_type: str = Field(max_length=50)


UpdateCustomerRelationRequest = partial_model("UpdateCustomerRelationRequest", CustomerRelationBase)


class CustomerRelationRead(APIModel):
    id: str
    customer_id: str
    related_customer_id: str
    relation_type: str
    effective_from: date | None = None
    effective_to: date | None = None
    remarks: str | None = None
    metadata_jsonb: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_jsonb", "metadata"),
        serialization_alias="metadata",
    )
    created_at: datetime
    updated_at: datetime


class CustomerRelationSideRead(CustomerRelationRead):
    """A relation as seen from one customer: `other_customer_id` is the
    other party, `relation_type_here` the type read from this side (the
    reverse of the row's when this customer is the row's object)."""

    other_customer_id: str
    other_customer_name: str | None = None
    relation_type_here: str
    direction: Literal["subject", "object"]


CustomerRelationListEnvelope = ListEnvelope[CustomerRelationRead]
CustomerRelationEnvelope = Envelope[CustomerRelationRead]
CustomerRelationSideListEnvelope = ListEnvelope[CustomerRelationSideRead]


class CustomerDetailRead(BaseModel):
    """The customer with what a visit brief needs in one read: its people,
    its open deals, the last contacts with it, what is scheduled, the last
    messages, its recent quotations and orders (F-16), and the customers it
    is related to."""

    customer: CustomerRead
    contacts: list[CustomerContactRead]
    relations: list[CustomerRelationSideRead] = Field(default_factory=list)
    opportunities: list[OpportunityRead]
    activities: list[ActivityRead]
    events: list[EventRead]
    communications: list[CommunicationEventRead]
    quotations: list[SalesQuotationRead]
    orders: list[SalesOrderRead]
    territory: TerritoryRead | None = None


CustomerDetailEnvelope = Envelope[CustomerDetailRead]


class ProjectDetailRead(BaseModel):
    """The project and where it came from, in one read: the customer it is
    for, the deal it came from, the contract it runs under, who owns it, and
    every party to it (plan 2026-10-14)."""

    project: ProjectRead
    customer: CustomerRead | None = None
    opportunity: OpportunityRead | None = None
    contract: ContractRead | None = None
    owner_employee_name: str | None = None
    parties: list[DocumentPartyDetailRead] = Field(default_factory=list)


ProjectDetailEnvelope = Envelope[ProjectDetailRead]


# --- the book (plan docs/plans/accounting-core-2026-11-08.md) ------------------

LedgerAccountType = Literal["asset", "liability", "equity", "income", "expense"]
LedgerSubledger = Literal["customer", "vendor", "employee"]
JOURNAL_MONEY_MAX = 999_999_999_999.99


class AccountingSettingsRequest(RequestModel):
    functional_currency: str = Field(min_length=3, max_length=3)
    retained_earnings_account_id: str | None = None
    # the month the financial year starts; unchanged when omitted
    fiscal_year_start_month: int | None = Field(default=None, ge=1, le=12)


class AccountingSettingsRead(APIModel):
    functional_currency: str
    retained_earnings_account_id: str | None = None
    fiscal_year_start_month: int = 1
    updated_at: datetime


# null until the functional currency is set
AccountingSettingsEnvelope = Envelope[AccountingSettingsRead | None]


class LedgerAccountBase(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    parent_id: str | None = None
    # every line on the account names a party of this kind
    subledger: LedgerSubledger | None = None
    # a foreign-currency account: its lines carry the amount in this currency
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    status: Literal["active", "archived"] = "active"
    description: str | None = Field(default=None, max_length=4000)
    # a bank or cash account: the cash summary follows money in and out of it.
    # Only an asset account; its sub-accounts are cash too.
    is_cash: bool = False


class CreateLedgerAccountRequest(LedgerAccountBase):
    account_code: str = Field(min_length=1, max_length=32)
    account_type: LedgerAccountType


class UpdateLedgerAccountRequest(partial_model("UpdateLedgerAccountFields", LedgerAccountBase)):
    # identity: refused once the account has lines
    account_code: str | None = Field(default=None, min_length=1, max_length=32)
    account_type: LedgerAccountType | None = None


class LedgerAccountRead(APIModel):
    id: str
    account_code: str
    name: str
    account_type: str
    parent_id: str | None = None
    subledger: str | None = None
    currency: str | None = None
    status: str
    description: str | None = None
    is_cash: bool = False
    # has live sub-accounts: takes no lines, its balance is theirs
    summary: bool = False
    created_at: datetime
    updated_at: datetime


LedgerAccountEnvelope = Envelope[LedgerAccountRead]
LedgerAccountListEnvelope = ListEnvelope[LedgerAccountRead]


class AccountingPeriodRead(APIModel):
    id: str
    period_start: date
    period_end: date
    status: str
    closed_at: datetime | None = None
    closed_by: str | None = None


AccountingPeriodEnvelope = Envelope[AccountingPeriodRead]
AccountingPeriodListEnvelope = ListEnvelope[AccountingPeriodRead]


class PeriodActionRequest(RequestModel):
    """Close or reopen one month: any day in it names it."""

    period: date
    reason: str | None = Field(default=None, max_length=2000)


class JournalLineInput(RequestModel):
    ledger_account_id: str
    debit: float = Field(default=0, ge=0, le=JOURNAL_MONEY_MAX)
    credit: float = Field(default=0, ge=0, le=JOURNAL_MONEY_MAX)
    # a converted amount: its original currency and amount, and the rate used
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    # a magnitude, like debit and credit: the side says which way it moved.
    # 0 on an exchange-difference line (a revaluation): the book figure moves,
    # the foreign one does not
    foreign_amount: float | None = Field(default=None, ge=0, le=JOURNAL_MONEY_MAX)
    exchange_rate: float | None = Field(default=None, gt=0)
    # the rate fact the conversion used (GET /exchange-rates/lookup): it must
    # be the line's currency against the book's, at exchange_rate
    exchange_rate_id: str | None = None
    customer_id: str | None = None
    vendor_id: str | None = None
    employee_id: str | None = None
    cost_center_id: str | None = None
    project_id: str | None = None
    description: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _one_side(self) -> "JournalLineInput":
        require_cents(self.debit, "debit")
        require_cents(self.credit, "credit")
        if self.foreign_amount is not None:
            require_cents(self.foreign_amount, "foreign_amount")
        if (self.debit > 0) == (self.credit > 0):
            raise ValueError("a line is a debit or a credit — exactly one of them positive")
        converted = (self.currency, self.foreign_amount, self.exchange_rate)
        if any(v is not None for v in converted) and not all(v is not None for v in converted):
            raise ValueError("a converted line carries currency, foreign_amount and exchange_rate together")
        return self


class JournalEntryBase(RequestModel):
    posting_date: date
    description: str = Field(min_length=1, max_length=4000)
    # the fact this entry records: a document, and which event of it
    source_type: str | None = Field(default=None, max_length=40)
    source_id: str | None = None
    source_event: str | None = Field(default=None, max_length=60)
    lines: list[JournalLineInput] = Field(min_length=2, max_length=500)

    @model_validator(mode="after")
    def _source_pair(self):
        if (self.source_type is None) != (self.source_id is None):
            raise ValueError("source_type and source_id name the source together")
        if self.source_event is not None and self.source_type is None:
            raise ValueError("source_event names an event of a source — send source_type and source_id")
        return self


class CreateJournalEntryRequest(JournalEntryBase):
    entry_no: str | None = Field(default=None, max_length=64)
    # draft: a proposal for a person to check; posted: final
    status: Literal["draft", "posted"] = "draft"


class UpdateJournalEntryRequest(RequestModel):
    """A draft only. `lines`, when sent, replaces every line."""

    posting_date: date | None = None
    description: str | None = Field(default=None, min_length=1, max_length=4000)
    lines: list[JournalLineInput] | None = Field(default=None, min_length=2, max_length=500)


class ReverseJournalEntryRequest(RequestModel):
    posting_date: date | None = None
    description: str | None = Field(default=None, max_length=4000)


class JournalLineRead(APIModel):
    id: str
    line_no: int
    ledger_account_id: str
    debit: float
    credit: float
    currency: str | None = None
    foreign_amount: float | None = None
    exchange_rate: float | None = None
    exchange_rate_id: str | None = None
    customer_id: str | None = None
    vendor_id: str | None = None
    employee_id: str | None = None
    cost_center_id: str | None = None
    project_id: str | None = None
    description: str | None = None


class JournalEntryRead(APIModel):
    id: str
    entry_no: str
    posting_date: date
    status: str
    description: str
    source_type: str | None = None
    source_id: str | None = None
    source_event: str | None = None
    reverses_entry_id: str | None = None
    reversed_at: datetime | None = None
    posted_at: datetime | None = None
    posted_by: str | None = None
    created_by: str | None = None
    total: float = 0.0
    lines: list[JournalLineRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


JournalEntryEnvelope = Envelope[JournalEntryRead]
JournalEntryListEnvelope = ListEnvelope[JournalEntryRead]


class CreateInvoiceOffsetRequest(RequestModel):
    """Apply part of a credit note against an open invoice of the same party.
    A negative amount takes an earlier offset back."""

    invoice_id: str
    amount: float = Field(ge=-9_999_999_999.99, le=9_999_999_999.99)
    note: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _cents(self) -> "CreateInvoiceOffsetRequest":
        require_cents(self.amount, "amount")
        if self.amount == 0:
            raise ValueError("an offset moves money — amount is not 0")
        return self


class InvoiceOffsetRead(APIModel):
    id: str
    credit_note_id: str
    invoice_id: str
    amount: float
    note: str | None = None
    created_by: str | None = None
    created_at: datetime


InvoiceOffsetEnvelope = Envelope[InvoiceOffsetRead]
InvoiceOffsetListEnvelope = ListEnvelope[InvoiceOffsetRead]


# --- inside a project (plan docs/plans/project-management-2026-11-15.md) -------


class ProjectTaskBase(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    parent_task_id: str | None = None
    task_code: str | None = Field(default=None, max_length=64)
    assignee_employee_id: str | None = None
    planned_start: date | None = None
    planned_end: date | None = None
    actual_start: date | None = None
    actual_end: date | None = None
    planned_hours: float | None = Field(default=None, ge=0, le=999_999.99)
    # the workspace's vocabulary, GET /type-options?family=project_task_status
    status: str = Field(default="not_started", max_length=30)
    sort_order: int | None = None
    description: str | None = Field(default=None, max_length=4000)


class CreateProjectTaskRequest(ProjectTaskBase):
    project_id: str


UpdateProjectTaskRequest = partial_model("UpdateProjectTaskRequest", ProjectTaskBase)


class ProjectTaskRead(APIModel):
    id: str
    project_id: str
    parent_task_id: str | None = None
    task_code: str | None = None
    name: str
    assignee_employee_id: str | None = None
    planned_start: date | None = None
    planned_end: date | None = None
    actual_start: date | None = None
    actual_end: date | None = None
    planned_hours: float | None = None
    status: str
    sort_order: int | None = None
    description: str | None = None
    created_at: datetime
    updated_at: datetime


ProjectTaskEnvelope = Envelope[ProjectTaskRead]
ProjectTaskListEnvelope = ListEnvelope[ProjectTaskRead]


class CreateProjectTaskDependencyRequest(RequestModel):
    predecessor_task_id: str
    successor_task_id: str
    dependency_type: Literal["FS", "SS", "FF", "SF"] = "FS"
    lag_days: int = Field(default=0, ge=-3650, le=3650)


class ProjectTaskDependencyRead(APIModel):
    id: str
    predecessor_task_id: str
    successor_task_id: str
    dependency_type: str
    lag_days: int
    created_at: datetime


ProjectTaskDependencyEnvelope = Envelope[ProjectTaskDependencyRead]
ProjectTaskDependencyListEnvelope = ListEnvelope[ProjectTaskDependencyRead]


class ProjectMilestoneBase(RequestModel):
    name: str = Field(min_length=1, max_length=200)
    due_date: date
    # the contract clause that pays on it, and the invoice that billed it
    contract_term_id: str | None = None
    invoice_id: str | None = None
    description: str | None = Field(default=None, max_length=4000)


class CreateProjectMilestoneRequest(ProjectMilestoneBase):
    project_id: str


class UpdateProjectMilestoneRequest(partial_model("UpdateProjectMilestoneFields", ProjectMilestoneBase)):
    status: Literal["open", "cancelled"] | None = None


class ReachProjectMilestoneRequest(RequestModel):
    reached_on: date
    # who confirmed it was met — the customer's signatory, the reviewer;
    # defaults to the credential writing it
    confirmed_by: str | None = Field(default=None, max_length=200)
    evidence_attachment_id: str | None = None


class ProjectMilestoneRead(APIModel):
    id: str
    project_id: str
    name: str
    due_date: date
    reached_on: date | None = None
    confirmed_by: str | None = None
    evidence_attachment_id: str | None = None
    contract_term_id: str | None = None
    invoice_id: str | None = None
    status: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime


ProjectMilestoneEnvelope = Envelope[ProjectMilestoneRead]
ProjectMilestoneListEnvelope = ListEnvelope[ProjectMilestoneRead]


class ProjectIssueBase(RequestModel):
    task_id: str | None = None
    # the workspace's vocabularies: GET /type-options?family=project_issue_type,
    # project_issue_severity, project_issue_status
    issue_type: str | None = Field(default=None, max_length=30)
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    severity: str | None = Field(default=None, max_length=30)
    raised_by_employee_id: str | None = None
    owner_employee_id: str | None = None
    status: str | None = Field(default=None, max_length=30)
    # stated together: an issue is resolved when it says how
    resolved_at: datetime | None = None
    resolution: str | None = Field(default=None, max_length=10000)


class CreateProjectIssueRequest(ProjectIssueBase):
    project_id: str
    # server-allocated (PI-) when omitted; bring your own for a workspace's convention
    issue_no: str | None = Field(default=None, max_length=64)
    # when it was raised, if earlier than now
    raised_at: datetime | None = None


class UpdateProjectIssueRequest(partial_model("UpdateProjectIssueFields", ProjectIssueBase)):
    pass


class ProjectIssueRead(APIModel):
    id: str
    project_id: str
    task_id: str | None = None
    issue_no: str
    issue_type: str
    title: str
    description: str | None = None
    severity: str | None = None
    raised_by_employee_id: str | None = None
    owner_employee_id: str | None = None
    raised_at: datetime
    resolved_at: datetime | None = None
    resolution: str | None = None
    status: str
    created_at: datetime
    updated_at: datetime


ProjectIssueEnvelope = Envelope[ProjectIssueRead]
ProjectIssueListEnvelope = ListEnvelope[ProjectIssueRead]


class ProjectReportBase(RequestModel):
    health: Literal["green", "amber", "red"]
    summary: str = Field(min_length=1, max_length=20000)
    done: str | None = Field(default=None, max_length=20000)
    next_steps: str | None = Field(default=None, max_length=20000)
    blockers: str | None = Field(default=None, max_length=20000)


class CreateProjectReportRequest(ProjectReportBase):
    project_id: str
    period_start: date
    period_end: date


class UpdateProjectReportRequest(partial_model("UpdateProjectReportFields", ProjectReportBase)):
    period_end: date | None = None


class ProjectReportRead(APIModel):
    id: str
    project_id: str
    period_start: date
    period_end: date
    revision: int
    health: str
    summary: str
    done: str | None = None
    next_steps: str | None = None
    blockers: str | None = None
    # the project's figures as they stood at publication (GET
    # /projects/{id}/execution with as_of = period_end); parts the reader
    # may not see are left out and named in figures.withheld
    figures: dict[str, Any] | None = None
    status: str
    published_by: str | None = None
    published_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


ProjectReportEnvelope = Envelope[ProjectReportRead]
ProjectReportListEnvelope = ListEnvelope[ProjectReportRead]


class CreateProjectBaselineRequest(RequestModel):
    project_id: str
    # what this plan is: "Signed plan", "Re-plan after the permit delay"
    name: str = Field(min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=10000)


class ProjectBaselineRead(APIModel):
    id: str
    project_id: str
    baseline_no: int
    name: str
    note: str | None = None
    # tasks[] {task_id, task_code, name, parent_task_id, planned_start,
    # planned_end, planned_hours, status} and milestones[] {milestone_id,
    # name, due_date, status}, as they stood when captured
    snapshot: dict[str, Any]
    captured_by: str
    captured_at: datetime
    created_at: datetime


ProjectBaselineEnvelope = Envelope[ProjectBaselineRead]
ProjectBaselineListEnvelope = ListEnvelope[ProjectBaselineRead]


class CreateLedgerWaiverRequest(RequestModel):
    """A person's decision that a document needs no entry in the book."""

    source_type: str = Field(min_length=1, max_length=40)
    source_id: str
    # null waives the document as a whole; otherwise one event (`issued`)
    source_event: str | None = Field(default=None, min_length=1, max_length=60)
    # the words a reviewer reads: "pro forma, never billed"
    reason: str = Field(min_length=1, max_length=4000)
    # the person who decided; defaults to the writer
    decided_by: str | None = Field(default=None, min_length=1, max_length=200)


class RevokeLedgerWaiverRequest(RequestModel):
    reason: str | None = Field(default=None, max_length=4000)


class LedgerWaiverRead(APIModel):
    id: str
    source_type: str
    source_id: str
    source_event: str | None = None
    reason: str
    decided_by: str
    waived_by: str
    revoked_at: datetime | None = None
    revoked_by: str | None = None
    revoke_reason: str | None = None
    created_at: datetime


LedgerWaiverEnvelope = Envelope[LedgerWaiverRead]
LedgerWaiverListEnvelope = ListEnvelope[LedgerWaiverRead]


class StatementLayoutAccountRef(RequestModel):
    """What feeds an `accounts` row: one account (and its sub-accounts), a
    code range (`code_from` to `code_to`, inclusive, by code order — it takes
    accounts added later), or, on a balance sheet, the earnings not yet
    closed into equity. Exactly one of the three."""

    ledger_account_id: str | None = None
    code_from: str | None = Field(default=None, min_length=1, max_length=32)
    code_to: str | None = Field(default=None, min_length=1, max_length=32)
    earnings_not_yet_closed: bool | None = None


class StatementLayoutFormulaTerm(RequestModel):
    # another row of the same layout
    code: str = Field(min_length=1, max_length=40)
    sign: Literal[1, -1] = 1


class StatementLayoutRowRequest(RequestModel):
    row_no: int = Field(ge=1, le=100000)
    # stable key the formulas and the agent refer to: revenue, gross_profit
    code: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")
    label: str = Field(min_length=1, max_length=200)
    kind: Literal["accounts", "total", "heading"]
    accounts: list[StatementLayoutAccountRef] | None = Field(default=None, max_length=200)
    # 1: the accounts' natural side; -1: subtracted (a contra line)
    sign: Literal[1, -1] = 1
    formula: list[StatementLayoutFormulaTerm] | None = Field(default=None, max_length=100)


class CreateStatementLayoutRequest(RequestModel):
    statement: Literal["income_statement", "balance_sheet", "cash_summary"]
    name: str = Field(min_length=1, max_length=200)
    # the read uses the default layout when no layout_id is given
    is_default: bool = False
    # the person who accepted the layout; required — which account is cost of
    # sales is their decision
    confirmed_by: str = Field(min_length=1, max_length=200)
    rows: list[StatementLayoutRowRequest] = Field(min_length=1, max_length=500)


class UpdateStatementLayoutRequest(RequestModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    is_default: bool | None = None
    status: Literal["active", "archived"] | None = None


class ReplaceStatementLayoutRowsRequest(RequestModel):
    rows: list[StatementLayoutRowRequest] = Field(min_length=1, max_length=500)
    confirmed_by: str = Field(min_length=1, max_length=200)


class StatementLayoutRowRead(APIModel):
    row_no: int
    code: str
    label: str
    kind: str
    accounts: list[dict[str, Any]] | None = None
    sign: int
    formula: list[dict[str, Any]] | None = None


class StatementLayoutRead(APIModel):
    id: str
    statement: str
    name: str
    is_default: bool
    status: str
    confirmed_by: str
    created_by: str | None = None
    created_at: datetime
    updated_at: datetime
    rows: list[StatementLayoutRowRead] = []


StatementLayoutEnvelope = Envelope[StatementLayoutRead]
StatementLayoutListEnvelope = ListEnvelope[StatementLayoutRead]


class ExchangeRateRequest(RequestModel):
    """A rate as its source states it: one unit of from_currency in to_currency."""

    from_currency: str = Field(min_length=3, max_length=3)
    to_currency: str = Field(min_length=3, max_length=3)
    rate: float = Field(gt=0, le=1_000_000_000)
    rate_date: date
    # the workspace's `exchange_rate_type` vocabulary: spot, month_end, bank_buying, bank_selling, contract
    rate_type: str = Field(min_length=1, max_length=50)
    # who published it: "HKMA", "HSBC advice 2026-06-30", "contract C-0142 §4"
    source: str = Field(min_length=1, max_length=200)


class ImportExchangeRatesRequest(RequestModel):
    rates: list[ExchangeRateRequest] = Field(min_length=1, max_length=1000)


class UpdateExchangeRateRequest(RequestModel):
    """Only a rate no journal line cites may be corrected."""

    rate: float | None = Field(default=None, gt=0, le=1_000_000_000)
    source: str | None = Field(default=None, min_length=1, max_length=200)


class ExchangeRateRead(APIModel):
    id: str
    from_currency: str
    to_currency: str
    rate: float
    rate_date: date
    rate_type: str
    source: str
    created_by: str | None = None
    created_at: datetime


ExchangeRateEnvelope = Envelope[ExchangeRateRead]
ExchangeRateListEnvelope = ListEnvelope[ExchangeRateRead]
