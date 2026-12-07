from __future__ import annotations

import unicodedata

import hashlib
import secrets
from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import BigInteger, Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, LargeBinary, Numeric, SmallInteger, String, Text, UniqueConstraint, Uuid, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.table_constraints import apply_table_constraints
from app.core.entity_types import (
    APPROVAL_ENTITY_TYPES,
    DECIDED_APPROVAL_ACTIONS,
    TODO_ENTITY_TYPES,
    TODO_STATUSES,
)
from app.core.permissions import PRINCIPAL_TENANT_SERVICE
from app.db.session import Base


JsonType = JSON().with_variant(JSONB, "postgresql")


def new_id() -> str:
    return str(uuid4())


def generate_api_key() -> str:
    return f"calw_{secrets.token_urlsafe(24)}"


def generate_refresh_token() -> str:
    """Distinct prefix on purpose: a refresh token pasted where an API key
    belongs fails loudly as a 401, instead of quietly authenticating."""
    return f"calwr_{secrets.token_urlsafe(32)}"


def hash_api_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class IdMixin:
    """The uuid primary key every record shares."""

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), primary_key=True, default=new_id, sort_order=-100
    )


class TenantMixin:
    """Row-level tenancy: every scoped table carries and indexes tenant_id."""

    tenant_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True, sort_order=-90)


class CreatedAtMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), sort_order=90
    )


class TimestampMixin(CreatedAtMixin):
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        sort_order=91,
    )


class TenantRecord(IdMixin, TenantMixin, TimestampMixin):
    """id + tenant_id + created_at/updated_at — the spine of nearly every
    tenant-scoped table. sort_order pins the conventional layout (ids first,
    timestamps last) however the mixins compose."""


class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, sort_order=92
    )


class SoftDeleteAttributionMixin(SoftDeleteMixin):
    """Soft delete plus who/why — the personal-document families record both."""

    deleted_by: Mapped[str | None] = mapped_column(String(100), nullable=True, sort_order=93)
    delete_reason: Mapped[str | None] = mapped_column(Text, nullable=True, sort_order=94)


class MetadataJsonbMixin:
    metadata_jsonb: Mapped[dict] = mapped_column("metadata_jsonb", JsonType, default=dict, sort_order=80)


class CustomFieldsJsonbMixin:
    custom_fields_jsonb: Mapped[dict] = mapped_column(
        "custom_fields_jsonb", JsonType, default=dict, sort_order=80
    )


class Employee(TenantRecord, MetadataJsonbMixin, Base):
    __tablename__ = "employees"
    # enforced on postgres since the baseline migration; declared here so the
    # sqlite test schema refuses the same duplicate code (see Project)
    __table_args__ = (
        Index(
            "employees_tenant_employee_code_uk",
            "tenant_id", "employee_code",
            unique=True,
            postgresql_where=text("employee_code IS NOT NULL"),
            sqlite_where=text("employee_code IS NOT NULL"),
        ),
    )

    employee_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    timezone: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # the person's home cost centre: what their spending documents book
    # against unless one names another
    cost_center_id: Mapped[str | None] = mapped_column(ForeignKey("cost_centers.id"), nullable=True, index=True)
    # When this person's employment started. A real column rather than a custom
    # field because it is universal to employment and because a computation
    # depends on it: annual leave entitlement is a function of length of service, and an agent that
    # has to guess the start date cannot answer "how many days do I have" at
    # all. Nullable — an imported roster may not carry it, and a null is an
    # honest "nobody said", which an agent can ask about.
    hire_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    timesheet_headers: Mapped[list["TimesheetHeader"]] = relationship(back_populates="employee")


class Tenant(IdMixin, TimestampMixin, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200))
    email_domain: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    # The tenant's namespace on an employee's laptop: every skill bundle installs
    # into `{skill_brand}-skills-<slug>/` and every skill in it is named
    # `{skill_brand}-<slug>-…` (brand default "oryh", per-environment via
    # ORYH_SKILL_BRAND), so someone who works for two companies — or one
    # company's test and prod servers — can hold the bundles side by side.
    # Derived once from email_domain at creation (see services/tenants.py) and
    # then IMMUTABLE — it is a directory name on machines we do not control.
    slug: Mapped[str | None] = mapped_column(String(24), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    # The platform's own lever on hosted flow driving, per company. `status`
    # suspends the whole company and a FlowSubscription's `enabled` is the
    # tenant's per-family choice; this sits between them: ORYH's runner may or
    # may not advance this company's workflows at all. Off, the runner is not
    # told about the tenant, is refused a credential, and a credential it
    # already holds is refused on every request — so an operator can stop the
    # fleet driving one workspace without touching the tenant's subscriptions
    # or their own automation. Nothing else reads it; a tenant's own agent
    # keeps working either way.
    flow_runner_enabled: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )

    api_keys: Mapped[list["ApiKey"]] = relationship(back_populates="tenant")


class ApiKey(IdMixin, TimestampMixin, Base):
    __tablename__ = "api_keys"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # NULL user_id means a tenant-level service key; otherwise the key acts as
    # that user's agent credential and inherits the user's role.
    user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    role: Mapped[str] = mapped_column(String(20), default="service")
    # Whose machine holds a tenant-level key: `tenant_service` (the tenant's
    # own, permission-bypassing automation credential) or `hosted_flow_agent`
    # (issued by the platform, held by ORYH, permission-checked). Meaningless
    # on user-bound keys. Platform-set only — never accepted from a tenant
    # request, so the badge it drives cannot be forged. See core/permissions.py.
    principal_kind: Mapped[str] = mapped_column(
        String(30), default=PRINCIPAL_TENANT_SERVICE, server_default=PRINCIPAL_TENANT_SERVICE
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Interactive personal keys — the ones rendered into skill bundles on
    # personal machines — expire and carry a refresh token. NULL means never
    # expires: every tenant service key, every hosted flow-agent key, and every
    # key minted before this column existed. An unattended workload's durable
    # secret cannot be eliminated, only housed properly (K8s Secret); a
    # laptop's markdown can at least stop holding a credential that outlives
    # the laptop. See docs/mcp-adoption-plan-2026-08.md §3 phase 1.
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    refresh_token_hash: Mapped[str | None] = mapped_column(
        String(64), unique=True, nullable=True, index=True
    )
    # The immediately superseded refresh token, kept for one purpose: telling a
    # lost-response retry (client refreshed, answer never arrived, retries with
    # the token it still holds) apart from replay of a stolen copy. Within the
    # grace window the retry rotates again; outside it the key is revoked.
    prior_refresh_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    refresh_rotated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    tenant: Mapped[Tenant] = relationship(back_populates="api_keys")


class User(IdMixin, TimestampMixin, Base):
    __tablename__ = "users"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(200), nullable=True)
    oidc_subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(20), default="member")
    employee_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.id"), unique=True, nullable=True
    )
    status: Mapped[str] = mapped_column(String(20), default="active")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invite_token_hash: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    invite_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invited_by: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True)

    employee: Mapped[Employee | None] = relationship()

    @property
    def invitation_pending(self) -> bool:
        """The account has no usable login credential yet."""
        return (
            self.email_verified_at is None
            and self.password_hash is None
            and self.oidc_subject is None
        )


class UserSession(IdMixin, CreatedAtMixin, Base):
    __tablename__ = "user_sessions"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship()


class DeviceAuthorization(IdMixin, CreatedAtMixin, Base):
    """Pre-auth handshake for a local agent connecting via the browser device
    flow (RFC 8628 style): the agent holds the device_code, the person types
    the short user_code into the web console after signing in. No tenant is
    known before approval, so the table carries no tenant RLS; the plaintext
    key is held only between approval and the agent's next poll."""

    __tablename__ = "device_authorizations"

    device_code_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    user_code: Mapped[str] = mapped_column(String(16), index=True)
    client_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending/approved/denied/consumed
    tenant_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True)
    user_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True)
    api_key_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True)
    api_key_plaintext: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Held under the same contract as the key: only between approval and the
    # agent's next poll, cleared on handover.
    refresh_token_plaintext: Mapped[str | None] = mapped_column(String(200), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IdempotencyRecord(IdMixin, CreatedAtMixin, Base):
    """One write's claim on an `Idempotency-Key` and, once it answered, the
    answer (app/core/idempotency.py). Scoped by a hash of the presented
    credential, not a tenant: the row is claimed before authentication runs,
    so like the device and OAuth-code tables it carries no tenant RLS."""

    __tablename__ = "idempotency_records"
    __table_args__ = (
        UniqueConstraint("scope_hash", "key", name="uq_idempotency_records_scope_key"),
        Index("ix_idempotency_records_created_at", "created_at"),
    )

    scope_hash: Mapped[str] = mapped_column(String(64))
    key: Mapped[str] = mapped_column(String(200))
    fingerprint: Mapped[str] = mapped_column(String(64))
    method: Mapped[str] = mapped_column(String(8))
    path: Mapped[str] = mapped_column(String(500))
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    response_headers: Mapped[str | None] = mapped_column(Text, nullable=True)
    response_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class OAuthPublicClient(IdMixin, CreatedAtMixin, Base):
    """Registered desktop callback metadata, never a credential or a grant."""

    __tablename__ = "oauth_public_clients"
    redirect_uris: Mapped[list] = mapped_column(JsonType)
    client_name: Mapped[str] = mapped_column(String(200))


class OAuthAuthorizationCode(IdMixin, CreatedAtMixin, Base):
    """One OAuth 2.1 authorization code: the browser consent's receipt, spent
    exactly once at the token endpoint against its PKCE challenge. A platform
    row like the device grant — it exists before a tenant context does."""

    __tablename__ = "oauth_authorization_codes"

    code_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    client_id: Mapped[str] = mapped_column(String(500))
    redirect_uri: Mapped[str] = mapped_column(String(1000))
    # `code`: the PKCE S256 challenge. `consent`: the whole authorization
    # request as a fingerprint (oauth._consent_fingerprint), which carries an
    # up-to-500-character client_id and an unbounded `state` — hence text.
    code_challenge: Mapped[str] = mapped_column(Text)
    resource: Mapped[str | None] = mapped_column(String(500), nullable=True)
    scope: Mapped[str | None] = mapped_column(String(500), nullable=True)
    tenant_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    user_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    # `consent`: the nonce the consent page was rendered with, bound to the
    # browser session that saw it; `code`: the authorization code itself.
    # A consent row never redeems as a code (review R08).
    stage: Mapped[str] = mapped_column(String(10), default="code")
    session_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Project(TenantRecord, MetadataJsonbMixin, Base):
    __tablename__ = "projects"
    # The baseline migration has enforced this on postgres since day one
    # (projects_tenant_project_code_uk); the model never declared it, so the
    # sqlite test schema was built without it — which is why a duplicate
    # project_code could 500 in production while every test stayed green.
    # Name kept in the migration's spelling so autogenerate stays quiet.
    __table_args__ = (
        Index(
            "projects_tenant_project_code_uk",
            "tenant_id", "project_code",
            unique=True,
            postgresql_where=text("project_code IS NOT NULL"),
            sqlite_where=text("project_code IS NOT NULL"),
        ),
        # a deal opens one project; the bridge's read-then-insert alone let
        # two concurrent calls open two (review 2026-10-19, F06)
        Index(
            "projects_tenant_opportunity_uk",
            "tenant_id", "opportunity_id",
            unique=True,
            postgresql_where=text("opportunity_id IS NOT NULL"),
            sqlite_where=text("opportunity_id IS NOT NULL"),
        ),
    )

    project_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    project_name: Mapped[str] = mapped_column(String(200))
    # the name as it was typed; a snapshot of the customer's name when
    # `customer_id` is set (plan 2026-10-14: a project knows where it came from)
    client: Mapped[str | None] = mapped_column(String(200), nullable=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    opportunity_id: Mapped[str | None] = mapped_column(ForeignKey("opportunities.id"), nullable=True, index=True)
    contract_id: Mapped[str | None] = mapped_column(ForeignKey("contracts.id"), nullable=True, index=True)
    owner_employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class Vendor(TenantRecord, MetadataJsonbMixin, Base):
    """Supplier/vendor master data. Referenced by expense items (and future
    payables); the receipt's seller name/tax identifier is the agent's matching key."""

    __tablename__ = "vendors"
    # Upsert key for bulk import; partial for the same reason as products.
    __table_args__ = (
        Index(
            "vendors_tenant_code_uq",
            "tenant_id", "vendor_code",
            unique=True,
            postgresql_where=text("vendor_code IS NOT NULL"),
            sqlite_where=text("vendor_code IS NOT NULL"),
        ),
    )

    vendor_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    # unified social credit code / taxpayer identification number — exact-match key against invoice seller
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    contact: Mapped[str | None] = mapped_column(String(200), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")


class Geo(TenantRecord, MetadataJsonbMixin, Base):
    """A place in a hierarchy — OFBiz's Geo: a country, a province, a city, a
    district, a postal code, a region the workspace itself defines — each
    naming its parent. `geo_code` is the workspace's own code (GB/T 2260
    for Chinese divisions when the template seeded them), unique per
    workspace. Reference data, so `master_data.manage` curates it and
    everyone reads; `archived` keeps history pointing at a place that no
    longer receives new records."""

    __tablename__ = "geos"
    __table_args__ = (
        UniqueConstraint("tenant_id", "geo_code", name="geos_geo_code_uk"),
    )

    geo_code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    # type option family `geo_type`
    geo_type: Mapped[str] = mapped_column(String(50))
    parent_geo_id: Mapped[str | None] = mapped_column(ForeignKey("geos.id"), nullable=True, index=True)
    abbreviation: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    parent: Mapped["Geo | None"] = relationship(remote_side="Geo.id")


class Territory(TenantRecord, MetadataJsonbMixin, Base):
    """A sales territory: a named set of geos (its coverage) with the people
    who work it. Territories nest (East China region → Zhejiang region) through
    `parent_territory_id`; a customer's territory is resolved from its geo by
    walking the geo's ancestors and asking which territories cover each —
    the most specific answer first — and is then a fact on the customer."""

    __tablename__ = "territories"
    __table_args__ = (
        UniqueConstraint("tenant_id", "territory_code", name="territories_territory_code_uk"),
    )

    territory_code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    parent_territory_id: Mapped[str | None] = mapped_column(
        ForeignKey("territories.id"), nullable=True, index=True
    )
    manager_employee_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.id"), nullable=True, index=True
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    parent: Mapped["Territory | None"] = relationship(remote_side="Territory.id")


class CostCenter(TenantRecord, MetadataJsonbMixin, Base):
    """Where money is spent inside the company — Sales, Operations,
    Operations / Warehouse. A tree (`parent_id`), master data any module may
    book against. An employee has a home cost centre, a fact the agent reads;
    a spending document books against the centre its writer names; a budget
    scoped to a cost centre reads
    that centre's share — the subtree's — of what the company budget
    collects (plan docs/plans/budgets-2026-10-27.md §13)."""

    __tablename__ = "cost_centers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "cost_center_code", name="cost_centers_code_uk"),
    )

    cost_center_code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("cost_centers.id"), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")


class TerritoryGeo(TenantRecord, MetadataJsonbMixin, Base):
    """One geo a territory covers. Coverage is by containment: a territory
    that covers Zhejiang covers every geo under it."""

    __tablename__ = "territory_geos"
    __table_args__ = (
        UniqueConstraint("tenant_id", "territory_id", "geo_id", name="territory_geos_uk"),
    )

    territory_id: Mapped[str] = mapped_column(ForeignKey("territories.id"), index=True)
    geo_id: Mapped[str] = mapped_column(ForeignKey("geos.id"), index=True)


class TerritoryMember(TenantRecord, MetadataJsonbMixin, Base):
    """One of our people working a territory, with a role from the type
    option family `territory_member_role` (manager, rep)."""

    __tablename__ = "territory_members"
    __table_args__ = (
        UniqueConstraint("tenant_id", "territory_id", "employee_id", name="territory_members_uk"),
    )

    territory_id: Mapped[str] = mapped_column(ForeignKey("territories.id"), index=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    role: Mapped[str | None] = mapped_column(String(50), nullable=True)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)


class Customer(TenantRecord, MetadataJsonbMixin, Base):
    """Customer/account master data — retail and B2B on ONE table.

    A member and a corporate group differ in what their file holds, not in what happens
    to them: both quote, order, get invoiced, pay and may run a standing
    balance, and every one of those mechanics is identical. That is the test
    `Invoice` passes and the orders fail — the orders split because
    counterparty, direction and closure all differ. Splitting customers would
    duplicate the settlement half and, worse, take the counterparty count on
    payments, invoices and billing accounts from three to four, which is how a
    full OFBiz Party layer arrives by the back door without anyone deciding to
    build one.

    So the difference rides two columns on two different axes.

    `customer_kind` is the CLOSED one: a natural person or an organization.
    It is OFBiz's Person/PartyGroup distinction with the Party table not built,
    and it is a constrained column rather than vocabulary because the
    distinction is universal, not the tenant's to extend — no workspace should
    be able to add a third kind or archive one of the two. That closure is what
    keeps it usable by a constraint later (a phone unique per person is the
    obvious candidate; nothing branches on it today), and it is the
    discriminator a Party layer would need, unchanged, if one is ever built.
    Null is the honest default: nobody said, and a sole proprietorship can fit both.

    `customer_type` is the OPEN one: retail/wholesale/distribution/e-commerce/government and enterprise, the tenant's own
    segmentation of its book, so it is a type option like every other *_type.

    Neither gates anything. What a dealer may be sold at, whether a member
    prepays, who gets payment terms — those are judgments, and judgments live in agents
    and workflow definitions.

    Unlike vendors, tax_id is often unknown at quoting time (prospects), so the
    free-text snapshot on the quotation stands alone until the customer is
    promoted into master data — and for a retail person there may never be one.
    """

    __tablename__ = "customers"
    __table_args__ = (
        # Upsert key for bulk import; partial for the same reason as products.
        Index(
            "customers_tenant_code_uq",
            "tenant_id", "customer_code",
            unique=True,
            postgresql_where=text("customer_code IS NOT NULL"),
            sqlite_where=text("customer_code IS NOT NULL"),
        ),
        # The retail lookup is by phone, and the retail case is the one where
        # this table gets long. Deliberately NOT unique: a shared household
        # number is an ordinary fact, and a duplicate member record costs a
        # merge rather than money — the bar every constraint here has to clear.
        Index("customers_tenant_phone_idx", "tenant_id", "phone"),
        CheckConstraint(
            "customer_kind is null or customer_kind in ('person', 'company')",
            name="customers_kind_ck",
        ),
    )

    customer_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    # 'person' = person (retail/member), 'company' = organization (businesses/institutions/government). Null is not
    # a third kind — it is nobody having stated one.
    customer_kind: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # retail / wholesale / distribution / e-commerce / government and enterprise … — tenant vocabulary (customer_type family)
    customer_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # unified social credit code / taxpayer identification number — filled in before invoicing, optional while quoting
    tax_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    contact: Mapped[str | None] = mapped_column(String(200), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # quotes/deliveries need it on the printed document — first-class, unlike vendors
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # where the customer is (a geo — country, province, city, district…) and
    # the territory that covers it; the territory is resolved from the geo
    # when exactly one covers it, else a person assigns it
    geo_id: Mapped[str | None] = mapped_column(ForeignKey("geos.id"), nullable=True, index=True)
    territory_id: Mapped[str | None] = mapped_column(ForeignKey("territories.id"), nullable=True, index=True)
    # the salesperson who owns the account; the conversion bridge sets it to
    # the lead's owner, a manager reassigns it — a fact, not a rule
    owner_employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    # "net 30 days, billed monthly" — free text the order and invoice desks copy in by default
    payment_terms: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")


class CustomerContact(TenantRecord, MetadataJsonbMixin, Base):
    """One person AT a customer — the rolodex behind a B2B account, which is
    ProductSku's shape applied to Customer: a child identity table under a
    master-data parent. A hospital has a procurement clerk, an equipment
    engineer and a finance desk; "who receives invoices" and "who signs acceptance" are questions
    about PEOPLE, and the parent row's single contact column cannot hold
    three of them.

    Documents deliberately keep their free-text `contact_name` snapshots —
    what a printed quotation said survives the person changing jobs — so no
    document grows a contact FK. This table is the master data agents CONSULT
    when writing those snapshots and answering those questions.

    Two partial-unique invariants, both freed by archiving:
    - at most one PRIMARY contact per customer (the default answer to "who to contact"),
      and SETTING a new primary demotes the old one in the same write — the
      rolodex semantic, documented at the endpoint;
    - one active row per (customer, phone): the same number twice under one
      customer is a duplicate person, not a second person."""

    __tablename__ = "customer_contacts"
    __table_args__ = (
        Index(
            "customer_contacts_primary_uq",
            "tenant_id", "customer_id",
            unique=True,
            postgresql_where=text("is_primary AND status = 'active'"),
            sqlite_where=text("is_primary AND status = 'active'"),
        ),
        Index(
            "customer_contacts_phone_uq",
            "tenant_id", "customer_id", "phone",
            unique=True,
            postgresql_where=text("phone IS NOT NULL AND status = 'active'"),
            sqlite_where=text("phone IS NOT NULL AND status = 'active'"),
        ),
    )

    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    # position/role as the tenant says it — procurement, equipment department, finance, free text
    title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    wechat: Mapped[str | None] = mapped_column(String(100), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(20), default="active")
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    customer: Mapped[Customer] = relationship()


class ProductCategory(TenantRecord, MetadataJsonbMixin, Base):
    """The catalog's shelving: a tree of categories products hang off.
    Modeled on OFBiz ProductCategory reduced to the agent-native core — no
    rollup types, no category-member date ranges, ONE parent per category
    (a product needing two homes is a product, not a second tree).

    `category_code` is the import identity, nullable and partial-unique like
    every master-data code — re-importing a code revives an archived row.
    `name` is unique among ACTIVE siblings: two live "accessories" folders under
    one parent is a filing error, while the same name under two different
    parents is normal shelving. Archiving frees the name slot (the archived
    row is history) and neither detaches children nor touches products —
    what to do with a retired shelf's contents is the catalog desk's
    judgment, not a cascade."""

    __tablename__ = "product_categories"
    __table_args__ = (
        Index(
            "product_categories_tenant_code_uq",
            "tenant_id", "category_code",
            unique=True,
            postgresql_where=text("category_code IS NOT NULL"),
            sqlite_where=text("category_code IS NOT NULL"),
        ),
        Index(
            "product_categories_root_name_uq",
            "tenant_id", "name",
            unique=True,
            postgresql_where=text("parent_id IS NULL AND status = 'active'"),
            sqlite_where=text("parent_id IS NULL AND status = 'active'"),
        ),
        Index(
            "product_categories_child_name_uq",
            "tenant_id", "parent_id", "name",
            unique=True,
            postgresql_where=text("parent_id IS NOT NULL AND status = 'active'"),
            sqlite_where=text("parent_id IS NOT NULL AND status = 'active'"),
        ),
    )

    category_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(100))
    parent_id: Mapped[str | None] = mapped_column(
        ForeignKey("product_categories.id"), nullable=True, index=True
    )
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    parent: Mapped["ProductCategory | None"] = relationship(remote_side="ProductCategory.id")

    @property
    def parent_name(self) -> str | None:
        """Denormalized for reads: a category list is read as a tree, and the
        agent should not need a second query per row to say where one sits."""
        return self.parent.name if self.parent is not None else None


class Product(TenantRecord, MetadataJsonbMixin, Base):
    """Product/goods master data. Referenced by purchase-request items; a
    requisition line may also carry free text only when the item isn't in
    the catalog yet."""

    __tablename__ = "products"
    # The code is the tenant's own identity for a product, and the key a bulk
    # import upserts on — unique so re-running an import updates rather than
    # duplicates. Partial, because a product may still be created by hand
    # without one; only a stated code has to be unique. Archived rows keep
    # their code deliberately: re-importing it revives that product instead of
    # silently creating a second one alongside the archived original.
    __table_args__ = (
        CheckConstraint(
            "product_type in ('finished_good', 'raw_material', 'semi_finished', 'service')",
            name="products_product_type_chk",
        ),
        Index(
            "products_tenant_code_uq",
            "tenant_id", "product_code",
            unique=True,
            postgresql_where=text("product_code IS NOT NULL"),
            sqlite_where=text("product_code IS NOT NULL"),
        ),
    )

    product_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    # The manufacturing ROLE — the closed axis, universal like customer_kind
    # and not the tenant's to extend, because constraints branch on it: a
    # bill of materials is built for a finished or semi-finished good, never
    # for a raw material or a service. Classification (raw materials/auxiliary materials/packaging materials) is
    # the category tree's job. Whether something is bought or made is
    # derived — supplier links say bought, an active BOM says made.
    product_type: Mapped[str] = mapped_column(String(20), default="finished_good")
    # where this product sits on the catalog's shelving; nullable because a
    # catalog without categories is a legal catalog
    category_id: Mapped[str | None] = mapped_column(
        ForeignKey("product_categories.id"), nullable=True, index=True
    )
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    series: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    season: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    spec: Mapped[str | None] = mapped_column(String(200), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # reference price for the agent's deviation check, not a hard limit
    list_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    status: Mapped[str] = mapped_column(String(20), default="active")

    category: Mapped[ProductCategory | None] = relationship()

    @property
    def category_name(self) -> str | None:
        return self.category.name if self.category is not None else None


class ProductClassification(TenantRecord, MetadataJsonbMixin, Base):
    """Multi-axis product classification (wave, gender, theme, fabric, price
    band, etc.) beside the primary single-parent `Product.category_id` tree."""

    __tablename__ = "product_classifications"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "product_id", "axis", "value",
            name="product_classifications_product_axis_val_uk",
        ),
        Index("product_classifications_tenant_axis_val_idx", "tenant_id", "axis", "value"),
    )

    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    axis: Mapped[str] = mapped_column(String(50))
    value: Mapped[str] = mapped_column(String(100))
    category_id: Mapped[str | None] = mapped_column(
        ForeignKey("product_categories.id"), nullable=True, index=True
    )

    product: Mapped[Product] = relationship()
    category: Mapped[ProductCategory | None] = relationship()


class ProductSku(TenantRecord, MetadataJsonbMixin, Base):
    """Transaction-granularity variant of a product (e.g. style/color → size).
    Companies whose product IS the sku simply never create rows here.
    variant_attrs is free-form JSONB — the agent, not a schema, interprets
    what the dimensions mean per industry."""

    __tablename__ = "product_skus"
    # the importers resolve SKU codes within a tenant (migration 0096)
    __table_args__ = (
        Index("product_skus_tenant_sku_code_idx", "tenant_id", "sku_code"),
    )

    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    sku_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    variant_attrs: Mapped[dict] = mapped_column("variant_attrs", JsonType, default=dict)
    # overrides the product-level reference price when set
    list_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    product: Mapped[Product] = relationship()


class ProductImage(TenantRecord, MetadataJsonbMixin, Base):
    """A picture of a product: a link from the catalog to the attachment
    store, which keeps the bytes (tenant-scoped, sha256-deduplicated, the
    receipts' own mechanism reused). Several per product — the primary for
    lists and quotes, details and platform shots behind it, `sort_order`
    saying which first. ONE primary per product (partial unique) and
    setting a new one demotes the old in the same write, the rolodex rule.
    Removing an image removes the link; the bytes stay where the attachment
    store keeps them, because a blob two products share is one blob."""

    __tablename__ = "product_images"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "product_id", "attachment_id",
            name="product_images_tenant_product_attachment_uk",
        ),
        Index(
            "product_images_primary_uq",
            "tenant_id", "product_id",
            unique=True,
            postgresql_where=text("is_primary AND color_code IS NULL AND sku_id IS NULL"),
            sqlite_where=text("is_primary AND color_code IS NULL AND sku_id IS NULL"),
        ),
        Index(
            "product_images_color_primary_uq",
            "tenant_id", "product_id", "color_code",
            unique=True,
            postgresql_where=text("is_primary AND color_code IS NOT NULL AND sku_id IS NULL"),
            sqlite_where=text("is_primary AND color_code IS NOT NULL AND sku_id IS NULL"),
        ),
        Index(
            "product_images_sku_primary_uq",
            "tenant_id", "sku_id",
            unique=True,
            postgresql_where=text("is_primary AND sku_id IS NOT NULL"),
            sqlite_where=text("is_primary AND sku_id IS NOT NULL"),
        ),
    )

    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    # style+color image key (shared across sizes S/M/L of the same colorway)
    color_code: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    attachment_id: Mapped[str] = mapped_column(ForeignKey("attachments.id"), index=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    # WHAT this picture is — display image/detail image/design artwork/packaging image/dimension drawing — the
    # tenant-extensible `product_image_type` vocabulary. Orthogonal to
    # is_primary: the primary says which picture represents the product,
    # the type says what kind of picture it is
    image_type: Mapped[str] = mapped_column(String(50), default="other")
    sort_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    caption: Mapped[str | None] = mapped_column(String(200), nullable=True)

    attachment: Mapped["Attachment"] = relationship()

    @property
    def filename(self) -> str | None:
        return self.attachment.filename if self.attachment is not None else None

    @property
    def content_type(self) -> str | None:
        return self.attachment.content_type if self.attachment is not None else None

    @property
    def size_bytes(self) -> int | None:
        return self.attachment.size_bytes if self.attachment is not None else None


class BillOfMaterials(TenantRecord, MetadataJsonbMixin, Base):
    """What a finished or semi-finished good is MADE of — OFBiz's
    ProductAssoc(MANUF_COMPONENT) lifted into a header of its own, because
    a recipe has a version, an output quantity and a life. Components per
    `output_quantity` units of the parent (per 1, per 100 — both are how
    factories write it).

    ONE active recipe per product (partial unique): activating a new
    version archives the old in the same write, the primary-contact
    demotion again, because "which recipe do we build to" is one question
    with one answer. Lines are editable only while `draft` — an active
    recipe is what the floor builds to, and a change is a new version, not
    an edit. Multi-level BOMs are DERIVED: a component that has its own
    active recipe is a sub-assembly, and the explode read walks it; no
    level column exists to drift."""

    __tablename__ = "bills_of_materials"
    __table_args__ = (
        Index(
            "bills_of_materials_tenant_code_uq",
            "tenant_id", "bom_code",
            unique=True,
            postgresql_where=text("bom_code IS NOT NULL"),
            sqlite_where=text("bom_code IS NOT NULL"),
        ),
        Index(
            "bills_of_materials_active_product_uq",
            "tenant_id", "product_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
        CheckConstraint(
            "status in ('active', 'archived', 'draft')",
            name="bills_of_materials_status_chk",
        ),
    )

    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    bom_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # the recipe yields THIS many units of the parent; lines are per that
    output_quantity: Mapped[float] = mapped_column(Numeric(14, 4), default=1)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    product: Mapped[Product] = relationship()

    @property
    def product_name(self) -> str | None:
        return self.product.name if self.product is not None else None


class BomItem(TenantRecord, MetadataJsonbMixin, Base):
    """One component of a recipe: this product, this much, per the header's
    output quantity. `scrap_rate` is the percentage the floor loses making
    it — real in every workshop and folded in by the explode read. A
    component may itself have a recipe (then it is a sub-assembly) but may
    never be a service, nor the parent or anything upstream of it."""

    __tablename__ = "bom_items"

    bom_id: Mapped[str] = mapped_column(ForeignKey("bills_of_materials.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    component_product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[float] = mapped_column(Numeric(14, 4))
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    scrap_rate: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    bom: Mapped[BillOfMaterials] = relationship()
    component: Mapped[Product] = relationship()

    @property
    def component_name(self) -> str | None:
        return self.component.name if self.component is not None else None

    @property
    def component_type(self) -> str | None:
        return self.component.product_type if self.component is not None else None


class ProductPrice(TenantRecord, MetadataJsonbMixin, Base):
    """One price fact of one type for a product (or one of its SKUs) — the
    price book beside the product's own list_price reference column. History
    is status, not date ranges: superseding a price archives the old row and
    creates a new active one, so the invariant is one LIVE price per
    (product-or-sku, price_type, currency) and archived rows are the paper
    trail. Modeled on OFBiz ProductPrice with the store/date-range/price-calc
    machinery removed; the tax flags stay because tax-inclusive/tax-exclusive is the first
    question every Chinese price column raises."""

    __tablename__ = "product_prices"
    # one open ACTIVE price per key; closed [effective_from, effective_to) rows
    # remain active as point-in-time history, matching ExternalProductMap
    __table_args__ = (
        Index(
            "product_prices_active_product_uq",
            "tenant_id", "product_id", "price_type", "currency",
            unique=True,
            postgresql_where=text("status = 'active' AND effective_to IS NULL AND sku_id IS NULL"),
            sqlite_where=text("status = 'active' AND effective_to IS NULL AND sku_id IS NULL"),
        ),
        Index(
            "product_prices_active_sku_uq",
            "tenant_id", "sku_id", "price_type", "currency",
            unique=True,
            postgresql_where=text("status = 'active' AND effective_to IS NULL AND sku_id IS NOT NULL"),
            sqlite_where=text("status = 'active' AND effective_to IS NULL AND sku_id IS NOT NULL"),
        ),
    )

    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    # prices a specific variant when set; product-level otherwise
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    # list/default/promo/wholesale/competitive/minimum/maximum/cost
    price_type: Mapped[str] = mapped_column(String(20))
    price: Mapped[float] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    # whether tax is included — the fact as the person stated it, never derived
    tax_in_price: Mapped[bool] = mapped_column(Boolean, default=True)
    tax_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    # half-open [effective_from, effective_to) price validity window
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    product: Mapped[Product] = relationship()
    sku: Mapped[ProductSku | None] = relationship()


class SupplierProduct(TenantRecord, MetadataJsonbMixin, Base):
    """A vendor's supply relationship for a product: their own code and name
    for it, the last agreed price, lead time and order rules. One row per
    (product, vendor) — status archives a lapsed source, and re-importing the
    pair revives it. last_price updates in place (it means "most recent");
    price HISTORY belongs to ProductPrice. Modeled on OFBiz SupplierProduct
    minus agreements, date ranges and drop-ship."""

    __tablename__ = "supplier_products"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "product_id", "vendor_id",
            name="supplier_products_tenant_product_vendor_uk",
        ),
    )

    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    vendor_id: Mapped[str] = mapped_column(ForeignKey("vendors.id"), index=True)
    # the SUPPLIER's own code/name for this product — the join key against
    # their price lists and order confirmations
    supplier_product_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    supplier_product_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    last_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    lead_time_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Numeric, not int: bulk goods order in kg/m as naturally as in units
    min_order_quantity: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    order_increment: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    # rank across a product's sources; lower is preferred, null is unranked
    preference: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    product: Mapped[Product] = relationship()
    vendor: Mapped[Vendor] = relationship()

    @property
    def vendor_name(self) -> str | None:
        """Denormalized for reads: supplier comparison is the point of this
        table, and an agent should not need a second query per row to say
        which vendor a source is."""
        return self.vendor.name if self.vendor is not None else None


class CustomerProduct(TenantRecord, MetadataJsonbMixin, Base):
    """SupplierProduct's sell-side mirror: one customer's standing terms for
    one product — THEIR code and name for it (the join key against their
    purchase orders), the agreed price, order rules. One row per (product,
    customer); status archives a lapsed agreement and re-creating the pair
    revives it. agreed_price updates in place (it means "currently agreed");
    the paper trail is the documents that quoted it. The price book
    (ProductPrice) stays the general answer — this row is the exception one
    named customer negotiated."""

    __tablename__ = "customer_products"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "product_id", "customer_id",
            name="customer_products_tenant_product_customer_uk",
        ),
    )

    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    # the CUSTOMER's own code/name for this product — what their POs say
    customer_product_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    customer_product_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    agreed_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    # Numeric, not int: bulk goods sell in kg/m as naturally as in units
    min_order_quantity: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    order_increment: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    product: Mapped[Product] = relationship()
    customer: Mapped[Customer] = relationship()

    @property
    def customer_name(self) -> str | None:
        """Denormalized for reads, as vendor_name is on the buy side: a list
        of agreements should say whose they are without a query per row."""
        return self.customer.name if self.customer is not None else None


class Facility(TenantRecord, MetadataJsonbMixin, Base):
    """A physical place the company operates — store/warehouse/office/factory —
    modeled on OFBiz Facility minus the location/container machinery.
    `facility_type` is the tenant-extensible `facility_type` vocabulary.

    The stock ledger and freight legs name facilities by NAME (free text —
    it is part of the stock position's identity and is not rewritten under
    a live ledger); this registry is where those names should COME from,
    which is why `name` is unique among active rows: two live facilities
    with one name would make the ledger's strings ambiguous."""

    __tablename__ = "facilities"
    __table_args__ = (
        Index(
            "facilities_tenant_code_uq",
            "tenant_id", "facility_code",
            unique=True,
            postgresql_where=text("facility_code IS NOT NULL"),
            sqlite_where=text("facility_code IS NOT NULL"),
        ),
        Index(
            "facilities_tenant_name_uq",
            "tenant_id", "name",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )

    facility_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(100))
    # store/warehouse/office/factory/... — the tenant-extensible facility_type family
    facility_type: Mapped[str] = mapped_column(String(50))
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")


class SalesChannel(TenantRecord, MetadataJsonbMixin, Base):
    """A sales channel: the KEY external orders arrive under (tmall / jd /
    amazon / a mini-program / the offline network), kept as master data so
    that "which channels do we sell through" has an answer, a channel's own
    facts (commission, settlement cycle — in metadata until they earn a
    column) have a home, and several stores can hang under one channel.
    `channel_code` is the join key the external product map and document
    links carry as `source` — lowercase, immutable, unique per tenant
    regardless of status: an archived channel REVIVES, never forks."""

    __tablename__ = "sales_channels"
    __table_args__ = (
        UniqueConstraint("tenant_id", "channel_code", name="sales_channels_tenant_code_uk"),
        Index(
            "sales_channels_tenant_name_uq",
            "tenant_id", "name",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )

    channel_code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(100))
    # the tenant's `sales_channel_kind` vocabulary: marketplace / own_site /
    # offline / wholesale / live_stream / …
    channel_kind: Mapped[str] = mapped_column(String(50))
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")


class Store(TenantRecord, MetadataJsonbMixin, Base):
    """A selling front, on OFBiz ProductStore's footprint reduced to the
    agent-native core: WHERE the company sells, offline or online —
    `channel` is the closed pair, universal like customer_kind and not the
    tenant's to extend. A store may hang under a SalesChannel: the channel's
    code is the `source` external orders, product maps and document links
    carry, so "which store did this Tmall order belong to" is answerable by
    equality, and two Amazon stores are two rows under one channel.

    Which facilities may SHIP for this store lives in StoreFacility rows,
    not a column: several stores can share a warehouse and a store can
    ship from several, with priority saying which first."""

    __tablename__ = "stores"
    __table_args__ = (
        Index(
            "stores_tenant_code_uq",
            "tenant_id", "store_code",
            unique=True,
            postgresql_where=text("store_code IS NOT NULL"),
            sqlite_where=text("store_code IS NOT NULL"),
        ),
        Index(
            "stores_tenant_name_uq",
            "tenant_id", "name",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
        CheckConstraint(
            "channel in ('offline', 'online')",
            name="stores_channel_chk",
        ),
    )

    store_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(100))
    channel: Mapped[str] = mapped_column(String(10))
    # the channel this store sells through; its code is the `source` key
    # external orders arrive under. A store with no channel is simply a door.
    sales_channel_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_channels.id"), nullable=True, index=True
    )
    sales_channel: Mapped[SalesChannel | None] = relationship()
    territory_id: Mapped[str | None] = mapped_column(
        ForeignKey("territories.id"), nullable=True, index=True
    )
    channel_group: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    store_tier: Mapped[str | None] = mapped_column(String(50), nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    @property
    def source(self) -> str | None:
        """The channel key, read off the channel — one truth, never a copy."""
        return self.sales_channel.channel_code if self.sales_channel is not None else None

    @property
    def sales_channel_name(self) -> str | None:
        return self.sales_channel.name if self.sales_channel is not None else None


class StoreGroupMember(TenantRecord, MetadataJsonbMixin, Base):
    """Multi-dimensional channel/store grouping (e.g. region, format, flagship
    cohort, pilot cohort) so a store can belong to multiple analytical groups."""

    __tablename__ = "store_group_members"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "store_id", "group_axis", "group_name",
            name="store_group_members_store_axis_name_uk",
        ),
        Index("store_group_members_tenant_axis_name_idx", "tenant_id", "group_axis", "group_name"),
    )

    store_id: Mapped[str] = mapped_column(ForeignKey("stores.id"), index=True)
    group_axis: Mapped[str] = mapped_column(String(50), default="channel_group")
    group_name: Mapped[str] = mapped_column(String(100))

    store: Mapped[Store] = relationship()


class StoreDailyReport(TenantRecord, MetadataJsonbMixin, Base):
    """Store daily operating report: business date vs collection date, foot
    traffic, weather, daily/monthly targets, manually reported sales, and
    customer profile demographics. Supports lightweight revisions (`revision_no`,
    `is_latest`) and unmatched store snapshots (`store_name_snapshot`)."""

    __tablename__ = "store_daily_reports"
    __table_args__ = (
        Index(
            "store_daily_reports_latest_store_date_uk",
            "tenant_id", "store_id", "business_date",
            unique=True,
            postgresql_where=text("is_latest AND store_id IS NOT NULL"),
            sqlite_where=text("is_latest = 1 AND store_id IS NOT NULL"),
        ),
        Index(
            "store_daily_reports_store_date_rev_uk",
            "tenant_id", "store_id", "business_date", "revision_no",
            unique=True,
            postgresql_where=text("store_id IS NOT NULL"),
            sqlite_where=text("store_id IS NOT NULL"),
        ),
        Index("store_daily_reports_tenant_date_idx", "tenant_id", "business_date"),
    )

    store_id: Mapped[str | None] = mapped_column(ForeignKey("stores.id"), nullable=True, index=True)
    store_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    business_date: Mapped[date] = mapped_column(Date, index=True)
    revision_no: Mapped[int] = mapped_column(Integer, default=1)
    is_latest: Mapped[bool] = mapped_column(Boolean, default=True)
    source_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    collected_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)

    # foot traffic & conversion
    foot_traffic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    entering_traffic: Mapped[int | None] = mapped_column(Integer, nullable=True)
    transaction_count: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # weather
    weather_condition: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    temp_min_c: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    temp_max_c: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    weather_notes: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # daily & monthly targets
    daily_target_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    monthly_target_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    mtd_target_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)

    # manually reported sales figures (signed to preserve net-refund days)
    reported_sales_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    reported_units_sold: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    reported_return_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")

    # structured customer profile / demographic breakdown
    customer_profile_jsonb: Mapped[dict] = mapped_column("customer_profile_jsonb", JsonType, default=dict)
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    store: Mapped[Store | None] = relationship()
    employee: Mapped[Employee | None] = relationship()


class StoreFacility(TenantRecord, MetadataJsonbMixin, Base):
    """One store may ship from one facility — OFBiz ProductStoreFacility as
    a plain link: one row per (store, facility), `priority` ranking the
    candidates (lower first, null unranked), status archiving a lapsed
    arrangement with the pair reviving like the price agreement. Which
    facility a GIVEN order actually ships from stays the warehouse's call
    on the shipment — this table is the store's standing answer, not a
    router."""

    __tablename__ = "store_facilities"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "store_id", "facility_id",
            name="store_facilities_tenant_store_facility_uk",
        ),
    )

    store_id: Mapped[str] = mapped_column(ForeignKey("stores.id"), index=True)
    facility_id: Mapped[str] = mapped_column(ForeignKey("facilities.id"), index=True)
    priority: Mapped[int | None] = mapped_column(Integer, nullable=True)
    remarks: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    store: Mapped[Store] = relationship()
    facility: Mapped[Facility] = relationship()

    @property
    def store_name(self) -> str | None:
        return self.store.name if self.store is not None else None

    @property
    def facility_name(self) -> str | None:
        return self.facility.name if self.facility is not None else None


def normalize_external_name(name: str | None) -> str | None:
    """The matching form of a platform listing title: NFKC (fullwidth →
    halfwidth, compatibility forms), casefolded, inner whitespace collapsed.
    An order export carries titles typed by merchants and re-spaced by
    spreadsheets; "insulated bottle 500ML" and "insulated bottle  500ml" are one listing."""
    if name is None:
        return None
    folded = unicodedata.normalize("NFKC", name).casefold()
    collapsed = " ".join(folded.split())
    return collapsed or None


class ExternalProductMap(TenantRecord, MetadataJsonbMixin, Base):
    """How an external system's product identity translates into ours — AT A
    GIVEN TIME. Tmall listing 6543… IS product X (×1), or IS 2× product A and
    1× product B (a bundle). Many-to-many by rows: a bundle listing is
    several rows with quantities, one product sold on five channels is five
    rows — and one listing meaning DIFFERENT products over time is several
    rows with effective windows.

    The windows exist because platforms reward a listing's ranking, not its
    contents: a merchant who fought for a good promotion slot keeps the SAME
    external id and swaps what it sells. So a row asserts "from
    effective_from until effective_to this listing meant this product" —
    half-open [from, to), nulls open-ended, both null meaning "always" so
    tenants that never swap never touch them. A swap CLOSES the old row's
    window and creates the new row; the old row stays ACTIVE, because it is
    still the truth about its window, and back-dated imports (yesterday's
    orders synced today) must translate against what the listing meant on
    the ORDER's date, not today. `status: archived` therefore means
    withdrawn — a mistaken pairing that never described the listing — never
    "superseded". This is deliberately stronger than the price book's
    status-only history: archived prices are an audit trail nobody re-reads,
    while closed windows here are live translation data.

    The uniqueness is a partial index, not a full constraint, for the same
    reason: "at most one OPEN live assertion per (source, listing, product)".
    A closed window frees the slot, so a listing can swap BACK to a product
    it meant before. Overlap between closed windows is curation, not a
    constraint a btree can hold.

    The CHANNEL mirror of SupplierProduct: that table maps a vendor's code
    for what we buy; this one maps a platform's id for what we sell (or
    anything else an external system names). Reference data, curated like
    the rest of the catalog — the order-recording agent CONSULTS it to
    translate lines and never learns platform ids by heart.

    external_sku_id is NOT NULL with '' meaning "the listing has no SKU
    level", the lot_id convention, so the identity tuple stays enforceable.
    quantity is "one external unit = N of this product" — the bundle
    multiplier, Numeric because bulk goods sell in kg as naturally as units."""

    __tablename__ = "external_product_maps"
    __table_args__ = (
        # id-keyed listings: at most one OPEN live assertion per (listing, product)
        Index(
            "external_product_maps_open_uq",
            "tenant_id", "source", "external_product_id", "external_sku_id", "product_id",
            unique=True,
            postgresql_where=text(
                "status = 'active' AND effective_to IS NULL AND external_product_id <> ''"
            ),
            sqlite_where=text(
                "status = 'active' AND effective_to IS NULL AND external_product_id <> ''"
            ),
        ),
        # name-keyed listings (the export carried a title and no id): the
        # normalized title is the identity, the same open-slot rule
        Index(
            "external_product_maps_open_name_uq",
            "tenant_id", "source", "external_name_norm", "external_sku_id", "product_id",
            unique=True,
            postgresql_where=text(
                "status = 'active' AND effective_to IS NULL AND external_product_id = ''"
            ),
            sqlite_where=text(
                "status = 'active' AND effective_to IS NULL AND external_product_id = ''"
            ),
        ),
        CheckConstraint(
            "external_product_id <> '' OR external_name IS NOT NULL",
            name="external_product_maps_names_the_listing_check",
        ),
    )

    # the external system, lowercased on write: "tmall", "jd", "amazon",
    # a mini-program's name — free text, because tenants' channels are
    source: Mapped[str] = mapped_column(String(50))
    # '' means "the export carries no listing id" — then the TITLE is the
    # identity (external_sku_id_convention: NOT NULL, '' for none)
    external_product_id: Mapped[str] = mapped_column(String(128), default="")
    external_sku_id: Mapped[str] = mapped_column(String(128), default="")
    # the external listing title: a human-readable snapshot on id-keyed rows,
    # THE identity on name-keyed rows. Tmall's order export names products
    # by title and spec, not by listing id, so the map must answer by name
    external_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # matching form of external_name (NFKC, casefold, whitespace collapsed),
    # derived on every write — what lookups and the name-keyed index use
    external_name_norm: Mapped[str | None] = mapped_column(String(200), nullable=True, index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(14, 4), default=1)
    # [effective_from, effective_to): when this pairing described the listing.
    # The swap day belongs to the NEW meaning; dates, not timestamps, because
    # curators state days — the skill flags boundary-day orders for a human.
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    product: Mapped[Product] = relationship()


class ExternalDocumentLink(IdMixin, TenantMixin, CreatedAtMixin, MetadataJsonbMixin, Base):
    """One external document number tied to one document of ours: Tmall order
    TM2026… became sales order S-0042. Many-to-many by rows, because reality
    splits and merges — one platform order fulfilled as two of our orders
    (split shipment) is two rows, three platform orders shipped as one (combined shipment) is three.

    Two tables, not one, for this and ExternalProductMap: a product mapping
    is reference data where multiple rows per external id are the POINT
    (bundles), while a document link is a transactional claim where the full
    tuple must be unique — recording the same link twice is a retry, and the
    unique constraint is what makes "have we imported TM2026… already?" a
    reliable dedup check instead of a convention.

    The target is the generic (entity_type, entity_id) pair, validated
    against LINKABLE_DOCUMENTS at write time: an external order links a
    sales_order; an external return normally links the return row — a
    sales_orders row with order_kind='return', so entity_type is still
    sales_order — and may equally name a refund payment or the `returned`
    inventory movement, because the link names reality wherever it was
    recorded. Rows are deletable (a mislink is a mistake, not history) — the
    ledger rows they point at keep their own immutability rules."""

    __tablename__ = "external_document_links"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "source", "external_kind", "external_no",
            "entity_type", "entity_id",
            name="external_document_links_unique_link",
        ),
        Index("external_document_links_no_idx", "tenant_id", "source", "external_no"),
        Index("external_document_links_entity_idx", "tenant_id", "entity_type", "entity_id"),
    )

    source: Mapped[str] = mapped_column(String(50))
    # what the number is over there: "order", "return" by convention; free
    # text because platforms invent kinds (aftersale, exchange, refund)
    external_kind: Mapped[str] = mapped_column(String(50))
    external_no: Mapped[str] = mapped_column(String(128))
    entity_type: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class InventoryItem(TenantRecord, MetadataJsonbMixin, Base):
    """One stock position: a product (or one of its SKUs) at a facility, in a
    lot. Modeled on OFBiz InventoryItem, minus serialized items, owner
    parties and accounting quantities.

    The quantities are DERIVED: nothing may write quantity_on_hand or
    available_to_promise directly — every movement is an InventoryItemDetail,
    and the totals move only through post_inventory_detail(). That is what
    makes the ledger the truth and the item row a running sum of it.

    facility and lot_id are NOT NULL with '' meaning "unspecified", so the
    identity tuple (product-or-sku, facility, lot) is enforceable with the
    same partial-unique-index pattern the price book uses."""

    __tablename__ = "inventory_items"
    __table_args__ = (
        Index(
            "inventory_items_product_tuple_uq",
            "tenant_id", "product_id", "facility", "lot_id",
            unique=True,
            postgresql_where=text("sku_id IS NULL"),
            sqlite_where=text("sku_id IS NULL"),
        ),
        Index(
            "inventory_items_sku_tuple_uq",
            "tenant_id", "sku_id", "facility", "lot_id",
            unique=True,
            postgresql_where=text("sku_id IS NOT NULL"),
            sqlite_where=text("sku_id IS NOT NULL"),
        ),
    )

    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    # warehouse and storage location/batch number as the person names them — free text, '' = unspecified
    facility: Mapped[str] = mapped_column(String(100), default="")
    # pointer into the facilities REGISTRY; the string above stays the
    # position's identity (unchangeable under a live ledger), this FK is the
    # registered fact beside it — nullable because positions predate the
    # registry and drop-ship flows never touch one
    facility_id: Mapped[str | None] = mapped_column(
        ForeignKey("facilities.id"), nullable=True, index=True
    )
    lot_id: Mapped[str] = mapped_column(String(64), default="")
    bin_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    expire_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # derived sums of the detail ledger — see class docstring
    quantity_on_hand: Mapped[float] = mapped_column(Numeric(14, 4), default=0)
    available_to_promise: Mapped[float] = mapped_column(Numeric(14, 4), default=0)
    unit_cost: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    status: Mapped[str] = mapped_column(String(20), default="active")

    product: Mapped[Product] = relationship()
    sku: Mapped[ProductSku | None] = relationship()

    @property
    def product_code(self) -> str | None:
        """Denormalized for reads: stock answers are given in the tenant's own
        codes, not in uuids."""
        return self.product.product_code if self.product is not None else None


class InventoryItemDetail(IdMixin, TenantMixin, CreatedAtMixin, CustomFieldsJsonbMixin, Base):
    """One movement of one inventory item — the append-only ledger the item's
    totals are a sum of. Modeled on OFBiz InventoryItemDetail.

    Provenance comes in three shapes, because movements come from three worlds:

    - **The two order chains get real foreign keys.** Stock overwhelmingly
      moves because an order did — received against a purchase order, issued
      against a sales order — and those are closed document chains whose
      correctness is stock, the same boundary that gives PaymentApplication
      its explicit columns instead of a generic pair. A bare uuid can point at
      an order that does not exist, and only the API would ever notice; an FK
      cannot. Header-level on purpose: "every movement this order caused" is
      one indexed query, while the line stays in the pair below.
    - **Everything else in the system keeps the generic (entity_type,
      entity_id) pair** — adjustments, transfers, imports, a business object.
      Open-ended provenance, deliberately unconstrained.
    - **External orders go in `custom_fields_jsonb`.** A workspace that runs
      only inventory here fulfils Tmall or JD orders whose numbers are not
      uuids — `entity_id` is uuid-typed and cannot even hold "TM2026…", which
      is not an accident: a foreign system's reference is a claim this
      database cannot check, so it belongs in the tenant's own fields, not in
      a column that promises resolvability.

    Rows are immutable: there is no update or delete, a mistake is corrected
    by a counter-entry. `reason` says why stock moved — `import_override` is
    reserved for a bulk import finding the system count different from the
    imported count and recording the difference as a movement rather than
    editing the item."""

    __tablename__ = "inventory_item_details"
    __table_args__ = (
        # one effect of one kind per source line: the shipment posting's
        # last line of defence against a double posting (review R02)
        Index(
            "inventory_item_details_source_effect_uq",
            "tenant_id", "entity_type", "entity_id", "reason",
            unique=True,
            postgresql_where=text("entity_type = 'shipment_item'"),
            sqlite_where=text("entity_type = 'shipment_item'"),
        ),
    )

    inventory_item_id: Mapped[str] = mapped_column(ForeignKey("inventory_items.id"), index=True)
    quantity_on_hand_diff: Mapped[float] = mapped_column(Numeric(14, 4))
    available_to_promise_diff: Mapped[float] = mapped_column(Numeric(14, 4))
    # initial / import_initial / import_override / received / issued /
    # adjustment / damaged / returned / transfer / other
    reason: Mapped[str] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # the order this movement fulfils, when it is one of ours — at most one
    sales_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_orders.id"), nullable=True, index=True
    )
    purchase_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=True, index=True
    )
    # what caused the movement, when it is a record in the system
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True)
    unit_cost: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    item: Mapped[InventoryItem] = relationship()

    @property
    def item_status(self) -> str | None:
        """The position's status, on the movement — an archived position's
        history says so on every row, so nobody sums it as live stock."""
        return self.item.status if self.item is not None else None


class InventorySnapshot(TenantRecord, MetadataJsonbMixin, Base):
    """Point-in-time historical inventory snapshot (daily or month-end) at
    product or SKU granularity.

    Separate from live `inventory_items` (which are strictly derived from the
    append-only `inventory_item_details` ledger) so historical ERP daily and
    month-end close tables can be imported without full historical movements
    and without conflating three distinct states:
      - real zero (`observation_status='observed'`, `quantity_on_hand = 0`)
      - negative stock (`observation_status='observed'`, `quantity_on_hand < 0`)
      - missing / uncollected (`observation_status='missing'`, `quantity_on_hand IS NULL`,
        or absent row)

    Also captures `expected_in` (in-transit / incoming) and `expected_out`
    (allocated / outgoing) beside `quantity_on_hand` and `available_to_promise`."""

    __tablename__ = "inventory_snapshots"
    __table_args__ = (
        Index(
            "inventory_snapshots_product_uk",
            "tenant_id", "snapshot_type", "snapshot_date", "facility", "lot_id",
            text("coalesce(source, '')"), "product_id",
            unique=True,
            postgresql_where=text("sku_id IS NULL"),
            sqlite_where=text("sku_id IS NULL"),
        ),
        Index(
            "inventory_snapshots_sku_uk",
            "tenant_id", "snapshot_type", "snapshot_date", "facility", "lot_id",
            text("coalesce(source, '')"), "sku_id",
            unique=True,
            postgresql_where=text("sku_id IS NOT NULL"),
            sqlite_where=text("sku_id IS NOT NULL"),
        ),
        Index(
            "inventory_snapshots_tenant_type_date_idx",
            "tenant_id", "snapshot_type", "snapshot_date",
        ),
    )

    # 'daily' or 'month_end'
    snapshot_type: Mapped[str] = mapped_column(String(20))
    snapshot_date: Mapped[date] = mapped_column(Date, index=True)
    # e.g. '2026-10' for month-end close queries
    period_key: Mapped[str | None] = mapped_column(String(16), nullable=True, index=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    # null = product-level snapshot; non-null = SKU-level snapshot
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    # '' = unspecified / company-wide
    facility: Mapped[str] = mapped_column(String(100), default="")
    facility_id: Mapped[str | None] = mapped_column(ForeignKey("facilities.id"), nullable=True, index=True)
    lot_id: Mapped[str] = mapped_column(String(64), default="")
    # 'observed' (quantity_on_hand NOT NULL) or 'missing' (quantity_on_hand IS NULL)
    observation_status: Mapped[str] = mapped_column(String(20), default="observed")
    quantity_on_hand: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    available_to_promise: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    expected_in: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    expected_out: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    unit_cost: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    stock_value: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    source: Mapped[str | None] = mapped_column(String(50), nullable=True)
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    product: Mapped[Product] = relationship()
    sku: Mapped[ProductSku | None] = relationship()


class Picklist(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """A picking run: which product to take from which stock POSITION, how
    many — OFBiz Picklist/PicklistItem reduced to the agent-native core (no
    bins-per-wave, no picker assignment machinery; who picks is a todo).

    Whether a workspace picks AT ALL is the admin's judgment, stated in one
    sentence where the fulfilment agents read (the sales-order workflow
    definition or the inventory skill's calibration) — never a stored
    switch: a three-person shop ships straight from the shelf and a
    picklist would be ceremony. Where picking IS the practice, the list is
    the warehouse's working document: `inventory.manage` files and
    advances it like a shipment, everyone reads it.

    The picklist is never the stock truth and never a router: stock moves
    only through the inventory ledger when the SHIPMENT posts, and the
    shipment (which may copy its lines from here via `picklist_id`) is the
    freight fact. Lines REQUIRE a position — a drop-ship line that touches no
    stock has no business on a picking list."""

    __tablename__ = "picklists"
    __table_args__ = (
        UniqueConstraint("tenant_id", "picklist_no", name="picklists_picklist_no_uk"),
    )

    picklist_no: Mapped[str] = mapped_column(String(64))
    sales_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_orders.id"), nullable=True, index=True
    )
    # the warehouse this run walks, from the facilities registry
    facility_id: Mapped[str | None] = mapped_column(
        ForeignKey("facilities.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(50), default="draft")
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    facility_ref: Mapped["Facility | None"] = relationship()

    @property
    def facility_name(self) -> str | None:
        return self.facility_ref.name if self.facility_ref is not None else None


class PicklistItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One pick: this product, from this position, this many. `quantity` is
    the ask; `picked_quantity` is what the picker actually took — null until
    someone says, and a short pick is a fact to record, not an error."""

    __tablename__ = "picklist_items"

    picklist_id: Mapped[str] = mapped_column(ForeignKey("picklists.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True)
    # REQUIRED, unlike the shipment line: naming the position is what a
    # picking list is for
    inventory_item_id: Mapped[str] = mapped_column(
        ForeignKey("inventory_items.id"), index=True
    )
    quantity: Mapped[float] = mapped_column(Numeric(12, 2))
    picked_quantity: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    picklist: Mapped[Picklist] = relationship()
    inventory_item: Mapped["InventoryItem"] = relationship()


class Contract(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """A contract as a natural-language file plus the clauses located inside
    it — deliberately NOT OFBiz's Agreement/AgreementItem/AgreementTerm,
    which abstract every term into a typed value. Here the originals (PDF,
    scans, Word) live in the attachment store through ContractDocument
    rows, the text an agent extracted from each lives beside them, and
    ContractTerm rows point at the small passages that answer the questions
    people actually ask — "what is the payment schedule?" is one lookup by term type, never
    a re-read of forty pages.

    The counterparty is a vendor OR a customer (CHECK, at most one), and the
    SIDE — purchase or sales — is stored and agrees with it (CHECK): a
    vendor makes it purchase, a customer sales, and a contract filed with
    only a name snapshot states its side, because a factory not yet in
    master data is still a purchase (review 2026-10-24). That side is the
    scope `contract.manage:purchase` / `:sales` is checked against.
    Signing is a fact the desk records (`signed` stamps signed_at, the
    shipment convention); review before signing, where a tenant wants it,
    is todos and approval facts against the contract, not a server-owned
    approval half. A supplement or renewal is a NEW contract pointing at
    its parent — the original's text is never edited."""

    __tablename__ = "contracts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "contract_no", name="contracts_contract_no_uk"),
        CheckConstraint(
            "vendor_id IS NULL OR customer_id IS NULL",
            name="contracts_one_counterparty_check",
        ),
    )

    contract_no: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(200))
    # the tenant-extensible contract_type vocabulary (purchase/oem/sales/…)
    contract_type: Mapped[str] = mapped_column(String(50))
    vendor_id: Mapped[str | None] = mapped_column(ForeignKey("vendors.id"), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    side: Mapped[str] = mapped_column(String(10))
    counterparty_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    total_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    signed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    our_signatory: Mapped[str | None] = mapped_column(String(100), nullable=True)
    counterparty_signatory: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # the person responsible on our side; informational, never owner-checked
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    parent_contract_id: Mapped[str | None] = mapped_column(
        ForeignKey("contracts.id"), nullable=True, index=True
    )
    # the agent's one-paragraph reading of the whole file — a convenience
    # for the list, never the source: the terms and the originals are
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="draft")
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    # the deal this agreement closes, when it came from the pipeline
    opportunity_id: Mapped[str | None] = mapped_column(ForeignKey("opportunities.id"), nullable=True, index=True)
    # a contract that is NOT ours but governs this one — the agreement
    # between our customer and their client that our subcontract serves:
    # number, parties, dates, a summary, a copy in the attachment store.
    # A reference, never a contract row: not listed, not summed, no state.
    upstream_jsonb: Mapped[dict | None] = mapped_column(JsonType, nullable=True)

    vendor: Mapped["Vendor | None"] = relationship()
    customer: Mapped["Customer | None"] = relationship()

    @property
    def counterparty_name(self) -> str | None:
        if self.vendor is not None:
            return self.vendor.name
        if self.customer is not None:
            return self.customer.name
        return self.counterparty_name_snapshot


class ContractItem(TenantRecord, MetadataJsonbMixin, Base):
    """What the contract is FOR: a product (or a described thing), a
    quantity, a price, a delivery note — what was agreed, as distinct from
    the purchase or sales orders that execute it."""

    __tablename__ = "contract_items"

    contract_id: Mapped[str] = mapped_column(ForeignKey("contracts.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id"), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    quantity: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    delivery_note: Mapped[str | None] = mapped_column(String(500), nullable=True)

    product: Mapped["Product | None"] = relationship()

    @property
    def product_name(self) -> str | None:
        return self.product.name if self.product is not None else None


class ContractDocument(TenantRecord, MetadataJsonbMixin, Base):
    """One original of the contract — the signed PDF, a scanned page, an
    annex, a supplement — as a link to the attachment store (any format;
    the store neither reads nor judges bytes). `extracted_text` is what an
    agent read out of THIS file with its own tools (OCR for scans, the text
    layer for PDFs): stored once, so later questions search text instead
    of re-reading pictures, and terms can point at the file and page they
    came from. oryh itself runs no OCR."""

    __tablename__ = "contract_documents"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "contract_id", "attachment_id",
            name="contract_documents_tenant_contract_attachment_uk",
        ),
    )

    contract_id: Mapped[str] = mapped_column(ForeignKey("contracts.id"), index=True)
    attachment_id: Mapped[str] = mapped_column(ForeignKey("attachments.id"), index=True)
    # the tenant-extensible contract_document_type vocabulary
    document_type: Mapped[str] = mapped_column(String(50), default="other")
    sort_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    caption: Mapped[str | None] = mapped_column(String(200), nullable=True)
    extracted_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    attachment: Mapped["Attachment"] = relationship()

    @property
    def filename(self) -> str | None:
        return self.attachment.filename if self.attachment is not None else None

    @property
    def content_type(self) -> str | None:
        return self.attachment.content_type if self.attachment is not None else None

    @property
    def size_bytes(self) -> int | None:
        return self.attachment.size_bytes if self.attachment is not None else None


class ContractTerm(TenantRecord, MetadataJsonbMixin, Base):
    """A located passage: the clause about payment, delivery, deposit…
    `content` is the contract's own words, verbatim — the agent's reading
    goes in `summary`, and an optional scalar or two it is sure of in
    metadata. `term_type` is the tenant-extensible vocabulary the lookup
    runs on; several clauses of one type are several rows. `document_id`
    and `page_no` say where in which original the words sit, so "quickly locate the source"
    reaches the page, not just the contract."""

    __tablename__ = "contract_terms"

    contract_id: Mapped[str] = mapped_column(ForeignKey("contracts.id"), index=True)
    term_type: Mapped[str] = mapped_column(String(50), index=True)
    clause_ref: Mapped[str | None] = mapped_column(String(50), nullable=True)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    content: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_id: Mapped[str | None] = mapped_column(
        ForeignKey("contract_documents.id"), nullable=True, index=True
    )
    page_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int | None] = mapped_column(Integer, nullable=True)


class Budget(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """An amount of money planned for a purpose over a period — plan
    docs/plans/budgets-2026-10-27.md. The plan half is the ledger in
    BudgetEntry, moved only by posted BudgetChange documents; the consumption
    half is derived from the business documents on every read and stored
    nowhere (app/services/budgets.py). `direction` says which reading
    applies: a spend budget is a limit, an income budget a target."""

    __tablename__ = "budgets"
    __table_args__ = (
        UniqueConstraint("tenant_id", "budget_no", name="budgets_budget_no_uk"),
    )

    budget_no: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    direction: Mapped[str] = mapped_column(String(10), default="spend")
    budget_type: Mapped[str] = mapped_column(String(50), default="operating")
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    owner_employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(50), default="draft")
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # a cost-centre budget (phase 3): reads the centre's share of what the
    # company budget collects, beside it and never added to it
    cost_center_id: Mapped[str | None] = mapped_column(ForeignKey("cost_centers.id"), nullable=True, index=True)


_COLLECTOR_WHERE = "status = 'active' AND parent_line_id IS NULL AND category IN ('labour', 'marketing', 'sales')"
_SUB_TARGET_WHERE = "status = 'active' AND parent_line_id IS NOT NULL"


class BudgetLine(TenantRecord, MetadataJsonbMixin, Base):
    """What a budget is divided into. A line of a collecting category
    (`labour`, `marketing`, `sales`) gathers its documents by rule; any other
    line receives only what is tagged to it. One active collector per
    category per budget, so a document's line has one answer.

    A sub-target (phase 2) hangs under the sales line (`parent_line_id`) and
    names exactly one dimension — a salesperson, a territory, a customer or
    a product category. It reads the part of its parent's documents that
    match, beside the parent; its plan never adds to the budget's total, so a
    salesperson split and a territory split may stand side by side."""

    __tablename__ = "budget_lines"
    __table_args__ = (
        UniqueConstraint("tenant_id", "budget_id", "line_code", name="budget_lines_code_uk"),
        Index(
            "budget_lines_collector_uk",
            "tenant_id", "budget_id", "category",
            unique=True,
            postgresql_where=text(_COLLECTOR_WHERE),
            sqlite_where=text(_COLLECTOR_WHERE),
        ),
        Index(
            "budget_lines_sub_target_uk",
            "tenant_id", "parent_line_id",
            text("coalesce(employee_id, territory_id, customer_id, product_category_id, store_id, sales_channel_id)"),
            text("coalesce(period_start, '0001-01-01')"),
            unique=True,
            postgresql_where=text(_SUB_TARGET_WHERE),
            sqlite_where=text(_SUB_TARGET_WHERE),
        ),
    )

    budget_id: Mapped[str] = mapped_column(ForeignKey("budgets.id"), index=True)
    line_code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(50), default="other")
    owner_employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    sort_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_line_id: Mapped[str | None] = mapped_column(ForeignKey("budget_lines.id"), nullable=True, index=True)
    # optional target sub-period (e.g. monthly/weekly/campaign target under an annual budget)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    # a sub-target's one dimension (budget_lines_dimension_chk)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    territory_id: Mapped[str | None] = mapped_column(ForeignKey("territories.id"), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    product_category_id: Mapped[str | None] = mapped_column(
        ForeignKey("product_categories.id"), nullable=True, index=True
    )
    store_id: Mapped[str | None] = mapped_column(ForeignKey("stores.id"), nullable=True, index=True)
    sales_channel_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_channels.id"), nullable=True, index=True
    )

    budget: Mapped[Budget] = relationship()


class BudgetChange(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """Every change to a budget's plan is a document with its reason: the
    original allocation, an increase, a decrease, a transfer, a carry-forward.
    Reaching its machine's `posted` role writes one BudgetEntry per line."""

    __tablename__ = "budget_changes"
    __table_args__ = (
        UniqueConstraint("tenant_id", "change_no", name="budget_changes_change_no_uk"),
    )

    change_no: Mapped[str] = mapped_column(String(64))
    budget_id: Mapped[str] = mapped_column(ForeignKey("budgets.id"), index=True)
    change_type: Mapped[str] = mapped_column(String(50), default="original")
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    source_budget_id: Mapped[str | None] = mapped_column(ForeignKey("budgets.id"), nullable=True, index=True)

    budget: Mapped[Budget] = relationship(foreign_keys=[budget_id])


class BudgetChangeLine(TenantRecord, Base):
    """One line of a change: this budget line, this month, this signed amount."""

    __tablename__ = "budget_change_lines"

    change_id: Mapped[str] = mapped_column(ForeignKey("budget_changes.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    budget_line_id: Mapped[str] = mapped_column(ForeignKey("budget_lines.id"), index=True)
    # the first day of the month the amount belongs to
    period_month: Mapped[date] = mapped_column(Date)
    amount: Mapped[float] = mapped_column(Numeric(14, 2))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)


class BudgetEntry(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """The plan ledger: appended when a change posts, never updated or
    deleted. A line's planned amount is the sum of its entries — there is no
    planned column anywhere to drift from it."""

    __tablename__ = "budget_entries"
    __table_args__ = (
        UniqueConstraint("tenant_id", "change_line_id", name="budget_entries_change_line_uk"),
        Index("budget_entries_line_month_idx", "tenant_id", "budget_line_id", "period_month"),
    )

    budget_id: Mapped[str] = mapped_column(ForeignKey("budgets.id"), index=True)
    budget_line_id: Mapped[str] = mapped_column(ForeignKey("budget_lines.id"), index=True)
    change_id: Mapped[str] = mapped_column(ForeignKey("budget_changes.id"), index=True)
    change_line_id: Mapped[str] = mapped_column(ForeignKey("budget_change_lines.id"))
    entry_type: Mapped[str] = mapped_column(String(20))
    period_month: Mapped[date] = mapped_column(Date)
    amount: Mapped[float] = mapped_column(Numeric(14, 2))
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class Shipment(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One freight leg: goods physically moving in a parcel or a truck —
    Modeled on OFBiz Shipment, reduced to the agent-native shape (one leg,
    no packages/routes/ETA machinery). `direction` is the whole split:
    `outbound` goods leave us (shipping a sales order, sending a purchase
    return back), `inbound` goods arrive (receiving a purchase order, a
    customer return's parcel). One machine serves both, the invoice/payment
    precedent for direction-shared vocabularies.

    The shipment is the FREIGHT document, never the stock truth: stock moves
    only through the inventory ledger, and /shipments/{id}/post-stock is the
    one bridge — it posts a movement per line that names a stock position,
    stamps stock_posted_at, and refuses to run twice. An order's header
    logistics fields remain the simple single-parcel path; shipments exist
    for the rest — partial shipments, split parcels, return legs.

    Order linkage is header-level and at most one side (CHECK), the same
    pattern the inventory ledger uses — and because returns live in the
    order tables, a return's parcel links the RETURN row through the same
    FK. Direction must agree with what the linked row IS: (sales order →
    outbound, sales return → inbound, purchase order → inbound, purchase
    return → outbound), enforced with the matrix in the error."""

    __tablename__ = "shipments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "shipment_no", name="shipments_shipment_no_uk"),
        CheckConstraint(
            "sales_order_id IS NULL OR purchase_order_id IS NULL",
            name="shipments_one_order_side_check",
        ),
        # listed by tenant + status, newest first (migration 0096)
        Index("shipments_tenant_status_idx", "tenant_id", "status", text("created_at DESC")),
    )

    shipment_no: Mapped[str] = mapped_column(String(64))
    direction: Mapped[str] = mapped_column(String(20))
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sales_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_orders.id"), nullable=True, index=True
    )
    purchase_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=True, index=True
    )
    # the picklist this leg fulfils, when the workspace picks before packing
    picklist_id: Mapped[str | None] = mapped_column(
        ForeignKey("picklists.id"), nullable=True, index=True
    )
    # OUR side of the leg — the warehouse it leaves from or arrives at, free
    # text like every facility; the far side is an address snapshot
    facility: Mapped[str | None] = mapped_column(String(100), nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    carrier: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tracking_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    expected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # when /post-stock landed this shipment in the inventory ledger — the
    # idempotence stamp; null means the goods' stock effect is not yet booked
    stock_posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class ShipmentItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One product on one freight leg. `inventory_item_id` is the OFBiz
    ItemIssuance/ShipmentReceipt association collapsed to its useful core:
    which stock POSITION (product@facility@lot) the goods leave or land in.
    Nullable, because a drop-ship leg never touches our stock — the
    same convention the purchase-order receive keeps with its optional
    facility. When set, its product (and SKU when both name one) must match
    the line's, checked at write time."""

    __tablename__ = "shipment_items"

    shipment_id: Mapped[str] = mapped_column(ForeignKey("shipments.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(14, 4))
    inventory_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("inventory_items.id"), nullable=True, index=True
    )
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)

    shipment: Mapped[Shipment] = relationship()
    inventory_item: Mapped[InventoryItem | None] = relationship()


class TransferRequest(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """A planned stock movement between two facilities — the demand and
    approval half before physical dispatch. Never posts inventory movements on
    its own; one request may be fulfilled by one or many StockTransfer runs."""

    __tablename__ = "transfer_requests"
    __table_args__ = (
        UniqueConstraint("tenant_id", "request_no", name="transfer_requests_request_no_uk"),
        Index("transfer_requests_tenant_status_idx", "tenant_id", "status", text("created_at DESC")),
    )

    request_no: Mapped[str] = mapped_column(String(64))
    from_facility: Mapped[str] = mapped_column(String(100))
    from_facility_id: Mapped[str | None] = mapped_column(ForeignKey("facilities.id"), nullable=True, index=True)
    to_facility: Mapped[str] = mapped_column(String(100))
    to_facility_id: Mapped[str | None] = mapped_column(ForeignKey("facilities.id"), nullable=True, index=True)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    request_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    expected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee | None] = relationship()
    items: Mapped[list["TransferRequestItem"]] = relationship(back_populates="request")


class TransferRequestItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One requested product/SKU line on a transfer request."""

    __tablename__ = "transfer_request_items"

    request_id: Mapped[str] = mapped_column(ForeignKey("transfer_requests.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    requested_quantity: Mapped[float] = mapped_column(Numeric(14, 4))
    fulfilled_quantity: Mapped[float] = mapped_column(Numeric(14, 4), default=0)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    request: Mapped[TransferRequest] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()
    sku: Mapped[ProductSku | None] = relationship()


class StockTransfer(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """An actual physical transfer of stock from one facility to another.
    Optionally fulfils a TransferRequest; supports two-stage idempotent stock
    posting (`outbound_posted_at` on dispatch, `inbound_posted_at` on receipt)
    so in-transit stock is explicitly observable, while historical imports can
    record completed dates and statuses without mutating live stock."""

    __tablename__ = "stock_transfers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "transfer_no", name="stock_transfers_transfer_no_uk"),
        Index("stock_transfers_tenant_status_idx", "tenant_id", "status", text("created_at DESC")),
    )

    transfer_no: Mapped[str] = mapped_column(String(64))
    transfer_request_id: Mapped[str | None] = mapped_column(
        ForeignKey("transfer_requests.id"), nullable=True, index=True
    )
    from_facility: Mapped[str] = mapped_column(String(100))
    from_facility_id: Mapped[str | None] = mapped_column(ForeignKey("facilities.id"), nullable=True, index=True)
    to_facility: Mapped[str] = mapped_column(String(100))
    to_facility_id: Mapped[str | None] = mapped_column(ForeignKey("facilities.id"), nullable=True, index=True)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    transfer_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    carrier: Mapped[str | None] = mapped_column(String(100), nullable=True)
    tracking_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    outbound_posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    inbound_posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    transfer_request: Mapped[TransferRequest | None] = relationship()
    employee: Mapped[Employee | None] = relationship()
    items: Mapped[list["StockTransferItem"]] = relationship(back_populates="transfer")


class StockTransferItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One product/SKU line on an actual stock transfer. Keeps shipped
    `quantity` and `received_quantity` separately so in-transit shortages or
    overages are preserved rather than flattened."""

    __tablename__ = "stock_transfer_items"

    transfer_id: Mapped[str] = mapped_column(ForeignKey("stock_transfers.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    lot_id: Mapped[str] = mapped_column(String(64), default="")
    transfer_request_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("transfer_request_items.id"), nullable=True, index=True
    )
    quantity: Mapped[float] = mapped_column(Numeric(14, 4))
    received_quantity: Mapped[float | None] = mapped_column(Numeric(14, 4), nullable=True)
    unit_cost: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    transfer: Mapped[StockTransfer] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()
    sku: Mapped[ProductSku | None] = relationship()
    request_item: Mapped[TransferRequestItem | None] = relationship()


class OpportunityItem(TenantRecord, CustomFieldsJsonbMixin, Base):
    """What a deal is expected to be for: product lines with a quantity and,
    when known, a price — the quotation line's shape without its rigour, so
    "about 200 units" is legal at the opportunity stage. The quote bridge
    copies these into the quotation draft; from then on the quotation is the
    priced truth and these stay the deal's original expectation."""

    __tablename__ = "opportunity_items"
    __table_args__ = (
        CheckConstraint(
            "product_id IS NOT NULL OR product_name_snapshot IS NOT NULL",
            name="opportunity_items_names_a_product_check",
        ),
    )

    opportunity_id: Mapped[str] = mapped_column(ForeignKey("opportunities.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id"), nullable=True, index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    product_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    spec: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(12, 2))
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    opportunity: Mapped["Opportunity"] = relationship()
    product: Mapped[Product | None] = relationship()
    sku: Mapped[ProductSku | None] = relationship()


class OpportunityContact(TenantRecord, MetadataJsonbMixin, Base):
    """Who, on the customer's side, matters to this deal and how: the
    decision maker, the champion, the gatekeeper — Salesforce's
    OpportunityContactRole. One row per person per deal; `role` is the type
    option family `opportunity_contact_role`; one primary per deal, the
    rolodex's own convention."""

    __tablename__ = "opportunity_contacts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "opportunity_id", "contact_id", name="opportunity_contacts_uk"),
    )

    opportunity_id: Mapped[str] = mapped_column(ForeignKey("opportunities.id"), index=True)
    contact_id: Mapped[str] = mapped_column(ForeignKey("customer_contacts.id"), index=True)
    role: Mapped[str | None] = mapped_column(String(50), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    opportunity: Mapped["Opportunity"] = relationship()
    contact: Mapped[CustomerContact] = relationship()


class Event(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """Something scheduled with, or about, a customer: a visit, a meeting, a
    demo, a call booked for Thursday. Personal like the lead (mine to plan,
    everyone's to read) and approval-free: it is planned, then it was held or
    cancelled. What was said when it was held is an Activity logged from it
    (`POST /events/{id}/log`), not a state of the event. Internal events with
    no customer are legal — the parties are optional here, unlike an
    activity's."""

    __tablename__ = "events"
    __table_args__ = (
        UniqueConstraint("tenant_id", "event_no", name="events_event_no_uk"),
    )

    event_no: Mapped[str] = mapped_column(String(64))
    subject: Mapped[str] = mapped_column(String(200))
    # type option family `event_type`
    event_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id"), nullable=True, index=True)
    opportunity_id: Mapped[str | None] = mapped_column(ForeignKey("opportunities.id"), nullable=True, index=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    location: Mapped[str | None] = mapped_column(String(300), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="planned")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship()


class EventParticipant(TenantRecord, MetadataJsonbMixin, Base):
    """Who an event involves: one of our people, or one of the customer's
    (a rolodex contact) — exactly one per row. `response` is the type option
    family `event_response` (invited, accepted, declined, attended)."""

    __tablename__ = "event_participants"
    __table_args__ = (
        CheckConstraint(
            "(employee_id IS NOT NULL) <> (contact_id IS NOT NULL)",
            name="event_participants_one_person_check",
        ),
        Index(
            "event_participants_employee_uk", "tenant_id", "event_id", "employee_id",
            unique=True,
            postgresql_where=text("employee_id IS NOT NULL"),
            sqlite_where=text("employee_id IS NOT NULL"),
        ),
        Index(
            "event_participants_contact_uk", "tenant_id", "event_id", "contact_id",
            unique=True,
            postgresql_where=text("contact_id IS NOT NULL"),
            sqlite_where=text("contact_id IS NOT NULL"),
        ),
    )

    event_id: Mapped[str] = mapped_column(ForeignKey("events.id"), index=True)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    contact_id: Mapped[str | None] = mapped_column(ForeignKey("customer_contacts.id"), nullable=True, index=True)
    response: Mapped[str | None] = mapped_column(String(50), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    event: Mapped[Event] = relationship()


class CommunicationEvent(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One message that passed between us and a customer — an email, a text,
    a chat message, a phone call's existence — recorded as a fact after it
    happened. Oryh does not send these: the person's mail client or the
    agent's own channel does, under the person's explicit say-so, and this
    row is the record. `message_id` is the channel's own id (an email's
    Message-ID), unique per workspace when present, so the same mail
    imported twice is one row; `thread_id` groups a conversation."""

    __tablename__ = "communication_events"
    __table_args__ = (
        CheckConstraint("direction IN ('inbound', 'outbound')", name="communication_events_direction_check"),
        CheckConstraint(
            "customer_id IS NOT NULL OR lead_id IS NOT NULL OR opportunity_id IS NOT NULL OR contact_id IS NOT NULL",
            name="communication_events_names_a_party_check",
        ),
        Index(
            "communication_events_message_uk", "tenant_id", "message_id",
            unique=True,
            postgresql_where=text("message_id IS NOT NULL"),
            sqlite_where=text("message_id IS NOT NULL"),
        ),
    )

    # type option family `communication_channel`
    channel: Mapped[str] = mapped_column(String(50))
    direction: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str | None] = mapped_column(String(500), nullable=True)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    from_address: Mapped[str | None] = mapped_column(String(320), nullable=True)
    to_addresses: Mapped[list] = mapped_column(JsonType, default=list)
    cc_addresses: Mapped[list] = mapped_column(JsonType, default=list)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    message_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    thread_id: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id"), nullable=True, index=True)
    opportunity_id: Mapped[str | None] = mapped_column(ForeignKey("opportunities.id"), nullable=True, index=True)
    contact_id: Mapped[str | None] = mapped_column(ForeignKey("customer_contacts.id"), nullable=True, index=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class Activity(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One contact with a customer that already happened — a call, a visit,
    a meeting, a message — with what was said and what comes next. The CRM
    plan's "customer follow-up record": the fact the agent used to have to keep in the
    conversation. Hangs off a customer, a lead or an opportunity (at least
    one); may name the event it was logged from and the message it records.
    `content` is the summary the person confirmed; `source_text` their own
    words. No lifecycle — it happened."""

    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint(
            "customer_id IS NOT NULL OR lead_id IS NOT NULL OR opportunity_id IS NOT NULL",
            name="activities_names_a_party_check",
        ),
    )

    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id"), nullable=True, index=True)
    opportunity_id: Mapped[str | None] = mapped_column(ForeignKey("opportunities.id"), nullable=True, index=True)
    contact_id: Mapped[str | None] = mapped_column(ForeignKey("customer_contacts.id"), nullable=True, index=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    # type option families `activity_type` and `activity_outcome`
    activity_type: Mapped[str] = mapped_column(String(50))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    subject: Mapped[str] = mapped_column(String(200))
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(50), nullable=True)
    next_action: Mapped[str | None] = mapped_column(String(500), nullable=True)
    next_action_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    event_id: Mapped[str | None] = mapped_column(ForeignKey("events.id"), nullable=True, index=True)
    communication_event_id: Mapped[str | None] = mapped_column(
        ForeignKey("communication_events.id"), nullable=True, index=True
    )

    employee: Mapped[Employee] = relationship()


class Campaign(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One marketing effort — a trade fair, a webinar, a mailing, an ad run —
    that leads and deals can be attributed to. Salesforce's Campaign, with
    the parts that are FACTS: when it ran, what it cost, who owns it, who was
    reached (the members). What it earned is never stored here: it is the
    leads and opportunities carrying `campaign_id`, read live.

    Not a personal document (marketing runs it for everyone) and approval-
    free: `campaign.manage` files and advances. A parent lets a season roll
    up its fairs."""

    __tablename__ = "campaigns"
    __table_args__ = (
        UniqueConstraint("tenant_id", "campaign_no", name="campaigns_campaign_no_uk"),
    )

    campaign_no: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    # type option family `campaign_type`; the tenant's vocabulary
    campaign_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    parent_campaign_id: Mapped[str | None] = mapped_column(
        ForeignKey("campaigns.id"), nullable=True, index=True
    )
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    budget: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    actual_cost: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    expected_revenue: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    status: Mapped[str] = mapped_column(String(50), default="planned")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship()
    parent: Mapped["Campaign | None"] = relationship(remote_side="Campaign.id")


class CampaignMember(TenantRecord, MetadataJsonbMixin, Base):
    """Who a campaign reached: a lead, or a customer (optionally one of its
    contacts) — exactly one party per row, held by a CHECK. `member_status`
    is the type option family `campaign_member_status` (targeted, sent,
    responded, attended, converted, declined by default). Not a document:
    no lifecycle, no soft delete — a member removed is a row deleted."""

    __tablename__ = "campaign_members"
    __table_args__ = (
        CheckConstraint(
            "(lead_id IS NOT NULL) <> (customer_id IS NOT NULL)",
            name="campaign_members_one_party_check",
        ),
        Index(
            "campaign_members_lead_uk", "tenant_id", "campaign_id", "lead_id",
            unique=True,
            postgresql_where=text("lead_id IS NOT NULL"),
            sqlite_where=text("lead_id IS NOT NULL"),
        ),
        Index(
            "campaign_members_customer_uk", "tenant_id", "campaign_id", "customer_id",
            unique=True,
            postgresql_where=text("customer_id IS NOT NULL AND contact_id IS NULL"),
            sqlite_where=text("customer_id IS NOT NULL AND contact_id IS NULL"),
        ),
        Index(
            "campaign_members_contact_uk", "tenant_id", "campaign_id", "customer_id", "contact_id",
            unique=True,
            postgresql_where=text("contact_id IS NOT NULL"),
            sqlite_where=text("contact_id IS NOT NULL"),
        ),
    )

    campaign_id: Mapped[str] = mapped_column(ForeignKey("campaigns.id"), index=True)
    lead_id: Mapped[str | None] = mapped_column(ForeignKey("leads.id"), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(
        ForeignKey("customers.id"), nullable=True, index=True
    )
    contact_id: Mapped[str | None] = mapped_column(
        ForeignKey("customer_contacts.id"), nullable=True, index=True
    )
    member_status: Mapped[str] = mapped_column(String(50), default="targeted")
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    campaign: Mapped[Campaign] = relationship()
    lead: Mapped["Lead | None"] = relationship()
    customer: Mapped[Customer | None] = relationship()
    contact: Mapped[CustomerContact | None] = relationship()


class Lead(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One unqualified potential customer: someone met at a trade fair, a
    number from an ad inquiry, a referral — before anybody has decided they
    belong in master data. The pipeline's front door, and a personal
    document (owner-checked like a quotation): my leads are mine to work.

    No lines, no approval half. Qualification is the salesperson's own
    judgment, so the one filing capability (`crm.own`) advances the machine
    too. The lifecycle ends at `converted` — written only by the conversion
    bridge (/leads/{id}/convert), which creates or names the Customer this
    lead became and records it in `converted_customer_id` — or at
    `disqualified`, from which a lead may come back to `contacted` when the
    budget reappears. A CHECK insists a lead names SOMEBODY: a company or a
    person, at least one."""

    __tablename__ = "leads"
    __table_args__ = (
        UniqueConstraint("tenant_id", "lead_no", name="leads_lead_no_uk"),
        CheckConstraint(
            "company_name IS NOT NULL OR contact_name IS NOT NULL",
            name="leads_names_somebody_check",
        ),
        # listed by tenant + status, newest first (migration 0096)
        Index("leads_tenant_status_idx", "tenant_id", "status", text("created_at DESC")),
    )

    lead_no: Mapped[str] = mapped_column(String(64))
    company_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    wechat: Mapped[str | None] = mapped_column(String(100), nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    # free text on purpose — trade fair/personal referral/Douyin: the vocabulary is the
    # tenant's habit, and the skill teaches consistency instead of a table
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # the campaign this lead came from — attribution, so "which fair paid
    # for itself" is a count, not a recollection. `source` stays the free
    # text it always was; the campaign is the record behind it when there is one
    campaign_id: Mapped[str | None] = mapped_column(
        ForeignKey("campaigns.id"), nullable=True, index=True
    )
    # where the inquiry is from; the customer it converts into inherits it
    geo_id: Mapped[str | None] = mapped_column(ForeignKey("geos.id"), nullable=True, index=True)
    # who introduced it — a customer already on file and, when known, the
    # person there; the conversion carries them onto the deal as its referrer
    referrer_customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    referrer_contact_id: Mapped[str | None] = mapped_column(ForeignKey("customer_contacts.id"), nullable=True, index=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    status: Mapped[str] = mapped_column(String(50), default="new")
    converted_customer_id: Mapped[str | None] = mapped_column(
        ForeignKey("customers.id"), nullable=True, index=True
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship()
    converted_customer: Mapped[Customer | None] = relationship(foreign_keys=[converted_customer_id])


class Opportunity(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One deal being pursued: a name, a customer (matched or a free-text
    snapshot, the quotation's convention), what it might be worth and when
    it might close. The pipeline's second half — usually born from a
    converted lead (`lead_id`), legally born without one.

    Personal like the lead: `crm.own` files and advances. `expected_amount`
    is the salesperson's estimate, not a price fact — actual money lives in
    the quotations and orders this deal produces. `closed_at` stamps when
    the machine enters the literal `won` or `lost` (the shipment
    convention); a lost deal that comes back is a NEW opportunity, because
    "how long do deals take" is a question `closed_at - created_at` should
    answer honestly."""

    __tablename__ = "opportunities"
    __table_args__ = (
        UniqueConstraint("tenant_id", "opportunity_no", name="opportunities_opportunity_no_uk"),
        # listed by tenant + status, newest first (migration 0096)
        Index("opportunities_tenant_status_idx", "tenant_id", "status", text("created_at DESC")),
    )

    opportunity_no: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(200))
    customer_id: Mapped[str | None] = mapped_column(
        ForeignKey("customers.id"), nullable=True, index=True
    )
    customer_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    lead_id: Mapped[str | None] = mapped_column(
        ForeignKey("leads.id"), nullable=True, index=True
    )
    # inherited from the lead at conversion, or named directly on a deal
    # that arrived without a lead
    campaign_id: Mapped[str | None] = mapped_column(
        ForeignKey("campaigns.id"), nullable=True, index=True
    )
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    expected_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    expected_close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # the salesperson's read of the odds, 0–100; the workflow definition may
    # say what each stage usually means, the server never computes it
    probability: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # type option families `opportunity_lost_reason`; free text for the rival
    lost_reason: Mapped[str | None] = mapped_column(String(50), nullable=True)
    competitor: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # the lead's `source` vocabulary, for a deal that arrived without a lead
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="open")
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship()
    customer: Mapped[Customer | None] = relationship()
    lead: Mapped[Lead | None] = relationship()


class FinAccount(TenantRecord, CustomFieldsJsonbMixin, Base):
    """One place the company's money sits: a bank account, the cash box, or a
    third-party payment balance (WeChat Pay/Alipay/PayPal merchant accounts).
    Modeled on OFBiz FinAccount minus the retail machinery (authorizations,
    gift certificates, replenish) — the agent-native shape is a register and
    its running balance.

    `current_balance` is DERIVED: nothing may write it directly — every
    movement is a FinAccountTrans appended through post_fin_account_trans(),
    and the balance moves only there. The opening balance is the register's
    first row (trans_type `opening`), never an edit. Same discipline, same
    reason as the inventory ledger: the register is the truth, the account
    row a running sum of it.

    `account_type` is the tenant-extensible `fin_account_type` vocabulary
    (bank / cash / wallet / other shipped); `institution` is the bank — or
    WeChat Pay/Alipay/PayPal, which is why the column is not called bank_name.
    A PayPal holding several currencies is several accounts, one per
    currency; conversions are a transfer pair whose amounts differ by
    exactly the exchange."""

    __tablename__ = "fin_accounts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="fin_accounts_tenant_name_uk"),
    )

    name: Mapped[str] = mapped_column(String(200))
    institution: Mapped[str | None] = mapped_column(String(200), nullable=True)
    account_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    account_type: Mapped[str] = mapped_column(String(50), default="bank")
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    current_balance: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    status: Mapped[str] = mapped_column(String(20), default="active")
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class FinAccountTrans(IdMixin, TenantMixin, CreatedAtMixin, CustomFieldsJsonbMixin, Base):
    """One movement on one fin account — the bank's fact, appended and never
    edited. Modeled on OFBiz FinAccountTrans with the lifecycle deliberately
    removed: a statement line has no approval flow, and a wrong row is
    corrected by a counter-entry, the ledger doctrine everywhere here.

    `amount` is SIGNED (the net effect on the balance). Third-party payment
    lines carry the split the fee economy forces: `gross_amount` −
    `fee_amount` = `amount` when both are present (a customer's ¥100 with a
    ¥0.6 platform fee lands as one row, fees stay queryable, and the dedup
    key stays one-per-statement-line). Banks leave both null.

    Provenance keeps the ledger's three-worlds shape:
    - `payment_id` — the closed chain: this line IS that payment document's
      cash landing (B2B; retail lines have no payment document and leave it
      null — their reconciliation is the daily aggregate, an agent act).
    - the generic (`entity_type`, `entity_id`) pair — a retail line matched
      to its order, a refund line to the RETURN row, anything else.
    - `custom_fields` — the PSP's raw facts (WeChat Pay transaction number, buyer ids).

    `reference_no` is the bank's own line id, partially unique per account,
    which is what makes re-importing the same statement idempotent. The bank
    facts (amount, dates, type, reference) are immutable; the reconciliation
    links are OUR annotation and stay settable — the frozen-row-gains-a-name
    rule the external links established."""

    __tablename__ = "fin_account_transactions"
    __table_args__ = (
        Index(
            "fin_account_trans_reference_uq",
            "tenant_id", "fin_account_id", "reference_no",
            unique=True,
            postgresql_where=text("reference_no IS NOT NULL"),
            sqlite_where=text("reference_no IS NOT NULL"),
        ),
        Index("fin_account_trans_account_date_idx", "tenant_id", "fin_account_id", "trans_date"),
    )

    fin_account_id: Mapped[str] = mapped_column(ForeignKey("fin_accounts.id"), index=True)
    trans_type: Mapped[str] = mapped_column(String(20))
    amount: Mapped[float] = mapped_column(Numeric(14, 2))
    gross_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    fee_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    # the bank's value date; created_at is when WE recorded it
    trans_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # the other side as the statement prints it — free text, statements are messy
    counterparty: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    reference_no: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payment_id: Mapped[str | None] = mapped_column(
        ForeignKey("payments.id"), nullable=True, index=True
    )
    # one bank debit settling MANY payments (a payroll batch, a supplier
    # payment run): the payments' shared reference_no, which IS the batch —
    # there is no batch object. Set only when the members sum to this line.
    payment_reference_no: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    account: Mapped[FinAccount] = relationship()

    @property
    def account_status(self) -> str | None:
        """The account's status, on the line: an archived account's register
        is history, and every row of it says so."""
        return self.account.status if self.account is not None else None


class Resource(TenantRecord, MetadataJsonbMixin, Base):
    __tablename__ = "resources"
    __table_args__ = (
        Index(
            "resources_tenant_code_uk",
            "tenant_id", "code",
            unique=True,
            postgresql_where=text("code IS NOT NULL"),
            sqlite_where=text("code IS NOT NULL"),
        ),
    )

    resource_type: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(200))
    code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    booking_mode: Mapped[str] = mapped_column(String(20), default="exclusive")
    max_quantity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")


class ObjectTypeDefinition(TenantRecord, Base):
    """Per-tenant type registry: payload shape (json_schema) and lifecycle
    (state_machine) for both custom business object types and builtin
    entities such as timesheet_header."""

    __tablename__ = "object_type_definitions"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "entity_kind", "object_type",
            name="object_type_definitions_tenant_kind_type_uk",
        ),
    )

    entity_kind: Mapped[str] = mapped_column(String(20), default="business_object")
    object_type: Mapped[str] = mapped_column(String(100))
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    json_schema: Mapped[dict] = mapped_column("json_schema", JsonType, default=dict)
    state_machine: Mapped[dict | None] = mapped_column("state_machine", JsonType, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class TypeOption(TenantRecord, Base):
    """Tenant-visible type vocabulary (price types, adjustment types, expense
    categories, work types — OFBiz-style *_TYPE tables, one table for all
    families). kind=system rows mirror the shipped catalog and get their
    titles/descriptions refreshed on deploy; kind=custom rows are
    tenant-defined. Archiving (either kind) removes a value from what new
    records may use — history keeps whatever it already says. A tenant with
    no rows at all for a family simply has not customized it: the shipped
    catalog applies verbatim."""

    __tablename__ = "type_options"
    __table_args__ = (
        UniqueConstraint("tenant_id", "family", "name", name="type_options_tenant_family_name_uk"),
    )

    # product_price_type / sales_adjustment_type / expense_category / work_type
    family: Mapped[str] = mapped_column(String(50), index=True)
    name: Mapped[str] = mapped_column(String(50))
    kind: Mapped[str] = mapped_column(String(20), default="custom")
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Which way a value of this kind moves money: +1 adds, -1 deducts, null
    # says nothing. Only families where the sign IS the meaning use it — a
    # payslip's individual income tax line recorded as +2000 rather than -2000 pays the person
    # 4000 too much, so the vocabulary declares the direction and the write
    # path checks it. A tenant adding its own deduction type declares its own.
    sign: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class Capability(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """Tenant-visible capability catalog. kind=system rows mirror the
    product's enforcement points and are synced on deploy; kind=custom rows
    are tenant-defined and enforce at the skill-distribution and
    flow-routing layers, never the core API."""

    __tablename__ = "capabilities"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="capabilities_tenant_name_uk"),
    )

    name: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20), default="custom")
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    scopable: Mapped[bool] = mapped_column(Boolean, default=False)
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class Role(TenantRecord, Base):
    """Named bundle of permission grants. System roles (admin/member) are
    seeded per tenant with behavior-preserving defaults; tenants add custom
    roles (approver, finance, service provider …) and tune grants."""

    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="roles_tenant_name_uk"),
    )

    name: Mapped[str] = mapped_column(String(50))
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    permissions_jsonb: Mapped[list] = mapped_column("permissions_jsonb", JsonType, default=list)
    # What our shipped defaults last gave this role, recorded at the moment we
    # gave it. Same device as `TenantSkill.catalog_required_capability`, and it
    # answers the question that made new capabilities unreachable for years:
    # a capability absent from `member` is either one we shipped after this
    # workspace was created, or one the workspace removed on purpose, and
    # `permissions_jsonb` alone cannot tell those apart. With a record of what
    # we gave, it can — absent from both means never offered, so grant it;
    # present here and absent there means removed, so leave it removed.
    #
    # NULL means we have no record: roles a tenant invented (we ship no
    # defaults for them and never will), and any role predating the column.
    # A NULL baseline grants nothing — it is filled in on the next sync so the
    # comparison starts working from then on, rather than guessing backwards.
    catalog_permissions_jsonb: Mapped[list | None] = mapped_column(
        "catalog_permissions_jsonb", JsonType, nullable=True, default=None
    )
    is_system: Mapped[bool] = mapped_column(Boolean, default=False)


class TenantSkill(TenantRecord, Base):
    """Tenant-authored agent skill: the process contract a tenant's agents
    load to run a customer-specific workflow. Stored as data so tenants can
    define workflows without touching the shared codebase."""

    __tablename__ = "tenant_skills"
    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="tenant_skills_tenant_name_uk"),
    )

    name: Mapped[str] = mapped_column(String(100))
    # "product" skills are provisioned from the shipped skills/ catalog and
    # refreshed on deploy; "custom" skills are tenant-authored.
    kind: Mapped[str] = mapped_column(String(20), default="custom")
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # capability gate for skill-bundle distribution: only users whose role
    # covers this capability receive the skill; null = everyone
    required_capability: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # what the shipped catalog last said required_capability is (product
    # skills only; null on custom). The catalog sync compares against this to
    # tell a tenant's re-gate from an untouched default: equal → keep tracking
    # the catalog, different → the tenant owns the gate, leave it alone.
    catalog_required_capability: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # "capability" (default) = whoever passes required_capability;
    # "targeted" = only the audience in tenant_skill_assignments, and an empty
    # audience means nobody. Explicit rather than inferred from row count, so
    # emptying the audience narrows rather than silently re-broadcasting.
    distribution_mode: Mapped[str] = mapped_column(String(20), default="capability")
    # what the shipped catalog last said distribution_mode is (product skills
    # only; null on custom) — the same tracking rule as the gate: equal to the
    # tenant's value → keep following the catalog, different → the tenant
    # decided, leave it alone. Exists so a skill the runner drives (the
    # `*-approval-flow` family) can ship `targeted` with nobody named and stay
    # out of every person's bundle without a tenant having to say so.
    catalog_distribution_mode: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # The workspace's own refinement of a skill it did not write: "report brief summaries only",
    # "include the project name on expense claims". Appended as a section when the bundle renders, and
    # NEVER touched by the catalog sync — the third knob a tenant owns outright,
    # beside required_capability and distribution_mode.
    #
    # It exists so a preference does not cost a fork. Editing `files_jsonb` on a
    # product skill turns it `custom`, which stops catalog updates forever; a
    # tenant who wanted one sentence changed would stop receiving every
    # correction shipped afterwards. Calibration refines, the catalog keeps
    # improving underneath.
    #
    # It cannot widen what the skill may do: the rendered section says so, and
    # the skill's own "What This Skill Never Does" wins on contradiction. A
    # tenant cannot calibrate an agent past an approval boundary.
    calibration: Mapped[str | None] = mapped_column(Text, nullable=True)
    # {relative_path: content}; must contain "SKILL.md"
    files_jsonb: Mapped[dict] = mapped_column("files_jsonb", JsonType, default=dict)
    version: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="active")
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class TenantSkillAssignment(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """Who a skill is for — the audience axis, beside required_capability's
    "what you must be allowed to do".

    The two compose as AND, never OR: a skill in someone's bundle tells their
    agent it may do the thing, so shipping one past the capability gate would
    only produce an agent that 403s on every call. Audience narrows; it never
    grants.
    """

    __tablename__ = "tenant_skill_assignments"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "skill_id", "subject_type", "subject_id",
            name="tenant_skill_assignments_uk",
        ),
    )

    skill_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False), ForeignKey("tenant_skills.id", ondelete="CASCADE"), index=True
    )
    subject_type: Mapped[str] = mapped_column(String(20))
    # a users.id when subject_type="user"; a role NAME when "role" — roles are
    # referred to by name in User.role and in permission grants alike
    subject_id: Mapped[str] = mapped_column(String(100))
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class BusinessRule(TenantRecord, SoftDeleteAttributionMixin, CustomFieldsJsonbMixin, Base):
    """A rule the workspace wrote down, of one of four kinds, published with a
    version and a name (docs/plans/business-rules-refactor-2026-10-06.zh.md):

      * `policy`        — employee handbook, expense policy, compensation policy, external standards;
                          keyed to nothing (`object_type` may be null)
      * `approval_flow` — how documents of one type route after submission:
                          who decides, on what branches, when it ends, whether
                          people are told. What `workflow_definitions` held.
      * `data_rule`     — what a document of one type must satisfy when it is
                          filed; the submit skill's check and the flow skill's
                          calibration gate read the same row
      * `linkage`       — what happens elsewhere when a document of one type
                          reaches a state: pick before shipping, a payout todo
                          after approval. Executed by the family's flow skill
                          through the existing endpoints; the server never
                          creates a document on a status change

    Three of them are scoped to an object type and get their `code` generated
    (`approval_flow:builtin:sales_order:default`); a policy's code is the
    workspace's own policy code. The lifecycle is the policy's and is shared:
    draft, publish with the previous version closed the day before, effective
    dates that answer "what applied in March", repeal, a visibility and a
    capability gate, every act audited. `kind` answers which question the row
    answers, `object_type` what it is keyed to, `visibility` who reads it —
    which is why these were four tables' worth of concept and are one table.

    `origin`/`catalog_hash` mark a row seeded from the shipped `rules/`
    catalog (as a draft) so the catalog sync can tell an untouched seed, which
    it refreshes, from one the workspace adopted, which it never touches.

    OFBiz models this as `Content` + `DataResource` + `ContentRevision` +
    `ContentApproval`: a general CMS where reading one paragraph costs four
    joins and brings `decoratorContentId` and `childLeafCount` along with it.
    The shape worth keeping is smaller — a versioned document with a publisher,
    an effective range and a visibility (`DataResource.isPublic` is exactly the
    "public visibility" field, only boolean where an HR policy needs three values).

    **Status is a marker; the dates are the truth.** `published` means "this is
    the current version of this code", and the partial unique index holds that.
    What actually applied in March is answered by `effective_from`/`_thru`
    across every non-draft version — the same stance settlement takes, where
    `paid` is a flow marker and `outstanding_amount` is the fact.
    """

    __tablename__ = "business_rules"
    __table_args__ = (
        UniqueConstraint("tenant_id", "code", "version", name="policies_version_uk"),
        CheckConstraint(
            "kind in ('policy', 'approval_flow', 'data_rule', 'linkage')",
            name="business_rules_kind_ck",
        ),
        # a scoped kind names what it is keyed to; a policy may be keyed to nothing
        CheckConstraint(
            "kind = 'policy' or (entity_kind is not null and object_type is not null and name is not null)",
            name="business_rules_scope_ck",
        ),
        # a policy carries its category; the other kinds are classified by `kind`
        CheckConstraint(
            "kind <> 'policy' or category is not null",
            name="business_rules_category_ck",
        ),
        Index("business_rules_scope_idx", "tenant_id", "kind", "entity_kind", "object_type", "status"),
        CheckConstraint(
            "visibility in ('internal', 'restricted', 'public')",
            name="policies_visibility_ck",
        ),
        CheckConstraint(
            "status in ('draft', 'published', 'superseded', 'repealed')",
            name="policies_status_ck",
        ),
        # a restricted policy that names no capability is readable by everyone,
        # which is the opposite of what it says
        CheckConstraint(
            "visibility <> 'restricted' or required_capability is not null",
            name="policies_restricted_needs_capability_ck",
        ),
        # who published it and when is the whole point of publishing it
        CheckConstraint(
            "status <> 'published' or (published_at is not null and published_by is not null)",
            name="policies_published_attribution_ck",
        ),
        CheckConstraint(
            "effective_thru is null or effective_from is null "
            "or effective_thru >= effective_from",
            name="policies_effective_period_ck",
        ),
        Index("policies_code_idx", "tenant_id", "code", "version"),
        Index("policies_category_idx", "tenant_id", "category", "status"),
        # one live version per policy code — two documents both claiming to be the
        # current expense policy is the failure this table exists to prevent
        Index(
            "policies_current_version_uk",
            "tenant_id", "code",
            unique=True,
            postgresql_where=text("status = 'published' AND deleted_at IS NULL"),
            sqlite_where=text("status = 'published' AND deleted_at IS NULL"),
        ),
    )

    # a policy's own code is ≤ 50; a scoped kind's is generated from its scope
    code: Mapped[str] = mapped_column(String(255))
    version: Mapped[int] = mapped_column(Integer, default=1)
    kind: Mapped[str] = mapped_column(String(20), default="policy")
    # the scope of a scoped kind: which object type's documents it is about
    entity_kind: Mapped[str | None] = mapped_column(String(20), nullable=True)
    object_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # one scope may carry several named sequences (`default`, the usual one)
    name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    # `tenant` (written here) or `catalog` (seeded from the shipped rules/ tree)
    origin: Mapped[str] = mapped_column(String(20), default="tenant")
    catalog_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # a policy's category (hr, payroll, external_standard …); null on the other kinds
    category: Mapped[str | None] = mapped_column(String(30), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Markdown, and the server never parses it
    body: Mapped[str] = mapped_column(Text)
    # The same rules again in whatever structure the workspace finds useful, for
    # an agent that would rather read a figure than a paragraph. Optional, free
    # in shape, and **never interpreted by the server** — it has no more standing
    # here than `body` does. It lives on the policy row rather than in a table of
    # its own for a reason worth keeping: a separate table would be a second
    # source of truth for the same rules, drifting from the prose with nothing
    # to notice. Here it versions, publishes and freezes with the document it
    # restates, because it IS the document.
    rules_json: Mapped[dict | None] = mapped_column("rules_json", JsonType, nullable=True)
    visibility: Mapped[str] = mapped_column(String(20), default="internal")
    # only consulted when visibility = 'restricted'; reuses the scopable
    # `verb:scope` grammar so an HR policy can be pinned to `payroll.read`
    # without inventing a second permission vocabulary
    required_capability: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_thru: Mapped[date | None] = mapped_column(Date, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    published_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    supersedes_id: Mapped[str | None] = mapped_column(
        ForeignKey("business_rules.id"), nullable=True, index=True
    )
    attachment_id: Mapped[str | None] = mapped_column(
        ForeignKey("attachments.id"), nullable=True, index=True
    )
    owner_employee_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.id"), nullable=True, index=True
    )
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


# The name the policy family had before it became one kind of business rule.
# Scripts outside the repository still say it; nothing new should.
Policy = BusinessRule


class BusinessObject(TenantRecord, SoftDeleteAttributionMixin, Base):
    __tablename__ = "business_objects"

    object_type: Mapped[str] = mapped_column(String(100))
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    payload_jsonb: Mapped[dict] = mapped_column("payload_jsonb", JsonType, default=dict)
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open")
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class BusinessObjectLink(IdMixin, TenantMixin, CreatedAtMixin, MetadataJsonbMixin, Base):
    __tablename__ = "business_object_links"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "source_object_id",
            "target_object_id",
            "link_type",
            name="business_object_links_unique_link",
        ),
    )

    source_object_id: Mapped[str] = mapped_column(ForeignKey("business_objects.id"), index=True)
    target_object_id: Mapped[str] = mapped_column(ForeignKey("business_objects.id"), index=True)
    link_type: Mapped[str] = mapped_column(String(100))

    source_object: Mapped[BusinessObject] = relationship(foreign_keys=[source_object_id])
    target_object: Mapped[BusinessObject] = relationship(foreign_keys=[target_object_id])


class TimesheetHeader(TenantRecord, SoftDeleteAttributionMixin, CustomFieldsJsonbMixin, Base):
    __tablename__ = "timesheet_headers"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id",
            "employee_id",
            "period_start",
            "period_end",
            name="timesheet_headers_tenant_employee_period_uk",
        ),
    )

    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship(back_populates="timesheet_headers")
    entries: Mapped[list["TimesheetEntry"]] = relationship(back_populates="header")


class EmployeeLeave(TenantRecord, SoftDeleteAttributionMixin, CustomFieldsJsonbMixin, Base):
    """One person's leave, as a fact: which kind, over which dates, how long,
    and where it got to. OFBiz's `EmplLeave`, with its three compromises undone.

    OFBiz keys this `(partyId, leaveTypeId, fromDate)` and hangs the approval
    off two columns on the row — `approverPartyId` and `leaveStatus`. Both are
    dropped here. The key becomes an id so that changing the dates is a new
    record rather than a delete-and-recreate that loses the history; the
    approval becomes `approval_records` + todos like every other family, so a
    workspace can have two levels, a return with a reason, and a trail.

    **There is no balance anywhere in this model, and that is the design.**
    "How many days do I have left" is not a fact anybody recorded — it follows
    from the tenant's leave policy applied to this person's length of service and these
    rows. Storing it would freeze a conclusion drawn under rules that change:
    a company that revises annual leave mid-year, or backdates a compensatory leave ratio, would have
    a ledger full of entries that were true under the old text. Computed, the
    same revision simply produces different answers, including for the past —
    `GET /business-rules?in_force_on=…` answers what the rule WAS. This is the same
    stance payroll takes on tax and quotations take on drift: the server keeps
    the facts, the agent applies the rules and shows its working.

    `duration_days` is the exception that proves it. It is a snapshot of the
    length as computed when the request was filed — weekends and holidays
    already taken out per the policy of that day — and it freezes with the
    approval, exactly as a quotation freezes `list_price_snapshot`. What the
    entitlement was is recomputed on demand; what this particular absence cost
    is what the approver agreed to."""

    __tablename__ = "employee_leaves"
    __table_args__ = (
        CheckConstraint("thru_date >= from_date", name="employee_leaves_period_ck"),
        # Half days are the point of the decimal; a request for zero days is a
        # request for nothing, and negative leave is not a thing.
        CheckConstraint("duration_days > 0", name="employee_leaves_duration_ck"),
        Index("employee_leaves_employee_idx", "tenant_id", "employee_id", "from_date"),
        Index("employee_leaves_type_idx", "tenant_id", "leave_type", "from_date"),
    )

    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    # `leave_type` type-option family; the server never branches on the value
    leave_type: Mapped[str] = mapped_column(String(50), index=True)
    from_date: Mapped[date] = mapped_column(Date, index=True)
    thru_date: Mapped[date] = mapped_column(Date)
    # Days, with halves. Whether a Saturday inside the range counts is the
    # tenant's rule, applied by the agent before it writes this number — the
    # server stores what was agreed, not a date subtraction of its own.
    duration_days: Mapped[float] = mapped_column(Numeric(6, 2))
    # OFBiz splits this into a second classification table. Free text here: the
    # reason for one absence is prose, and a tree of reason codes is structure
    # nobody queries.
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship()


class TimesheetEntry(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    __tablename__ = "timesheet_entries"

    header_id: Mapped[str] = mapped_column(ForeignKey("timesheet_headers.id"), index=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    work_date: Mapped[date] = mapped_column(Date, index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    project_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    client: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # a task of this entry's project, counted per task; `task` stays the
    # free-text name for entries that point at none
    task_id: Mapped[str | None] = mapped_column(ForeignKey("project_tasks.id"), nullable=True, index=True)
    task: Mapped[str | None] = mapped_column(String(200), nullable=True)
    hours: Mapped[float] = mapped_column(Numeric(5, 2))
    work_type: Mapped[str] = mapped_column(String(20), default="regular")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    header: Mapped[TimesheetHeader] = relationship(back_populates="entries")
    project: Mapped[Project | None] = relationship()


class Attachment(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """Tenant-scoped binary evidence (receipts, invoices). Standalone blobs:
    linking is the referencing object's job (e.g. expense_items.attachment_id).
    Uploads are idempotent per (tenant, sha256) — the same file claimed twice
    resolves to the same row, which is also the duplicate-receipt signal."""

    __tablename__ = "attachments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "sha256", name="attachments_tenant_sha256_uk"),
    )

    filename: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
    uploaded_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


class ExpenseClaim(TenantRecord, SoftDeleteAttributionMixin, CustomFieldsJsonbMixin, Base):
    __tablename__ = "expense_claims"

    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    # the cost centre this document books against (budgets phase 3): the one
    # its writer names; the server infers none
    cost_center_id: Mapped[str | None] = mapped_column(ForeignKey("cost_centers.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    claim_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # running sum of the payments applied to this claim. The machine's `paid`
    # state stays as the flow's marker, but the money fact now lives in the
    # payment ledger — so "how much did we actually pay out" is answerable
    # without trusting a status. Historical `paid` claims predate the ledger and
    # are deliberately not backfilled.
    applied_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0)

    employee: Mapped[Employee] = relationship()
    items: Mapped[list["ExpenseItem"]] = relationship(back_populates="claim")


class ExpenseItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    __tablename__ = "expense_items"

    claim_id: Mapped[str] = mapped_column(ForeignKey("expense_claims.id"), index=True)
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    expense_date: Mapped[date] = mapped_column(Date, index=True)
    category: Mapped[str] = mapped_column(String(50), default="other")
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    tax_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    vendor_id: Mapped[str | None] = mapped_column(ForeignKey("vendors.id"), nullable=True, index=True)
    merchant: Mapped[str | None] = mapped_column(String(200), nullable=True)
    invoice_number: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    invoice_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    project_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    client: Mapped[str | None] = mapped_column(String(200), nullable=True)
    attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True, index=True)
    # full structured extraction from the receipt (tax-invoice code, buyer's tax identifier, …);
    # the typed columns above are the queryable subset
    extracted_fields_jsonb: Mapped[dict] = mapped_column("extracted_fields_jsonb", JsonType, default=dict)
    # the budget line this spend is sent to when no collection rule reaches it
    # (plan docs/plans/budgets-2026-10-27.md, B6); checked and copied forward
    # by app/services/budgets.py
    budget_line_id: Mapped[str | None] = mapped_column(ForeignKey("budget_lines.id"), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    claim: Mapped[ExpenseClaim] = relationship(back_populates="items")
    project: Mapped[Project | None] = relationship()
    vendor: Mapped[Vendor | None] = relationship()
    attachment: Mapped[Attachment | None] = relationship()


class PurchaseRequest(TenantRecord, SoftDeleteAttributionMixin, CustomFieldsJsonbMixin, Base):
    __tablename__ = "purchase_requests"

    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    # the cost centre this document books against (budgets phase 3): the one
    # its writer names; the server infers none
    cost_center_id: Mapped[str | None] = mapped_column(ForeignKey("cost_centers.id"), nullable=True, index=True)
    # the project the purchase is for, as its writer names it (project
    # management phase 2); bought cost reaches the project through it
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    request_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    needed_by: Mapped[date | None] = mapped_column(Date, nullable=True)
    # target vendor is an intention, header-level and optional; the free-text
    # snapshot stands alone when master data has no match
    vendor_id: Mapped[str | None] = mapped_column(ForeignKey("vendors.id"), nullable=True, index=True)
    vendor_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    status: Mapped[str] = mapped_column(String(20), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship()
    vendor: Mapped[Vendor | None] = relationship()
    items: Mapped[list["PurchaseRequestItem"]] = relationship(back_populates="request")


class PurchaseRequestItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    __tablename__ = "purchase_request_items"

    request_id: Mapped[str] = mapped_column(ForeignKey("purchase_requests.id"), index=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id"), nullable=True, index=True)
    # sku refines the product to transaction granularity; null is a legal
    # fact — either the tenant's products ARE skus, or the variant (size assortment
    # etc.) is genuinely undecided at requisition time
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    # Procure-to-order (zero-inventory): the sales order line this purchase
    # line exists to fulfil (OFBiz OrderItemAssoc, collapsed to the one
    # direction that matters here). It lives on THIS side because the sales
    # order is already confirmed — and therefore locked — by the time
    # procurement files the request; several purchase lines may point at one
    # sales line (split across vendors or deliveries). Null = stock purchase.
    sales_order_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_order_items.id"), nullable=True, index=True
    )
    product_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    spec: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(12, 2))
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # pricing is optional by design: an unpriced requisition is a normal
    # fact (requesting a price happens later in the flow), never an error
    unit_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True, index=True)
    # the budget line this spend is sent to when no collection rule reaches it
    # (plan docs/plans/budgets-2026-10-27.md, B6); checked and copied forward
    # by app/services/budgets.py
    budget_line_id: Mapped[str | None] = mapped_column(ForeignKey("budget_lines.id"), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    request: Mapped[PurchaseRequest] = relationship(back_populates="items")
    product: Mapped[Product | None] = relationship()
    sku: Mapped[ProductSku | None] = relationship()
    attachment: Mapped[Attachment | None] = relationship()


class SalesQuotation(TenantRecord, SoftDeleteAttributionMixin, CustomFieldsJsonbMixin, Base):
    """Outbound price quotation sent to a customer. Sent quotations are
    immutable facts — renegotiation creates a new revision row sharing the
    quote_number (append-only, like workflow definition versions)."""

    __tablename__ = "sales_quotations"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "quote_number", "revision_no",
            name="sales_quotations_number_rev_uk",
        ),
    )

    # server-allocated when the agent doesn't bring a tenant convention
    quote_number: Mapped[str] = mapped_column(String(64))
    revision_no: Mapped[int] = mapped_column(Integer, default=1)
    revision_of_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_quotations.id"), nullable=True, index=True
    )
    # the deal this quotation prices, when there is one — set by the quote
    # bridge or named on create; "what did this opportunity produce" is a filter
    opportunity_id: Mapped[str | None] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    # the owning sales rep; lifecycle actions are bound to this employee
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    customer_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # per-quote buyer contact — may differ from the customer master default
    contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    contact_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    quote_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    payment_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    # the negotiated document total (e.g. a rounding adjustment); null means the line
    # sum is the total — /detail reports both facts, agents judge the gap
    total_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee] = relationship()
    customer: Mapped[Customer | None] = relationship()
    project: Mapped[Project | None] = relationship()
    revision_of: Mapped["SalesQuotation | None"] = relationship(remote_side="SalesQuotation.id")
    items: Mapped[list["SalesQuotationItem"]] = relationship(back_populates="quotation")


class SalesQuotationItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    __tablename__ = "sales_quotation_items"

    quotation_id: Mapped[str] = mapped_column(ForeignKey("sales_quotations.id"), index=True)
    # line order is a fact of the customer-facing document (unlike internal
    # requisitions), so it is explicit rather than insertion-order
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id"), nullable=True, index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    product_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    spec: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(12, 2))
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # catalog price captured at quoting time; the discount is derivable from
    # these two facts — the rate itself is deliberately not stored, policy
    # judgment belongs to the approval-flow agent
    list_price_snapshot: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    # goods at 13% / services at 6% mixed quoting: the per-line rate is an independent fact
    tax_rate: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    # keeps zero-priced giveaway lines from reading as 100% discounts
    is_gift: Mapped[bool] = mapped_column(Boolean, default=False)
    # in stock / two weeks / 30 days — free text, the agent interprets
    lead_time: Mapped[str | None] = mapped_column(String(100), nullable=True)
    attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    quotation: Mapped[SalesQuotation] = relationship(back_populates="items")
    product: Mapped[Product | None] = relationship()
    sku: Mapped[ProductSku | None] = relationship()
    attachment: Mapped[Attachment | None] = relationship()


class PurchaseOrder(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """The commitment to a VENDOR — what the purchase request (internal
    demand + approval) becomes once procurement actually orders. Split from
    SalesOrder on purpose where OFBiz shares one OrderHeader: the counterparty
    (vendor, required — a PO to nobody is not a document), the direction
    (receiving, not shipping) and the closure (goods into the inventory
    ledger, not a customer sign-off) all differ, and merging them costs both
    sides their clarity."""

    __tablename__ = "purchase_orders"
    __table_args__ = (
        UniqueConstraint("tenant_id", "po_number", name="purchase_orders_po_number_uk"),
        CheckConstraint(
            "order_kind = 'return' OR original_order_id IS NULL",
            name="purchase_orders_original_only_on_returns_check",
        ),
        # listed by tenant + status, newest first (migration 0096)
        Index("purchase_orders_tenant_status_idx", "tenant_id", "status", text("created_at DESC")),
    )

    po_number: Mapped[str] = mapped_column(String(64))
    # the purchase (or OEM) contract this order executes, when there is one
    contract_id: Mapped[str | None] = mapped_column(
        ForeignKey("contracts.id"), nullable=True, index=True
    )
    # 'order' or 'return' — a return to the vendor lives in this same table
    # (the user-facing decision: returns and orders share one table), splitting only the KIND.
    # The kind picks the row's state machine ('purchase_order' vs
    # 'purchase_return'); everything else — lines, numbering uniqueness,
    # provenance links — is shared. Identity, never editable after create.
    order_kind: Mapped[str] = mapped_column(String(20), default="order")
    # the order this return reverses. One order, many returns: many rows
    # point here. Nullable because reality outruns paperwork (goods come back
    # before anyone finds the PO) — but a return SHOULD name its original,
    # and the API refuses an original that is itself a return.
    original_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=True, index=True
    )
    # the counterparty is the point of the document — required, unlike the
    # sales side's optional customer
    vendor_id: Mapped[str] = mapped_column(ForeignKey("vendors.id"), index=True)
    vendor_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # the procurement officer who placed it (nullable for unassigned/imported POs)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    # the cost centre this document books against (budgets phase 3): the one
    # its writer names; the server infers none
    cost_center_id: Mapped[str | None] = mapped_column(ForeignKey("cost_centers.id"), nullable=True, index=True)
    # the project the order is for; named by its writer, never taken from
    # the purchase request
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contract_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    order_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    promised_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    payment_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Charged to OUR standing account at this vendor: the order occupies the
    # account's available credit from the moment it is charged, so the same
    # prepayment cannot back two orders during the wait for delivery. The
    # occupation math and its guards live in `app/api/common.py`.
    billing_account_id: Mapped[str | None] = mapped_column(
        ForeignKey("billing_accounts.id"), nullable=True, index=True
    )
    # the agreed document total; the line sum plus adjustments should equal it
    total_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="draft")
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    vendor: Mapped[Vendor] = relationship()
    employee: Mapped[Employee | None] = relationship()
    items: Mapped[list["PurchaseOrderItem"]] = relationship(back_populates="po")


class PurchaseOrderItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One ordered line. received_quantity is a running fact stamped by the
    receive endpoint (the same call that appends the inventory ledger when a
    facility is given); partial receiving is simply received < ordered while
    the PO sits in confirmed."""

    __tablename__ = "purchase_order_items"

    po_id: Mapped[str] = mapped_column(ForeignKey("purchase_orders.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id"), nullable=True, index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    product_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    spec: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(14, 4))
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    tax_rate: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    promised_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # procure-to-order, one hop up the chain: the approved request line this PO line
    # orders. Sales traceability runs transitively —
    # SalesOrderItem ← PurchaseRequestItem ← here.
    purchase_request_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_request_items.id"), nullable=True, index=True
    )
    received_quantity: Mapped[float] = mapped_column(Numeric(14, 4), default=0)
    attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True, index=True)
    # the budget line this spend is sent to when no collection rule reaches it
    # (plan docs/plans/budgets-2026-10-27.md, B6); checked and copied forward
    # by app/services/budgets.py
    budget_line_id: Mapped[str | None] = mapped_column(ForeignKey("budget_lines.id"), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    po: Mapped[PurchaseOrder] = relationship(back_populates="items")
    product: Mapped[Product | None] = relationship()
    sku: Mapped[ProductSku | None] = relationship()
    request_item: Mapped[PurchaseRequestItem | None] = relationship()


class PurchaseOrderAdjustment(TenantRecord, SoftDeleteMixin, MetadataJsonbMixin, Base):
    """The PO twin of the sales-side adjustments: signed amounts beside the
    line math (freight/tax/discount/rounding adjustment), optionally pinned to one line. Same
    vocabulary family as the sales documents — an adjustment type is not a
    direction-specific idea."""

    __tablename__ = "purchase_order_adjustments"

    po_id: Mapped[str] = mapped_column(ForeignKey("purchase_orders.id"), index=True)
    po_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_order_items.id"), nullable=True, index=True
    )
    adjustment_type: Mapped[str] = mapped_column(String(30))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    source_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)

    po: Mapped[PurchaseOrder] = relationship()
    item: Mapped[PurchaseOrderItem | None] = relationship()


class SalesOrder(TenantRecord, SoftDeleteAttributionMixin, CustomFieldsJsonbMixin, Base):
    """Fulfilment of a won quotation: the customer's committed purchase,
    tracked from internal confirmation through shipping to sign-off.
    Field design informed by OFBiz OrderHeader/OrderItemShipGroup, reduced
    to the agent-native single-shipment shape: one logistics leg on the
    header, promised dates per line, money as two facts (list snapshot +
    agreed price), no adjustment/payment machinery — those judgments live
    in agents and workflow definitions."""

    __tablename__ = "sales_orders"
    __table_args__ = (
        UniqueConstraint("tenant_id", "order_no", name="sales_orders_order_no_uk"),
        CheckConstraint(
            "order_kind = 'return' OR original_order_id IS NULL",
            name="sales_orders_original_only_on_returns_check",
        ),
        CheckConstraint(
            "order_kind = 'order' OR supersedes_order_id IS NULL",
            name="sales_orders_supersedes_only_on_orders_check",
        ),
    )

    # server-allocated when the agent doesn't bring a tenant convention
    order_no: Mapped[str] = mapped_column(String(64))
    # 'order' or 'return' — a customer return lives in this same table (the
    # user-facing decision: returns and orders share one table), splitting only the KIND. The
    # kind picks the row's state machine ('sales_order' vs 'sales_return' —
    # an e-commerce return runs requested→dispatched→received→inspection and stocking→refund, which is not an
    # order's life); everything else — lines as the goods coming back, the
    # number series' uniqueness, external links — is shared. Identity, never
    # editable after create.
    order_kind: Mapped[str] = mapped_column(String(20), default="order")
    # the order this return reverses. One order, many returns: many rows
    # point here — that IS the multiple returns requirement. Nullable because reality
    # outruns paperwork (the parcel arrives before anyone matches it); the
    # API refuses an original that is itself a return.
    original_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_orders.id"), nullable=True, index=True
    )
    # orders only: the order this one replaces. A confirmed order the
    # warehouse cannot ship as written is past its editable states; the
    # answer is a fresh draft copied from it (`/revise`) that names its source
    # here, while the source moves to cancelled in the same transaction. The
    # link is a fact the next reader can follow — not a remark.
    supersedes_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_orders.id"), nullable=True, index=True
    )
    # the deal this order closes — inherited from the quotation it fulfils,
    # or named directly; the campaign's "won" money is read through it
    opportunity_id: Mapped[str | None] = mapped_column(
        ForeignKey("opportunities.id"), nullable=True, index=True
    )
    # the won quotation this order fulfils — FK + snapshot, like every other
    # master-data reference; free-standing orders (no quote) are legal facts
    quotation_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_quotations.id"), nullable=True, index=True
    )
    source_quote_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # the owning salesperson (nullable for unassigned/POS/imported orders)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    # the source-specific member identity (CRM / Weimob / Bojun) at order time;
    # preserved independently of cross-source link changes or revocations
    customer_identity_id: Mapped[str | None] = mapped_column(
        ForeignKey("customer_identities.id"), nullable=True, index=True
    )
    customer_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # the selling front this order came through — a Tmall storefront, the
    # downtown shop. Nullable: an order with no store is a legal fact
    store_id: Mapped[str | None] = mapped_column(
        ForeignKey("stores.id"), nullable=True, index=True
    )
    # the sales contract this order executes, when there is one
    contract_id: Mapped[str | None] = mapped_column(
        ForeignKey("contracts.id"), nullable=True, index=True
    )
    contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # per-order ship-to — may differ from the customer master address
    ship_to_address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    contract_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    order_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # the whole-order delivery promise; per-line promises live on the items
    promised_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    payment_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    delivery_terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Charged to the customer's standing account: the order occupies the
    # account's available credit from the moment it is charged — the window
    # between order and invoice (an e-commerce wait, a toB delivery gap) is
    # exactly where the same balance must not be spendable twice. The
    # occupation math and its guards live in `app/api/common.py`.
    billing_account_id: Mapped[str | None] = mapped_column(
        ForeignKey("billing_accounts.id"), nullable=True, index=True
    )
    # the agreed document total; null means the line sum is the total —
    # /detail reports both facts, agents judge the gap
    total_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    # running sum of direct payment applications against this order (retail POS
    # receipts and returns settled without a separate invoice)
    applied_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # single-shipment logistics facts (OFBiz ship groups reduced to one leg);
    # multi-shipment tenants split orders or use custom fields
    logistics_company: Mapped[str | None] = mapped_column(String(100), nullable=True)
    logistics_tracking_no: Mapped[str | None] = mapped_column(String(100), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    quotation: Mapped[SalesQuotation | None] = relationship()
    employee: Mapped[Employee | None] = relationship()
    customer: Mapped[Customer | None] = relationship()
    project: Mapped[Project | None] = relationship()
    items: Mapped[list["SalesOrderItem"]] = relationship(back_populates="order")
    store: Mapped[Store | None] = relationship()

    @property
    def store_name(self) -> str | None:
        """Denormalized for reads: which front an order came through should
        not cost the agent a second query per row."""
        return self.store.name if self.store is not None else None


class SalesOrderItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    __tablename__ = "sales_order_items"

    order_id: Mapped[str] = mapped_column(ForeignKey("sales_orders.id"), index=True)
    # optional link back to the specific original order line this return line reverses
    original_order_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_order_items.id"), nullable=True, index=True
    )
    # line order is a fact of the customer-facing document, same as quotations
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id"), nullable=True, index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    product_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    spec: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quantity: Mapped[float] = mapped_column(Numeric(14, 4))
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    # catalog price captured at ordering time (OFBiz unitListPrice); the
    # discount is derivable from the two facts, never stored
    list_price_snapshot: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    tax_rate: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    is_gift: Mapped[bool] = mapped_column(Boolean, default=False)
    # per-line delivery promise (OFBiz estimatedDeliveryDate) — a date here,
    # unlike the quotation's free-text lead_time: an order is a commitment
    promised_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    order: Mapped[SalesOrder] = relationship(back_populates="items")
    product: Mapped[Product | None] = relationship()
    sku: Mapped[ProductSku | None] = relationship()
    attachment: Mapped[Attachment | None] = relationship()
    attributions: Mapped[list["SalesOrderItemAttribution"]] = relationship(back_populates="order_item")


class SalesOrderItemAttribution(TenantRecord, SoftDeleteMixin, MetadataJsonbMixin, Base):
    """Per-line staff attribution for retail sales: one sales order line split
    across zero, one, or many employees with explicit share ratios, optional
    explicit share amounts (preserving ERP rounding differences), unattributed
    state, and ranking eligibility."""

    __tablename__ = "sales_order_item_attributions"
    __table_args__ = (
        Index(
            "sales_order_item_attributions_employee_uk",
            "tenant_id", "order_item_id", "employee_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND employee_id IS NOT NULL"),
            sqlite_where=text("deleted_at IS NULL AND employee_id IS NOT NULL"),
        ),
        Index(
            "sales_order_item_attributions_unattributed_uk",
            "tenant_id", "order_item_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND attribution_status = 'unattributed'"),
            sqlite_where=text("deleted_at IS NULL AND attribution_status = 'unattributed'"),
        ),
    )

    order_item_id: Mapped[str] = mapped_column(ForeignKey("sales_order_items.id"), index=True)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    # 'attributed' (requires employee_id) or 'unattributed' (requires employee_id IS NULL)
    attribution_status: Mapped[str] = mapped_column(String(20), default="attributed")
    # (0, 1], 6 decimal places to avoid drift on 1/3 or 1/7 splits
    share_ratio: Mapped[float] = mapped_column(Numeric(7, 6))
    # optional explicit ERP share amount (signed on returns); null means derive from item.amount * share_ratio
    share_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    eligible_for_ranking: Mapped[bool] = mapped_column(Boolean, default=True)
    role: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    order_item: Mapped[SalesOrderItem] = relationship(back_populates="attributions")
    employee: Mapped[Employee | None] = relationship()


class SalesQuotationAdjustment(TenantRecord, SoftDeleteMixin, MetadataJsonbMixin, Base):
    """A signed amount that moves a quotation's total beside the line math —
    promotional discounts, tax, shipping, fees, rounding adjustment. Modeled on OFBiz's
    QuoteAdjustment: many per quotation, each optionally pinned to one line
    (quotation_item_id null = a header-level adjustment). The amount is the
    recorded fact; source_percentage says how it was derived when it was a
    rate. Where the header total used to differ from computed_total
    implicitly, adjustments make the difference explicit and auditable."""

    __tablename__ = "sales_quotation_adjustments"

    quotation_id: Mapped[str] = mapped_column(ForeignKey("sales_quotations.id"), index=True)
    quotation_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_quotation_items.id"), nullable=True, index=True
    )
    # discount/promotion/tax/shipping/fee/surcharge/rounding/other
    adjustment_type: Mapped[str] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # signed: negative reduces the total (discount, rounding adjustment), positive adds
    # (tax, shipping, surcharge)
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    source_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)

    quotation: Mapped[SalesQuotation] = relationship()
    item: Mapped[SalesQuotationItem | None] = relationship()


class SalesOrderAdjustment(TenantRecord, SoftDeleteMixin, MetadataJsonbMixin, Base):
    """The order-side twin of SalesQuotationAdjustment (OFBiz's
    OrderAdjustment): signed total adjustments, optionally pinned to one
    order line."""

    __tablename__ = "sales_order_adjustments"
    __table_args__ = (
        # a redemption pays for one live discount
        Index(
            "sales_order_adjustments_redemption_uk",
            "tenant_id", "billing_account_entry_id",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND billing_account_entry_id IS NOT NULL"),
            sqlite_where=text("deleted_at IS NULL AND billing_account_entry_id IS NOT NULL"),
        ),
    )

    order_id: Mapped[str] = mapped_column(ForeignKey("sales_orders.id"), index=True)
    order_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_order_items.id"), nullable=True, index=True
    )
    adjustment_type: Mapped[str] = mapped_column(String(20))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    source_percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    # a `points` discount: the `redeemed` entry on the customer's points
    # account that paid for it (docs/billing-accounts.md). Written and
    # removed only by redeem-points / restore-points and the revision bridge
    billing_account_entry_id: Mapped[str | None] = mapped_column(
        ForeignKey("billing_account_entries.id"), nullable=True, index=True
    )

    order: Mapped[SalesOrder] = relationship()
    item: Mapped[SalesOrderItem | None] = relationship()


class Invoice(TenantRecord, SoftDeleteAttributionMixin, CustomFieldsJsonbMixin, Base):
    """The bill itself, both directions — modeled on OFBiz's `Invoice`, whose
    `invoiceTypeId` likewise carries sales-vs-purchase on ONE entity.

    The orders were split (PurchaseOrder / SalesOrder) because their
    counterparty, direction and closure all differ. An invoice fails that test:
    its closure mechanic is identical on both sides (apply money until nothing
    is outstanding), and a VAT invoice has one physical shape whether we issued
    it or received it. Splitting would duplicate the settlement machinery,
    which is the expensive half.

    `direction` is a plain constrained column rather than a type option because
    every guard in the settlement path branches on it — a vocabulary the tenant
    could extend would leave those guards undecidable.

    Two different numbers live here on purpose: `invoice_no` is this system's
    document number (allocated, always present), `tax_invoice_number` is the
    tax document's own tax-invoice number (absent until the invoice is actually issued or
    the vendor's copy is entered)."""

    __tablename__ = "invoices"
    __table_args__ = (
        UniqueConstraint("tenant_id", "invoice_no", name="invoices_invoice_no_uk"),
        # Counterparty is exactly one side, and the side must agree with the
        # direction. Enforced in the API with a message that names the fix; the
        # constraint is the backstop for imports and direct writes.
        CheckConstraint(
            "(direction = 'sales' and customer_id is not null "
            "and vendor_id is null and payee_employee_id is null) "
            "or (direction = 'purchase' and vendor_id is not null "
            "and customer_id is null and payee_employee_id is null) "
            "or (direction = 'payroll' and payee_employee_id is not null "
            "and customer_id is null and vendor_id is null) "
            "or (direction = 'reimbursement' and payee_employee_id is not null "
            "and customer_id is null and vendor_id is null)",
            name="invoices_direction_counterparty_ck",
        ),

        # duplicate payroll is the expensive mistake in this family, so one payslip per
        # person per period is a database fact rather than an agent's care.
        Index(
            "invoices_payroll_period_uk",
            "tenant_id", "payee_employee_id", "period_start",
            unique=True,
            postgresql_where=text("direction = 'payroll' AND deleted_at IS NULL"),
            sqlite_where=text("direction = 'payroll' AND deleted_at IS NULL"),
        ),
        # listed by tenant + direction + status, newest first (migration 0096)
        Index("invoices_tenant_direction_status_created_idx", "tenant_id", "direction", "status", text("created_at DESC")),
    )

    invoice_no: Mapped[str] = mapped_column(String(64))
    # the contract this invoice bills under, when there is one
    contract_id: Mapped[str | None] = mapped_column(
        ForeignKey("contracts.id"), nullable=True, index=True
    )
    # String(20), not (10): `reimbursement` is 13 characters and the column was
    # sized for the three shorter words that came before it. Postgres refused
    # the insert; SQLite, which the suite runs on, does not enforce VARCHAR
    # length at all — so 1409 green tests said nothing about it and the first
    # report came from production.
    # 'payroll' = a payslip, 'reimbursement' = money owed to an employee who
    # paid for something on the company's behalf.
    #
    # Reimbursement is a fourth direction rather than a purchase invoice
    # against the merchant, because the merchant was never owed anything: the
    # employee already paid them, with their own money. What the company owes
    # is the employee, and an invoice whose counterparty is not the party that
    # gets paid cannot be settled honestly — see the counterparty guard in
    # `SettlementTarget`.
    direction: Mapped[str] = mapped_column(String(20), index=True)
    # `credit_note` or `debit_note` corrects `original_invoice_id`, the way a
    # return is an order of another kind. A credit note's lines keep their
    # sign (negative for what is given back), so every sum that nets invoice
    # lines nets notes too; the kind is what settlement and the ceilings read.
    invoice_kind: Mapped[str] = mapped_column(String(20), default="invoice")
    original_invoice_id: Mapped[str | None] = mapped_column(
        ForeignKey("invoices.id"), nullable=True, index=True
    )
    # special VAT invoice / ordinary invoice / electronic invoice / pro forma invoice / receipt — tenant vocabulary
    invoice_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # the person who owns the document, as in every other family
    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    # the cost centre this document books against (budgets phase 3): the one
    # its writer names; the server infers none
    cost_center_id: Mapped[str | None] = mapped_column(ForeignKey("cost_centers.id"), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    vendor_id: Mapped[str | None] = mapped_column(ForeignKey("vendors.id"), nullable=True, index=True)
    # payslip (direction='payroll'): the person being paid. Distinct from
    # employee_id above, which is whoever ran payroll.
    payee_employee_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.id"), nullable=True, index=True
    )
    counterparty_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    # the pay period a payslip covers; required on payroll, meaningless
    # elsewhere. Real columns rather than custom_fields because the
    # one-per-person-per-period index has to be able to read them.
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    invoice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    # what aging is measured against; null = no agreed term, never overdue
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    # the agreed document total; null means the line sum is the total — the
    # same contract quotations and orders use, and /detail reports both facts
    total_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    tax_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    # running sum of this invoice's payment applications — outstanding is
    # derived from it, never stored, because a partly-settled invoice is not a
    # state (same stance as "partial receiving is not a state")
    applied_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    tax_invoice_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    tax_invoice_number: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    # full structured extraction / verification result for a received invoice; the typed
    # columns above are the queryable subset (as on expense items)
    extracted_fields_jsonb: Mapped[dict] = mapped_column("extracted_fields_jsonb", JsonType, default=dict)
    attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True, index=True)
    # the order being billed — the anchor of the three-way match
    sales_order_id: Mapped[str | None] = mapped_column(ForeignKey("sales_orders.id"), nullable=True, index=True)
    purchase_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_orders.id"), nullable=True, index=True
    )
    # OFBiz's Invoice.billingAccountId — this invoice is charged to a standing
    # account rather than billed for payment on its own. Drawing the account
    # down is an explicit entry, not a side effect of issuing the invoice.
    billing_account_id: Mapped[str | None] = mapped_column(
        ForeignKey("billing_accounts.id"), nullable=True, index=True
    )
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    # the approved expense claim this reimbursement invoice was raised from.
    # Not unique: a claim may be billed in instalments — some lines now, the
    # disputed ones after they are settled — exactly as a purchase order is
    # billed by several supplier invoices. What stops the same LINE being
    # billed twice is `InvoiceItem.expense_item_id`, one level down, which is
    # also what makes "what on this claim is still unbilled" answerable.
    expense_claim_id: Mapped[str | None] = mapped_column(
        ForeignKey("expense_claims.id"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    issued_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee | None] = relationship(foreign_keys=[employee_id])
    payee_employee: Mapped[Employee | None] = relationship(foreign_keys=[payee_employee_id])
    customer: Mapped[Customer | None] = relationship()
    vendor: Mapped[Vendor | None] = relationship()
    project: Mapped[Project | None] = relationship()
    attachment: Mapped[Attachment | None] = relationship()
    items: Mapped[list["InvoiceItem"]] = relationship(back_populates="invoice")


class InvoiceItem(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """One billed line (OFBiz `InvoiceItem`). `invoice_item_type` is what lets
    this family skip an adjustments table entirely: freight/discount/tax/rounding adjustment are line
    types here, exactly as OFBiz models them with `invoiceItemTypeId`, so the
    quotation/order pattern of a separate adjustment row buys nothing.

    Quantity and price are both optional — a pure charge line (freight 300) has
    neither, and refusing it would be refusing a normal invoice.

    The order-item links are OFBiz's `OrderItemBilling` collapsed into explicit
    FKs, matching how `PurchaseOrderItem.purchase_request_item_id` records its
    own document chain. They are what makes billed quantity answerable per order
    line, and therefore what makes the three-way match possible."""

    __tablename__ = "invoice_items"
    __table_args__ = (
        # One expense line is billed once. This is what replaced the
        # one-invoice-per-claim rule: a claim may be billed in instalments, but
        # a LINE billed twice is the employee reimbursed twice for one taxi,
        # and it is the retry — the same call arriving again after a timeout —
        # that would do it.
        Index(
            "invoice_items_expense_item_uk",
            "tenant_id", "expense_item_id",
            unique=True,
            postgresql_where=text("expense_item_id IS NOT NULL AND deleted_at IS NULL"),
            sqlite_where=text("expense_item_id IS NOT NULL AND deleted_at IS NULL"),
        ),
    )

    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    line_no: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # on a note: the original invoice's line this one corrects
    original_invoice_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("invoice_items.id"), nullable=True, index=True
    )
    # goods / service / shipping / discount / tax / rounding / other
    invoice_item_type: Mapped[str] = mapped_column(String(30), default="goods")
    product_id: Mapped[str | None] = mapped_column(ForeignKey("products.id"), nullable=True, index=True)
    sku_id: Mapped[str | None] = mapped_column(ForeignKey("product_skus.id"), nullable=True, index=True)
    product_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    spec: Mapped[str | None] = mapped_column(String(200), nullable=True)
    quantity: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    unit_price: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    tax_rate: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    tax_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    # The expense line this invoice line bills — the same shape as the order
    # links below, and the reason a claim can carry several invoices without
    # any line being paid twice. `OrderItemBilling` for reimbursements.
    expense_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("expense_items.id"), nullable=True, index=True
    )
    sales_order_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_order_items.id"), nullable=True, index=True
    )
    purchase_order_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("purchase_order_items.id"), nullable=True, index=True
    )
    # a payslip's salary line names the pay_histories row it was computed from,
    # which is what keeps an issued payslip explainable a year later
    pay_history_id: Mapped[str | None] = mapped_column(
        ForeignKey("pay_histories.id"), nullable=True, index=True
    )
    # the budget line this spend is sent to when no collection rule reaches it
    # (plan docs/plans/budgets-2026-10-27.md, B6); checked and copied forward
    # by app/services/budgets.py
    budget_line_id: Mapped[str | None] = mapped_column(ForeignKey("budget_lines.id"), nullable=True, index=True)
    # a `points` discount line: the `redeemed` entry that paid for it — the
    # order's points discount, billed; billing it moves no points
    billing_account_entry_id: Mapped[str | None] = mapped_column(
        ForeignKey("billing_account_entries.id"), nullable=True, index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    invoice: Mapped[Invoice] = relationship(back_populates="items")
    product: Mapped[Product | None] = relationship()
    sku: Mapped[ProductSku | None] = relationship()


class Payment(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """Money that moved (OFBiz `Payment`, whose `paymentTypeId` carries the
    direction the same way).

    An outbound payment is the single most-approved document in a Chinese SMB,
    so this family keeps the full approval half of the lifecycle. An inbound
    receipt has nothing to approve — the money already arrived — and is simply
    created in the terminal state, which every builtin allows.

    `counterparty_account` is here for one reason: the standing check against
    payment-instruction fraud is comparing the account a payment is about to go to against the
    account on the vendor's master record. Storing it makes that check auditable
    afterwards rather than only conversational."""

    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "payment_no", name="payments_payment_no_uk"),
        CheckConstraint("amount > 0", name="payments_amount_positive_ck"),
        # at most one counterparty — 0 is allowed for anonymous retail receipts
        # and refunds; naming two parties cannot be reconciled against either
        CheckConstraint(
            "(case when customer_id is null then 0 else 1 end) "
            "+ (case when vendor_id is null then 0 else 1 end) "
            "+ (case when payee_employee_id is null then 0 else 1 end) <= 1",
            name="payments_single_counterparty_ck",
        ),
        # listed by tenant + direction + status, newest first (migration 0096)
        Index("payments_tenant_direction_status_created_idx", "tenant_id", "direction", "status", text("created_at DESC")),
    )

    payment_no: Mapped[str] = mapped_column(String(64))
    # the contract this payment settles or prepays (a deposit), when any
    contract_id: Mapped[str | None] = mapped_column(
        ForeignKey("contracts.id"), nullable=True, index=True
    )
    # 'inbound' = receipt, 'outbound' = payment
    direction: Mapped[str] = mapped_column(String(10), index=True)
    # bank transfer / cash / cheque / bank acceptance draft / commercial acceptance draft / WeChat / Alipay — tenant vocabulary
    payment_method: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # the cashier who owns the document (nullable for automated/POS payments)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    vendor_id: Mapped[str | None] = mapped_column(ForeignKey("vendors.id"), nullable=True, index=True)
    # reimbursement payout: the counterparty is one of our own people, not a master-data party
    payee_employee_id: Mapped[str | None] = mapped_column(
        ForeignKey("employees.id"), nullable=True, index=True
    )
    counterparty_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    payment_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    # running sum of this payment's applications; amount - applied_amount is
    # advance receipt/advance payment — the unallocated balance IS the advance, so no separate
    # billing-account entity is needed
    applied_amount: Mapped[float] = mapped_column(Numeric(12, 2), default=0)
    bank_account: Mapped[str | None] = mapped_column(String(200), nullable=True)
    counterparty_account: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reference_no: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    employee: Mapped[Employee | None] = relationship(foreign_keys=[employee_id])
    payee_employee: Mapped[Employee | None] = relationship(foreign_keys=[payee_employee_id])
    customer: Mapped[Customer | None] = relationship()
    vendor: Mapped[Vendor | None] = relationship()
    attachment: Mapped[Attachment | None] = relationship()


class PayHistory(TenantRecord, CustomFieldsJsonbMixin, Base):
    """One effective-dated term of an employee's compensation — OFBiz's
    `PayHistory`, widened from the salary alone to every term that is a fact
    about THIS PERSON: the base salary, but also their commission rate, their
    bonus arrangement, their allowances.

    The dividing line is whether the sentence changes when you change the
    person. "a thirteenth-month salary in January" is company policy and belongs in a workflow
    definition; "Zhang San gets 3% of collections" is a term of Zhang San's employment and
    belongs here. National policy — social-insurance and housing-fund rates and the like — belongs in
    neither: it is public knowledge the agent already has, and what it produced
    is recorded on the payslip line itself.

    Terms live here rather than in a tenant-defined business object for a
    reason that is easy to miss: business-object reads are not gated, and
    somebody's commission rate is as confidential as their salary. Everything in
    this table sits behind `payroll.read`.

    The point of the entity is the history. A raise does not overwrite a number:
    it closes the current row for that COMPONENT and opens a new one, in one
    call, because as two calls they eventually drift. What someone was paid last
    March therefore stays answerable, which is what a payslip issued last March
    needs in order to stay explainable.

    Rows a payslip has cited cannot be edited — the payslip's line names the row
    it came from, and a record that moved under an issued document is worse than
    no record."""

    __tablename__ = "pay_histories"
    __table_args__ = (
        CheckConstraint("amount is null or amount >= 0", name="pay_histories_amount_ck"),
        CheckConstraint("rate is null or rate >= 0", name="pay_histories_rate_ck"),
        # a term that states nothing is not a term
        CheckConstraint(
            "amount is not null or rate is not null or formula is not null",
            name="pay_histories_states_something_ck",
        ),
        # a proportion with nothing to apply it to is unusable
        CheckConstraint("rate is null or basis is not null", name="pay_histories_rate_basis_ck"),
        CheckConstraint(
            "effective_thru is null or effective_thru >= effective_from",
            name="pay_histories_period_ck",
        ),
        Index(
            "pay_histories_employee_from_idx",
            "tenant_id", "employee_id", "component", "effective_from",
        ),
        # one row per employee per component per start date — salary and
        # commission legitimately start on the same day. Overlapping RANGES are
        # checked in the API and by the integrity audit, which an index cannot
        # express.
        Index(
            "pay_histories_employee_from_uk",
            "tenant_id", "employee_id", "component", "effective_from",
            unique=True,
        ),
    )

    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    # base_salary / commission / bonus / allowance / … — tenant vocabulary
    component: Mapped[str] = mapped_column(String(30), default="base_salary", index=True)
    effective_from: Mapped[date] = mapped_column(Date)
    # null = still in force; a new row for the same component closes it
    effective_thru: Mapped[date | None] = mapped_column(Date, nullable=True)
    # a scalar term: 12000 per month, an 800 monthly allowance
    amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    # a proportional term: 0.03. Meaningless without `basis`.
    rate: Mapped[float | None] = mapped_column(Numeric(9, 6), nullable=True)
    # what the rate applies TO, in the tenant's own words — collections / gross profit / signed contract value
    basis: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # the whole arrangement in words when neither shape fits (tiered commission, performance multiplier).
    # Text for the AGENT to read; the server never parses it, exactly as it
    # never parses a workflow definition.
    formula: Mapped[str | None] = mapped_column(Text, nullable=True)
    # month / hour / day / year — what a scalar amount is per
    period_type: Mapped[str] = mapped_column(String(20), default="month")
    currency: Mapped[str] = mapped_column(String(3), default="CNY")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    employee: Mapped[Employee] = relationship()


class BillingAccount(TenantRecord, SoftDeleteMixin, CustomFieldsJsonbMixin, Base):
    """A party's standing account with us — OFBiz's `BillingAccount`, widened
    past money.

    OFBiz models one thing here: a customer's credit/house account, with
    `accountLimit` as the credit ceiling and the balance derived from the
    invoices charged to it. That shape generalizes exactly: an account is a
    balance in some unit, with a floor, owned by one party. Loyalty points,
    stored value and coupon quotas are the same object with a different unit —
    which is why `unit_type` sits beside the money case rather than in a second
    table.

    `unit_type` is a constrained column and NOT a type option, for the same
    reason `Invoice.direction` is: every guard in the settlement path branches
    on it, and applying money to a points account must be unrepresentable.

    `status` is a small fixed vocabulary that the server DOES gate writes on.
    That is not a contradiction of "state names belong to the tenant" — that
    rule is about documents with tenant-editable machines. An account is master
    data, like a vendor's active/archived, and refusing new movement is the
    entire point of freezing one.

    An unapplied payment and a billing account are different things and both
    exist on purpose: the first is a specific sum in transit, the second is a
    standing account with a limit and a policy. Money moves from the first into
    the second by being applied to it."""

    __tablename__ = "billing_accounts"
    __table_args__ = (
        UniqueConstraint("tenant_id", "account_code", name="billing_accounts_code_uk"),
        CheckConstraint("credit_limit >= 0", name="billing_accounts_credit_limit_ck"),
        # exactly one owner, as on payments: an account belonging to nobody
        # cannot be reconciled, and one belonging to two parties cannot either
        CheckConstraint(
            "(case when customer_id is null then 0 else 1 end) "
            "+ (case when vendor_id is null then 0 else 1 end) "
            "+ (case when employee_id is null then 0 else 1 end) = 1",
            name="billing_accounts_single_owner_ck",
        ),
        CheckConstraint("unit_type in ('currency', 'points')", name="billing_accounts_unit_type_ck"),
    )

    account_code: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(200))
    # 'currency' = money (stored value/credit balance), 'points' = points/voucher value and anything else counted
    unit_type: Mapped[str] = mapped_column(String(10), index=True)
    # a currency code when unit_type is 'currency'; a tenant vocabulary entry
    # (billing_account_unit) when it is 'points'
    unit: Mapped[str] = mapped_column(String(30))
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    vendor_id: Mapped[str | None] = mapped_column(ForeignKey("vendors.id"), nullable=True, index=True)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    owner_name_snapshot: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # how far the balance may go NEGATIVE — the credit line. 0 (the default)
    # means no overdraft, which is what a points account wants.
    credit_limit: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    # running sum of this account's entries; the entries are the truth
    balance: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    valid_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    # the card/account number this account had in whatever system it came from
    external_account_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_report_text: Mapped[str | None] = mapped_column(Text, nullable=True)

    customer: Mapped[Customer | None] = relationship()
    vendor: Mapped[Vendor | None] = relationship()
    employee: Mapped[Employee | None] = relationship()

    @property
    def available_amount(self) -> float:
        """What may still be spent: the balance plus whatever credit remains."""
        return float(self.balance or 0) + float(self.credit_limit or 0)


class BillingAccountEntry(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """One movement on an account — the append-only ledger its balance is a sum
    of, exactly as `InventoryItemDetail` is for stock.

    Rows are immutable: no update, no delete, and a mistake is corrected by a
    counter-entry.

    Provenance uses the generic `(entity_type, entity_id)` pair, deliberately
    UNLIKE `PaymentApplication`'s explicit foreign keys. The difference is what
    the reference means: a payment application names the document it settles —
    a closed set, and money correctness depends on it — while an entry names
    whatever caused it, which is open-ended (a payment application, an invoice,
    an order, a birthday grant, a manual adjustment, or another entry when this
    one expires it).

    `expires_at` only means anything on a points account. Expiry itself is not
    automatic: a flow agent writes a negative `expired` entry pointing at the
    earn entry it expires, which is what makes the sweep idempotent and keeps
    the FIFO question — whose answer is tenant policy — out of the server."""

    __tablename__ = "billing_account_entries"
    __table_args__ = (
        # the key names a CALL; the ordinal is this row's place in it, so a
        # multi-line grant does not collide with itself
        Index(
            "billing_account_entries_idempotency_uk",
            "tenant_id", "billing_account_id", "idempotency_key", "idempotency_seq",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
            sqlite_where=text("idempotency_key IS NOT NULL"),
        ),
        Index("billing_account_entries_source_idx", "tenant_id", "entity_type", "entity_id"),
        Index("billing_account_entries_expiry_idx", "tenant_id", "billing_account_id", "expires_at"),
    )

    billing_account_id: Mapped[str] = mapped_column(ForeignKey("billing_accounts.id"), index=True)
    # signed: positive adds, negative spends or reverses
    amount: Mapped[float] = mapped_column(Numeric(14, 2))
    # deposit / charge / refund / earned / redeemed / expired / adjustment /
    # transfer / initial / import_initial / other — tenant vocabulary
    reason: Mapped[str] = mapped_column(String(30), index=True)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    entity_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    entity_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True, index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    idempotency_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # this row's position in the call the key names — see the index above
    idempotency_seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    account: Mapped[BillingAccount] = relationship()


class PaymentApplication(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """Settlement application: one act of settling part of a payment against one document —
    OFBiz's `PaymentApplication`, including its ability to point at another
    payment (netting a refund against a receipt).

    Rows are immutable: there is no update or delete, and a mistake is
    corrected by a counter-entry with a negative `amount_applied`. This is the
    same contract `InventoryItemDetail` keeps, for the same reason — a ledger
    that can be edited afterwards cannot be reconciled against anything.

    The target keeps OFBiz's parallel
    invoiceId/billingAccountId/toPaymentId columns rather than this codebase's
    generic `(entity_type, entity_id)` pair: that pair records open-ended ledger
    PROVENANCE (as in `InventoryItemDetail`), while a settlement is a closed
    document chain whose correctness is money — see the column comments below.

    `idempotency_key` exists because this is a money-writing endpoint and agents
    retry: a repeat with the same key returns what was recorded instead of
    applying twice."""

    __tablename__ = "payment_applications"
    __table_args__ = (
        # The key identifies a CALL, which may carry many lines, so the row's
        # position within it is part of the uniqueness. Without the ordinal a
        # multi-line call collides with itself on the second row.
        Index(
            "payment_applications_idempotency_uk",
            "tenant_id", "payment_id", "idempotency_key", "idempotency_seq",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
            sqlite_where=text("idempotency_key IS NOT NULL"),
        ),
        # Exactly one target. A row settling nothing is money that vanished; a
        # row settling two documents cannot be reconciled against either.
        CheckConstraint(
            "(case when invoice_id is null then 0 else 1 end) "
            "+ (case when expense_claim_id is null then 0 else 1 end) "
            "+ (case when billing_account_id is null then 0 else 1 end) "
            "+ (case when to_payment_id is null then 0 else 1 end) "
            "+ (case when sales_order_id is null then 0 else 1 end) = 1",
            name="payment_applications_single_target_ck",
        ),
        # An invoice line only means something inside its invoice.
        CheckConstraint(
            "invoice_item_id is null or invoice_id is not null",
            name="payment_applications_item_needs_invoice_ck",
        ),
    )

    payment_id: Mapped[str] = mapped_column(ForeignKey("payments.id"), index=True)
    # The target, as OFBiz's PaymentApplication names it: one nullable column
    # per kind, exactly one set. This family gets real foreign keys rather than
    # the generic (entity_type, entity_id) pair used for ledger provenance
    # elsewhere, because a settlement IS a document chain — the same reason
    # PurchaseOrderItem.purchase_request_item_id is an explicit FK — and
    # because money rows are worth database-level referential integrity: a bare
    # uuid can point at a document that does not exist, and only the API would
    # ever notice.
    invoice_id: Mapped[str | None] = mapped_column(
        ForeignKey("invoices.id"), nullable=True, index=True
    )
    # Optional refinement (OFBiz invoiceItemSeqId), and usually absent: in
    # practice money arrives against an invoice, not against one of its lines.
    # The amount guards stay at document level either way.
    invoice_item_id: Mapped[str | None] = mapped_column(
        ForeignKey("invoice_items.id"), nullable=True, index=True
    )
    expense_claim_id: Mapped[str | None] = mapped_column(
        ForeignKey("expense_claims.id"), nullable=True, index=True
    )
    # OFBiz's billingAccountId: money paid INTO a standing account (customer deposit) or
    # refunded back out of one. Unlike the other targets this one has no ceiling
    # — a deposit is not a claim — so the settlement guard checks the account's
    # balance floor instead. See SettlementTarget in app/api/billing.py.
    billing_account_id: Mapped[str | None] = mapped_column(
        ForeignKey("billing_accounts.id"), nullable=True, index=True
    )
    # OFBiz's toPaymentId: netting a refund against the receipt that overpaid
    to_payment_id: Mapped[str | None] = mapped_column(
        ForeignKey("payments.id"), nullable=True, index=True
    )
    # Direct settlement against a sales order (or sales return) when no B2B
    # invoice is issued (e.g. retail POS receipts and refunds).
    sales_order_id: Mapped[str | None] = mapped_column(
        ForeignKey("sales_orders.id"), nullable=True, index=True
    )
    # signed: negative is the counter-entry that reverses an earlier application
    amount_applied: Mapped[float] = mapped_column(Numeric(12, 2))
    # Across currencies (plan docs/plans/foreign-currency-2026-11-27.md): what
    # this settles on the target, in the target's currency, and the rate the
    # writer stated — one unit of the payment's currency in the target's.
    # Null when the currencies agree; `amount_applied` stays the payment's.
    target_amount: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    exchange_rate: Mapped[float | None] = mapped_column(Numeric(18, 8), nullable=True)
    exchange_rate_id: Mapped[str | None] = mapped_column(
        ForeignKey("exchange_rates.id"), nullable=True, index=True
    )
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # this row's position in the call the key names — see the index above
    idempotency_seq: Mapped[int | None] = mapped_column(Integer, nullable=True)
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    payment: Mapped[Payment] = relationship(foreign_keys=[payment_id])
    to_payment: Mapped[Payment | None] = relationship(foreign_keys=[to_payment_id])

    # The API speaks one uniform way of naming a target — agents say
    # `applied_to_type: "invoice"` — while storage keeps a column per kind.
    # These two derive that shape from whichever column is set, so the request
    # and response contract is unchanged by how the row is stored.
    @property
    def applied_to_type(self) -> str:
        if self.invoice_id is not None:
            return "invoice"
        if self.expense_claim_id is not None:
            return "expense_claim"
        if self.billing_account_id is not None:
            return "billing_account"
        if self.sales_order_id is not None:
            return "sales_order"
        return "payment"

    @property
    def applied_to_id(self) -> str | None:
        return (
            self.invoice_id
            or self.expense_claim_id
            or self.billing_account_id
            or self.sales_order_id
            or self.to_payment_id
        )


class ApprovalRecord(IdMixin, TenantMixin, CreatedAtMixin, MetadataJsonbMixin, Base):
    __tablename__ = "approval_records"
    __table_args__ = (
        # natural key: agent retries of the same action are idempotent
        UniqueConstraint(
            "tenant_id", "entity_type", "entity_id", "round_no", "sequence_no", "action",
            name="approval_records_action_uk",
        ),
        # ONE decision per node. The key above includes `action`, so it made a
        # retry idempotent and left `approved` and `rejected` at the same
        # round/sequence as two perfectly legal rows — a document carrying both
        # decisions from the same seat, with nothing to say which one stands.
        #
        # It is reachable without anyone doing anything odd: the same approver
        # in two agent sessions, one of them working from a queue it listed
        # before the other acted. A Python check alone would be the same
        # check-then-insert those two sessions are already racing on, so the
        # guard is the index and the readable 409 is the courtesy.
        #
        # `commented` stays outside the predicate — an objection that decides
        # nothing may sit beside the decision, and several may.
        Index(
            "approval_records_one_decision_uk",
            "tenant_id", "entity_type", "entity_id", "round_no", "sequence_no",
            unique=True,
            postgresql_where=text(
                "historical_conflict_closed is false and action in ("
                + ", ".join(f"'{value}'" for value in DECIDED_APPROVAL_ACTIONS)
                + ")"
            ),
            sqlite_where=text(
                "historical_conflict_closed is false and action in ("
                + ", ".join(f"'{value}'" for value in DECIDED_APPROVAL_ACTIONS)
                + ")"
            ),
        ),
        # Declared here, not only in the migration. A constraint that lives only
        # in migrations is absent from every test database — `create_all` builds
        # from this file — which is exactly how invoices and payments went
        # release after release being refused by Postgres and accepted by the
        # suite. The same lesson the open-todo index above already learned.
        CheckConstraint(
            "entity_type in ("
            + ", ".join(f"'{value}'" for value in APPROVAL_ENTITY_TYPES)
            + ")",
            name="approval_records_entity_type_chk",
        ),
    )

    entity_type: Mapped[str] = mapped_column(String(50), default="timesheet_header")
    entity_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True)
    round_no: Mapped[int] = mapped_column(default=1)
    sequence_no: Mapped[int] = mapped_column(default=1)
    action: Mapped[str] = mapped_column(String(20))
    # A read-only operator closure for a pre-index contradiction. Both original
    # approval facts stay in the trail; this flag says the *node* has been
    # retired and must not occupy the one-active-decision index. It is not an
    # API input: setting it is a separately approved data-remediation act.
    historical_conflict_closed: Mapped[bool] = mapped_column(Boolean, default=False)
    approver_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    approver_role: Mapped[str | None] = mapped_column(String(100), nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    source: Mapped[str | None] = mapped_column(String(20), nullable=True)
    acted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class ResourceBooking(TenantRecord, MetadataJsonbMixin, Base):
    __tablename__ = "resource_bookings"

    resource_id: Mapped[str] = mapped_column(ForeignKey("resources.id"), index=True)
    booked_by_employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    booking_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    status: Mapped[str] = mapped_column(String(20), default="confirmed")
    source_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cancel_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class AuditLog(TenantMixin, CreatedAtMixin, Base):
    """Append-only audit trail: what happened to which record, by whom.
    Read-only accountability and troubleshooting — deliberately NOT a
    delivery/notification mechanism; agent coordination uses todos and
    state queries."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    action: Mapped[str] = mapped_column(String(100), index=True)
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True)
    actor: Mapped[str | None] = mapped_column(String(100), nullable=True)
    detail_jsonb: Mapped[dict] = mapped_column("detail_jsonb", JsonType, default=dict)


class Todo(TenantRecord, MetadataJsonbMixin, Base):
    __tablename__ = "todos"

    employee_id: Mapped[str] = mapped_column(ForeignKey("employees.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(50))
    entity_id: Mapped[str] = mapped_column(Uuid(as_uuid=False), index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    todo_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    __table_args__ = (
        # One open assignment per person per record: POST /todos checks it in
        # Python, and this is what holds when two flow runs both pass that
        # SELECT. It has guarded Postgres since the baseline migration but was
        # never declared here, so test databases built by `create_all` — and
        # anything reading the model for the truth — went without it. The scope
        # is per-EMPLOYEE, not per record, because parallel sign-off means
        # several people legitimately hold an open todo on one document.
        Index(
            "todos_open_entity_assignee_uk",
            "tenant_id", "employee_id", "entity_type", "entity_id",
            unique=True,
            postgresql_where=text("status = 'open'"),
            sqlite_where=text("status = 'open'"),
        ),
        # …and the same for what a todo may point at, for the same reason.
        CheckConstraint(
            "entity_type in ("
            + ", ".join(f"'{value}'" for value in TODO_ENTITY_TYPES)
            + ")",
            name="todos_entity_type_chk",
        ),
        # The status vocabulary, declared here for the third time and the first
        # one that matters. Postgres has carried
        # `check (status in ('open','completed'))` since the baseline while
        # `schemas.TodoStatus` has said `cancelled` — and because this was not
        # declared, SQLite had no constraint, so the whole suite passed over a
        # value the real database refused. Deleting a document with an open
        # todo was a 500 in production the entire time.
        CheckConstraint(
            "status in (" + ", ".join(f"'{value}'" for value in TODO_STATUSES) + ")",
            name="todos_status_chk",
        ),
    )


class FlowSubscription(TenantRecord, Base):
    """Which entity types ORYH's hosted agent drives for this tenant.

    Enrollment in a service, not a business rule: it records *that* the tenant
    handed one entity type's routing to the platform, never *how* that routing
    goes — the workflow definition still says that, and the driver skill still
    reads it. Per entity type on purpose, so a company can hand over timesheets
    and keep quotations on its own agent.

    `driver_skill` names the skill the run executes. It lives here rather than in
    the runner because otherwise the runner would need a hardcoded
    entity-type → skill table, which is exactly the business knowledge that is
    supposed to stay tenant data — and a tenant-defined object type
    (`warranty_card`) has no skill the platform could have guessed.

    `queue_filter` is the list query that finds unattended records, merged with
    `without_open_todo=true`. It is here for the same reason: "which statuses
    mean in flight" is the tenant's lifecycle talking, and a dispatcher that
    decided it would be interpreting business state.
    """

    __tablename__ = "flow_subscriptions"
    __table_args__ = (
        UniqueConstraint("tenant_id", "entity_type", name="flow_subscriptions_entity_uk"),
    )

    entity_type: Mapped[str] = mapped_column(String(100))
    driver_skill: Mapped[str] = mapped_column(String(150))
    queue_filter: Mapped[dict] = mapped_column("queue_filter_jsonb", JsonType, default=dict)
    # How often the dispatcher looks when nothing has signalled. Time-driven
    # nodes (quotation expiry, an overdue promise) have no change to react to,
    # so this tick is the only thing that ever reaches them.
    cadence_seconds: Mapped[int] = mapped_column(Integer, default=300)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # The hosted principal these runs act as. Deactivating that key stops the
    # work no matter what this row says; the two are meant to be switched
    # together, and the tenant can do either.
    api_key_id: Mapped[str | None] = mapped_column(ForeignKey("api_keys.id"), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(100), nullable=True)

    # Runs that found work and moved nothing, and the resulting stop. These live
    # here rather than in the runner's memory because forgetting them costs
    # money: a queue that will not drain would resume burning a run every
    # cadence after each restart and each deploy. Keeping them in the record
    # layer also means several runner replicas agree on what is parked without
    # talking to each other.
    unmoved_runs: Mapped[int] = mapped_column(Integer, default=0)
    parked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    parked_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


class FlowRun(TenantRecord, Base):
    """One pass of the hosted agent over one entity type's work queue.

    The customer-facing answer to "what has your agent been doing in my
    company" — and the operator's, when a tenant's flow stops moving. Business
    writes stay in the audit trail where they belong; this is the envelope
    around them: when it ran, what it found, what it moved, and why it stopped
    if it did.
    """

    __tablename__ = "flow_runs"

    subscription_id: Mapped[str | None] = mapped_column(
        ForeignKey("flow_subscriptions.id"), nullable=True, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(100))
    # what woke this run: "cadence" (the tick), "signal" (a change), "manual"
    trigger: Mapped[str] = mapped_column(String(20), default="cadence")
    status: Mapped[str] = mapped_column(String(20), default="running")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # queue_size is what the dispatcher saw before spending a run; the gap
    # between it and items_advanced is where a stuck flow shows itself.
    queue_size: Mapped[int | None] = mapped_column(Integer, nullable=True)
    items_advanced: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    detail_jsonb: Mapped[dict] = mapped_column("detail_jsonb", JsonType, default=dict)
    recorded_by: Mapped[str | None] = mapped_column(String(100), nullable=True)


PARTY_CARRIERS = ("opportunity", "contract", "project")


class DocumentParty(TenantRecord, MetadataJsonbMixin, Base):
    """One of the parties to a deal, a contract or a project beyond the one
    the carrier's `customer_id` names (plan 2026-10-14). A referral deal has
    three: the friend who signs with us (the carrier's customer — the
    *contracting* party, never a row here but derived on every read), the bus
    company the system is for (`end_client`), and the friend again as the one
    who brought it (`referrer`, with the split in `terms_jsonb`).

    `party_role` is the workspace's `deal_party_role` vocabulary; `contact_id`
    is the person on that party's side and must belong to it; `terms_jsonb`
    is what was agreed with that party — a commission, a trigger — read by
    agents and never interpreted by the server. The carrier is polymorphic
    like a todo's: the server checks it exists and is readable, and the
    integrity audit checks nothing points at a carrier that is gone."""

    __tablename__ = "document_parties"
    __table_args__ = (
        UniqueConstraint(
            "entity_type", "entity_id", "customer_id", "party_role",
            name="document_parties_role_uk",
        ),
        # the registry (app/core/table_constraints.py) carries the vocabulary;
        # the named CHECK here is what the migration and the snapshot call it
        CheckConstraint(
            "entity_type in ('opportunity', 'contract', 'project')",
            name="document_parties_entity_type_ck",
        ),
        CheckConstraint("party_role <> 'contracting'", name="document_parties_not_contracting_ck"),
        Index("document_parties_carrier_idx", "tenant_id", "entity_type", "entity_id"),
    )

    entity_type: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    party_role: Mapped[str] = mapped_column(String(50))
    contact_id: Mapped[str | None] = mapped_column(ForeignKey("customer_contacts.id"), nullable=True, index=True)
    terms_jsonb: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class CustomerRelation(TenantRecord, MetadataJsonbMixin, Base):
    """A relation between two customers, said from the subject's side:
    `customer_id` *is the* `relation_type` *of* `related_customer_id` — X is
    the `referrer_of` the bus company, A is the `parent_of` B. Read from the
    object's side the type is reversed (`CUSTOMER_RELATION_REVERSE`); a type
    with no reverse reads the same both ways. Dated, because a partner stops
    being one and the past should still say it was."""

    __tablename__ = "customer_relations"
    __table_args__ = (
        # an undated relation is unique too: as a plain UNIQUE the NULL date
        # made every undated copy distinct (review 2026-10-19, F07)
        Index(
            "customer_relations_uk",
            "customer_id", "related_customer_id", "relation_type",
            text("coalesce(effective_from, '0001-01-01')"),
            unique=True,
        ),
        CheckConstraint("customer_id <> related_customer_id", name="customer_relations_two_parties_ck"),
        CheckConstraint(
            "effective_to is null or effective_from is null or effective_to >= effective_from",
            name="customer_relations_period_ck",
        ),
    )

    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    related_customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    relation_type: Mapped[str] = mapped_column(String(50))
    effective_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    remarks: Mapped[str | None] = mapped_column(Text, nullable=True)


class CustomerIdentity(TenantRecord, MetadataJsonbMixin, Base):
    """One source-specific member identity (e.g. CRM, Weimob, Bojun), kept
    independently so external accounts are never destructively overwritten.
    `customer_id` optionally links to the canonical Customer master row."""

    __tablename__ = "customer_identities"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "source", "external_id",
            name="customer_identities_source_ext_uk",
        ),
        Index("customer_identities_tenant_phone_idx", "tenant_id", "phone"),
        Index("customer_identities_tenant_union_idx", "tenant_id", "union_id"),
        Index("customer_identities_tenant_card_idx", "tenant_id", "card_no"),
    )

    # lowercased external system key: 'crm', 'weimob', 'bojun', ...
    source: Mapped[str] = mapped_column(String(50))
    external_id: Mapped[str] = mapped_column(String(128))
    identity_kind: Mapped[str | None] = mapped_column(String(50), nullable=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(50), nullable=True)
    union_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    card_no: Mapped[str | None] = mapped_column(String(64), nullable=True)
    registered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")

    customer: Mapped[Customer | None] = relationship()


class CustomerIdentityLink(TenantRecord, MetadataJsonbMixin, Base):
    """An evidenced, revocable cross-source assertion linking two independent
    CustomerIdentity rows (e.g. a Weimob openid and a Bojun VIP card belonging
    to the same person). Keeping links as explicit edges with evidence and
    lifecycle lets operators revoke mistaken merges without losing history."""

    __tablename__ = "customer_identity_links"
    __table_args__ = (
        Index(
            "customer_identity_links_active_pair_uk",
            "tenant_id", "left_identity_id", "right_identity_id", "link_type",
            unique=True,
            postgresql_where=text("status = 'active'"),
            sqlite_where=text("status = 'active'"),
        ),
    )

    left_identity_id: Mapped[str] = mapped_column(ForeignKey("customer_identities.id"), index=True)
    right_identity_id: Mapped[str] = mapped_column(ForeignKey("customer_identities.id"), index=True)
    link_type: Mapped[str] = mapped_column(String(50), default="same_person")
    # 'active' | 'revoked' | 'expired'
    status: Mapped[str] = mapped_column(String(20), default="active")
    evidence_type: Mapped[str] = mapped_column(String(50))
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3), nullable=True)
    evidence_jsonb: Mapped[dict] = mapped_column("evidence_jsonb", JsonType, default=dict)
    effective_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    effective_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    asserted_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by: Mapped[str | None] = mapped_column(String(100), nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    left_identity: Mapped[CustomerIdentity] = relationship(foreign_keys=[left_identity_id])
    right_identity: Mapped[CustomerIdentity] = relationship(foreign_keys=[right_identity_id])


class InvoiceOffset(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """A credit note applied against an open invoice of the same party — the
    credit settles the debt without money moving. Both invoices'
    `applied_amount` move with it: the invoice's up, the note's down (a
    credit note's running total runs from 0 down to its negative total).
    Immutable, like `PaymentApplication`: a mistake is a counter-row with a
    negative amount."""

    __tablename__ = "invoice_offsets"
    __table_args__ = (
        CheckConstraint("amount <> 0", name="invoice_offsets_amount_chk"),
        CheckConstraint("credit_note_id <> invoice_id", name="invoice_offsets_distinct_chk"),
    )

    credit_note_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id"), index=True)
    amount: Mapped[float] = mapped_column(Numeric(14, 2))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(200), nullable=True)


# --- inside a project (plan docs/plans/project-management-2026-11-15.md) -------


class ProjectTask(TenantRecord, Base):
    """One piece of a project's work, in a tree. A task with sub-tasks is a
    summary: its hours are theirs, summed on read. Dates are what people
    stated — planned, then actual; the server moves none of them, and the
    audit trail keeps every change. Status is the workspace's vocabulary
    (`project_task_status`): nothing on the server reads it."""

    __tablename__ = "project_tasks"
    __table_args__ = (
        Index(
            "project_tasks_code_uk",
            "tenant_id", "project_id", "task_code",
            unique=True,
            postgresql_where=text("task_code IS NOT NULL"),
            sqlite_where=text("task_code IS NOT NULL"),
        ),
    )

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    parent_task_id: Mapped[str | None] = mapped_column(ForeignKey("project_tasks.id"), nullable=True, index=True)
    task_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    assignee_employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    planned_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    planned_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    actual_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    planned_hours: Mapped[float | None] = mapped_column(Numeric(8, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="not_started")
    sort_order: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class ProjectTaskDependency(TenantRecord, Base):
    """One task waits on another — finish-to-start and its three kin, with a
    lag. A stated fact: nothing reschedules when the predecessor slips."""

    __tablename__ = "project_task_dependencies"
    __table_args__ = (
        UniqueConstraint("tenant_id", "predecessor_task_id", "successor_task_id",
                         name="project_task_dependencies_pair_uk"),
    )

    predecessor_task_id: Mapped[str] = mapped_column(ForeignKey("project_tasks.id"), index=True)
    successor_task_id: Mapped[str] = mapped_column(ForeignKey("project_tasks.id"), index=True)
    dependency_type: Mapped[str] = mapped_column(String(10), default="FS")
    lag_days: Mapped[int] = mapped_column(Integer, default=0)


class ProjectMilestone(TenantRecord, Base):
    """A dated point the project commits to. Reached is a fact with a
    confirmer; it raises no invoice — whether to bill is the contract's term
    and the workspace's rule, which the agent acts on."""

    __tablename__ = "project_milestones"

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(200))
    due_date: Mapped[date] = mapped_column(Date)
    reached_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    confirmed_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    evidence_attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True)
    # the clause that pays on it, and the invoice that billed it
    contract_term_id: Mapped[str | None] = mapped_column(ForeignKey("contract_terms.id"), nullable=True, index=True)
    invoice_id: Mapped[str | None] = mapped_column(ForeignKey("invoices.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default="open")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)



class ProjectIssue(TenantRecord, Base):
    """One entry of a project's log: an issue, a risk, a change request, a
    defect. Type, severity and status are the workspace's vocabulary; the
    server holds only that a resolved issue states how it was resolved. What
    to do about it, and when to escalate, is the agent's."""

    __tablename__ = "project_issues"
    __table_args__ = (UniqueConstraint("tenant_id", "issue_no", name="project_issues_issue_no_uk"),)

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    task_id: Mapped[str | None] = mapped_column(ForeignKey("project_tasks.id"), nullable=True, index=True)
    issue_no: Mapped[str] = mapped_column(String(64))
    issue_type: Mapped[str] = mapped_column(String(30), default="issue")
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[str | None] = mapped_column(String(30), nullable=True)
    raised_by_employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    owner_employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    raised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="open")


class ProjectReport(TenantRecord, Base):
    """What the project manager said about a period, and the figures it was
    written from, copied in at publication. The derived reads move; a report
    that only linked to them would show this week's numbers under last
    month's words. A published report never changes: a correction is the next
    revision, and the earlier one stays."""

    __tablename__ = "project_reports"
    __table_args__ = (
        UniqueConstraint("tenant_id", "project_id", "period_start", "revision", name="project_reports_period_uk"),
    )

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    health: Mapped[str] = mapped_column(String(10))
    summary: Mapped[str] = mapped_column(Text)
    done: Mapped[str | None] = mapped_column(Text, nullable=True)
    next_steps: Mapped[str | None] = mapped_column(Text, nullable=True)
    blockers: Mapped[str | None] = mapped_column(Text, nullable=True)
    figures: Mapped[dict | None] = mapped_column(JsonType, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    published_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ProjectBaseline(TenantRecord, Base):
    """The plan as it stood when someone said "this is the plan": every
    task's planned dates and hours and every milestone's due date, copied in.
    Planned dates move as the agent replans; this does not. It never changes
    and is never removed — re-baselining is the next number. How far the plan
    has moved from it is derived on read."""

    __tablename__ = "project_baselines"
    __table_args__ = (
        UniqueConstraint("tenant_id", "project_id", "baseline_no", name="project_baselines_no_uk"),
    )

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    baseline_no: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot: Mapped[dict] = mapped_column(JsonType)
    captured_by: Mapped[str] = mapped_column(String(200))
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

# --- the book (plan docs/plans/accounting-core-2026-11-08.md) ------------------


class AccountingSettings(TenantRecord, Base):
    """One row per workspace: the currency the books are kept in. Every
    journal amount is in it; it cannot change once anything has posted."""

    __tablename__ = "accounting_settings"
    __table_args__ = (UniqueConstraint("tenant_id", name="accounting_settings_tenant_uk"),)

    functional_currency: Mapped[str] = mapped_column(String(3))
    # where the agent's year-end closing entry lands; the server only keeps it
    retained_earnings_account_id: Mapped[str | None] = mapped_column(
        ForeignKey("ledger_accounts.id"), nullable=True
    )
    # the month the financial year starts (1-12): resolves `year_start` in the
    # statement reads; stores no figure, so it may change at any time
    fiscal_year_start_month: Mapped[int] = mapped_column(SmallInteger, default=1, server_default=text("1"))


class LedgerAccount(TenantRecord, Base):
    """One account of the workspace's chart, a tree. An account with live
    sub-accounts is a summary: it takes no lines, and its balance is theirs.
    `account_type` is a fixed set because the trial balance's sign and the
    year-end close branch on it; `subledger` makes every line on the account
    name a party of that kind (receivables, payables, staff advances)."""

    __tablename__ = "ledger_accounts"
    __table_args__ = (UniqueConstraint("tenant_id", "account_code", name="ledger_accounts_code_uk"),)

    account_code: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(200))
    account_type: Mapped[str] = mapped_column(String(20))
    parent_id: Mapped[str | None] = mapped_column(ForeignKey("ledger_accounts.id"), nullable=True, index=True)
    subledger: Mapped[str | None] = mapped_column(String(20), nullable=True)
    # a foreign-currency account: its lines carry the amount in this currency
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # a bank or cash account the person marked: the cash summary follows the
    # money in and out of these. Only an asset holds cash.
    is_cash: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))


class AccountingPeriod(TenantRecord, Base):
    """A calendar month of the book, open or closed. Created the first time
    something posts into it; nothing posts into a closed one."""

    __tablename__ = "accounting_periods"
    __table_args__ = (UniqueConstraint("tenant_id", "period_start", name="accounting_periods_start_uk"),)

    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20), default="open")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_by: Mapped[str | None] = mapped_column(String(200), nullable=True)


class JournalEntry(TenantRecord, SoftDeleteMixin, Base):
    """Balanced debits and credits, and why. A draft is an agent's proposal
    for a person to check and may be edited or deleted; a posted entry is
    final, and the only thing that ever changes on it is `reversed_at`, set
    when its reversal posts. `(source_type, source_id, source_event)` names
    the fact it records — an invoice's issue, a payment's receipt — and one
    fact posts once while its entry stands."""

    __tablename__ = "journal_entries"
    __table_args__ = (
        UniqueConstraint("tenant_id", "entry_no", name="journal_entries_entry_no_uk"),
        Index(
            "journal_entries_source_uk",
            "tenant_id", "source_type", "source_id", text("coalesce(source_event, '')"),
            unique=True,
            postgresql_where=text("status = 'posted' AND reversed_at IS NULL AND source_type IS NOT NULL"),
            sqlite_where=text("status = 'posted' AND reversed_at IS NULL AND source_type IS NOT NULL"),
        ),
        Index(
            "journal_entries_reversal_uk",
            "tenant_id", "reverses_entry_id",
            unique=True,
            postgresql_where=text("reverses_entry_id IS NOT NULL AND deleted_at IS NULL"),
            sqlite_where=text("reverses_entry_id IS NOT NULL AND deleted_at IS NULL"),
        ),
        Index("journal_entries_source_idx", "source_type", "source_id"),
    )

    entry_no: Mapped[str] = mapped_column(String(64))
    posting_date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[str] = mapped_column(String(20), default="draft")
    description: Mapped[str] = mapped_column(Text)
    source_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    source_id: Mapped[str | None] = mapped_column(Uuid(as_uuid=False), nullable=True)
    source_event: Mapped[str | None] = mapped_column(String(60), nullable=True)
    reverses_entry_id: Mapped[str | None] = mapped_column(
        ForeignKey("journal_entries.id"), nullable=True, index=True
    )
    reversed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_by: Mapped[str | None] = mapped_column(String(200), nullable=True)

    lines: Mapped[list["JournalLine"]] = relationship(
        back_populates="entry", order_by="JournalLine.line_no"
    )


class ExchangeRate(TenantRecord, Base):
    """A dated rate the workspace stated, with its type and who published it:
    one unit of `from_currency` in `to_currency`. The server never picks or
    fetches a rate; which type applies where is the workspace's posting rule.
    Once a journal line cites it, it never changes."""

    __tablename__ = "exchange_rates"
    __table_args__ = (
        UniqueConstraint("tenant_id", "from_currency", "to_currency", "rate_date", "rate_type",
                         name="exchange_rates_fact_uk"),
        Index("exchange_rates_lookup_idx", "tenant_id", "from_currency", "to_currency", "rate_type", "rate_date"),
    )

    from_currency: Mapped[str] = mapped_column(String(3))
    to_currency: Mapped[str] = mapped_column(String(3))
    rate: Mapped[float] = mapped_column(Numeric(18, 8))
    rate_date: Mapped[date] = mapped_column(Date)
    rate_type: Mapped[str] = mapped_column(String(50))
    source: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[str | None] = mapped_column(String(200), nullable=True)


class JournalLine(TenantRecord, Base):
    """One debit or one credit, in the functional currency. A converted amount
    keeps its original currency, amount and the rate used; a line on a
    subledger account names its party."""

    __tablename__ = "journal_lines"

    entry_id: Mapped[str] = mapped_column(ForeignKey("journal_entries.id"), index=True)
    line_no: Mapped[int] = mapped_column(Integer)
    ledger_account_id: Mapped[str] = mapped_column(ForeignKey("ledger_accounts.id"), index=True)
    debit: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    credit: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    foreign_amount: Mapped[float | None] = mapped_column(Numeric(14, 2), nullable=True)
    exchange_rate: Mapped[float | None] = mapped_column(Numeric(18, 8), nullable=True)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    vendor_id: Mapped[str | None] = mapped_column(ForeignKey("vendors.id"), nullable=True, index=True)
    employee_id: Mapped[str | None] = mapped_column(ForeignKey("employees.id"), nullable=True, index=True)
    cost_center_id: Mapped[str | None] = mapped_column(ForeignKey("cost_centers.id"), nullable=True, index=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.id"), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # the rate fact the conversion used, when it came from the table
    exchange_rate_id: Mapped[str | None] = mapped_column(
        ForeignKey("exchange_rates.id"), nullable=True, index=True
    )

    entry: Mapped[JournalEntry] = relationship(back_populates="lines")


class LedgerWaiver(TenantRecord, Base):
    """A person's decision that a document needs no entry in the book — a pro
    forma invoice, a claim settled outside the books — with the reason and who
    decided. `source_event` null waives the document as a whole; otherwise one
    event. Never edited or deleted: it is revoked, and the history stays. One
    live waiver per fact, and a fact is never both waived and in the book."""

    __tablename__ = "ledger_waivers"
    __table_args__ = (
        Index(
            "ledger_waivers_live_uk",
            "tenant_id", "source_type", "source_id", text("coalesce(source_event, '')"),
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
            sqlite_where=text("revoked_at IS NULL"),
        ),
        Index("ledger_waivers_source_idx", "source_type", "source_id"),
    )

    source_type: Mapped[str] = mapped_column(String(40))
    source_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    source_event: Mapped[str | None] = mapped_column(String(60), nullable=True)
    reason: Mapped[str] = mapped_column(Text)
    decided_by: Mapped[str] = mapped_column(String(200))
    waived_by: Mapped[str] = mapped_column(String(200))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    revoke_reason: Mapped[str | None] = mapped_column(Text, nullable=True)


# a null here is SQL NULL, not JSON `null`: the rows' shape CHECK reads it
_NullableJson = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")


class StatementLayout(TenantRecord, Base):
    """A statement format as data — a statutory or management layout — that
    the statement reads apply mechanically. Which account sits on which line
    is the workspace's accountant's decision, so `confirmed_by` names who
    accepted it. At most one default per statement."""

    __tablename__ = "statement_layouts"
    __table_args__ = (
        Index(
            "statement_layouts_default_uk", "tenant_id", "statement", unique=True,
            postgresql_where=text("is_default"), sqlite_where=text("is_default"),
        ),
    )

    statement: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(200))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    status: Mapped[str] = mapped_column(String(20), default="active", server_default=text("'active'"))
    confirmed_by: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[str | None] = mapped_column(String(200), nullable=True)

    rows: Mapped[list["StatementLayoutRow"]] = relationship(
        back_populates="layout", order_by="StatementLayoutRow.row_no", cascade="all, delete-orphan"
    )


class CustomerStatement(TenantRecord, Base):
    """What was stated to a customer: their balance brought forward, every
    invoice, note, receipt and refund in a period and currency, and the
    balance carried forward — frozen when generated (plan
    docs/plans/statements-and-aging-2026-11-30.md, phase 2).

    The figures never change after generation; the header moves only by its
    recorded steps: sent (how and by whom, as the agent reports it),
    confirmed or disputed (the customer's words and who gave them), or
    superseded by a regenerated statement that names it. The server sends
    nothing and infers no answer."""

    __tablename__ = "customer_statements"
    __table_args__ = (
        UniqueConstraint("tenant_id", "statement_no", name="customer_statements_statement_no_uk"),
    )

    statement_no: Mapped[str] = mapped_column(String(64))
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True)
    currency: Mapped[str] = mapped_column(String(3))
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    # whether the workspace counted sales orders settled directly as claims
    # on the customer when this was generated (plan §11) — the agent's call,
    # frozen so supersede and drift read the book the same way
    includes_orders: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    opening_balance: Mapped[float] = mapped_column(Numeric(14, 2))
    charged_total: Mapped[float] = mapped_column(Numeric(14, 2))
    credited_total: Mapped[float] = mapped_column(Numeric(14, 2))
    closing_balance: Mapped[float] = mapped_column(Numeric(14, 2))
    status: Mapped[str] = mapped_column(String(20), default="draft", server_default=text("'draft'"))
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    generated_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # how it went, as the agent reports it ("email to ap@pacific.example")
    sent_via: Mapped[str | None] = mapped_column(String(500), nullable=True)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # the customer's person who confirmed or disputed
    answered_by: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # the customer's words: a confirmation note or the dispute
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_attachment_id: Mapped[str | None] = mapped_column(ForeignKey("attachments.id"), nullable=True)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey("customer_statements.id"), nullable=True,
                                                      index=True)

    items: Mapped[list["CustomerStatementItem"]] = relationship(
        back_populates="statement", order_by="CustomerStatementItem.line_no", cascade="all, delete-orphan"
    )


class CustomerStatementItem(IdMixin, TenantMixin, CreatedAtMixin, Base):
    """One fact on a statement, frozen: an invoice or note (charge, or
    credit for a credit note), a receipt (credit) or refund (charge), or a
    settlement that moved money across currencies or out of the statement
    (`payment_application`), or, on a statement that includes them, a sales
    order or return settled directly (`sales_order`). Never edited or deleted on any write path."""

    __tablename__ = "customer_statement_items"
    __table_args__ = (
        UniqueConstraint("statement_id", "line_no", name="customer_statement_items_line_no_uk"),
    )

    statement_id: Mapped[str] = mapped_column(ForeignKey("customer_statements.id", ondelete="CASCADE"),
                                              index=True)
    line_no: Mapped[int] = mapped_column(Integer)
    occurred_on: Mapped[date] = mapped_column(Date)
    entity_type: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[str] = mapped_column(Uuid(as_uuid=False))
    reference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    charge: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    credit: Mapped[float] = mapped_column(Numeric(14, 2), default=0)
    balance_after: Mapped[float] = mapped_column(Numeric(14, 2))

    statement: Mapped[CustomerStatement] = relationship(back_populates="items")


class StatementLayoutRow(TenantRecord, Base):
    """One line of a layout: `accounts` sums accounts (by id, or by a code
    range that also takes sub-accounts added later), `total` sums other rows
    by `formula`, `heading` carries no figure."""

    __tablename__ = "statement_layout_rows"
    __table_args__ = (
        UniqueConstraint("layout_id", "row_no", name="statement_layout_rows_row_no_uk"),
        UniqueConstraint("layout_id", "code", name="statement_layout_rows_code_uk"),
    )

    layout_id: Mapped[str] = mapped_column(ForeignKey("statement_layouts.id", ondelete="CASCADE"), index=True)
    row_no: Mapped[int] = mapped_column(Integer)
    code: Mapped[str] = mapped_column(String(40))
    label: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(20))
    accounts: Mapped[list | None] = mapped_column(_NullableJson, nullable=True)
    sign: Mapped[int] = mapped_column(SmallInteger, default=1, server_default=text("1"))
    formula: Mapped[list | None] = mapped_column(_NullableJson, nullable=True)

    layout: Mapped[StatementLayout] = relationship(back_populates="rows")


# Every fixed-value column's CHECK, attached from one registry rather than
# restated on thirty classes. Runs after the last class so `Base.metadata`
# already holds every table this module defines.
#
# It has to be here and not only in the migrations: SQLite builds its schema
# from this metadata, so a constraint absent here is absent from every test
# database, and the suite then passes over values the real database refuses.
_attached_constraints = apply_table_constraints(Base.metadata)

# The ORM audit trail listens for INSERT/UPDATE/DELETE on these models and
# appends its own row in the same flush. Installed HERE, at the bottom of the
# module that defines them: `app/db/session.py` cannot do it (this module
# imports Base from it, so importing back would cycle), and `app/main.py` would
# cover the API process while leaving ops scripts and tests writing silently.
# Importing the models is the precondition for any auditable write, so this is
# the one place that cannot be bypassed.
from app.services.audit_trail import install as _install_audit_trail  # noqa: E402

_install_audit_trail()

