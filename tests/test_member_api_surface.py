"""What a zero-capability member can read is a DECISION, pinned here.

Two audiences use this API. Agents acting for members get the business
surface: documents, todos, the naming directory, their own bundle —
tenant-scoped by design, because a workspace's business documents are the
workspace's (payroll being the guarded exception). Administrators get the
machinery underneath: the skill registry, the flow runner's telemetry, the
access topology, attachments by bare id.

Nothing used to enforce that boundary. The raw attachment routes were open to
any credential in the workspace, and so were the skill registry (every role's
instructions and every calibration), the flow runs (operator telemetry,
errors included), and the roles list (every grant set with headcounts). Each
was found by hand, one conversation at a time. This test is that audit made
permanent: it walks every route in the OpenAPI schema with a credential
holding NOTHING and asserts the set that returns data is exactly the list
below — in both directions, so the list can neither grow silently nor go
stale.

Only a 2xx is evidence of reach. A 404 under a fabricated id is tenant scope
holding; a 422 is validation running before the handler's own gate; neither
flows data. Write-route permission gates have their own per-family tests —
this file pins the READ surface, which is where every leak so far has been.

A new route failing here is not wrong — it is undecided. Gate it, or add it
with a reason a powerless member may have it.
"""

from __future__ import annotations

import re

import pytest


from conftest import create, invite_member, make_client, provision_tenant

MEMBER_READS: dict[tuple[str, str], str] = {
    # the budget line directory: codes, names and categories, never an
    # amount — a member tags the spend no collection rule reaches with it
    ("GET", "/api/v1/budget-lines"): "budget line directory, no amounts",
    # --- business documents: tenant-visible by design; payroll filtered inside
    **{("GET", f"/api/v1/{r}"): "business documents are the workspace's"
       for r in (
           "timesheet-headers", "timesheet-entries", "employee-leaves",
           "expense-claims", "expense-items",
           "purchase-requests", "purchase-request-items",
           "purchase-orders", "purchase-order-items", "purchase-order-adjustments",
           "sales-quotations", "sales-quotation-items", "sales-quotation-adjustments",
           "sales-orders", "sales-order-items", "sales-order-adjustments", "fulfilment-backlog",
           "campaigns", "campaign-members",
           "invoices", "invoice-items", "payments", "payment-applications",
           "billing-accounts", "billing-account-entries",
           "business-objects", "business-object-links",
           "approval-records", "approval-targets",
           "projects", "resources", "resource-bookings",
           "inventory-items", "inventory-item-details",
           "shipments", "shipment-items", "picklists", "picklist-items",
           "leads", "opportunities", "opportunity-items", "opportunity-contacts",
           "activities", "events", "event-participants", "communication-events",
           "geos", "territories", "territory-geos", "territory-members",
           "external-document-links",
       )},
    # a deal's or a project's parties are readable by whoever reads the deal or
    # the project — everyone; a contract's parties are hidden from a reader
    # without the contract grant inside the handler (plan 2026-10-14)
    # staff attributions are read with their order: the scope is the orders
    # the reader may read, as for the order's lines (retail, 2026-11-30)
    ("GET", "/api/v1/sales-order-item-attributions"): "filtered to the orders the reader may read",
    ("GET", "/api/v1/document-parties"): "parties follow their carrier's visibility; contracts' are filtered inside",
    # a project's work is read by everyone who reads the project: the people
    # assigned to it most of all (plan 2026-11-15)
    **{("GET", f"/api/v1/{r}"): "a project's work is read with the project"
       for r in ("project-tasks", "project-task-dependencies", "project-milestones", "project-issues",
                 "project-baselines")},
    # a status report's words are read with the project; the money frozen in
    # its figures is left out for a reader without the matching grant
    ("GET", "/api/v1/project-reports"): "a report's money is withheld inside without the grant",
    # --- master data: what every document names ------------------------------
    **{("GET", f"/api/v1/{r}"): "master data is what documents point at"
       for r in ("customers", "customer-contacts", "customer-relations", "vendors", "employees", "products", "product-skus", "product-categories",
                 "cost-centers", "facilities", "sales-channels", "stores", "store-facilities",
                 "bills-of-materials", "bom-items", "product-images",
                 "product-prices", "price-rules", "supplier-products", "customer-products", "external-product-maps",
                 "type-options")},
    # --- coordination, naming, vocabulary ------------------------------------
    ("GET", "/api/v1/todos"): "todos are the coordination fabric",
    ("GET", "/api/v1/object-directory"): "the naming service; payroll filtered inside",
    ("POST", "/api/v1/directory/display-names/resolve"): "the naming service; payroll filtered inside",
    ("GET", "/api/v1/builtin-object-types"): "vocabulary, not data",
    ("GET", "/api/v1/capabilities"): "the capability catalog is documentation",
    ("GET", "/api/v1/object-type-definitions"): "agents read machines to know the states",
    ("GET", "/api/v1/business-rules"): "the handbook and the data rules of what a member files; drafts and restricted rows are gated inside",
    # --- the member's own surface --------------------------------------------
    ("GET", "/api/v1/my/skill-bundle"): "your bundle is yours",
    ("GET", "/api/v1/my/skills/manifest"): "your bundle is yours",
    ("GET", "/api/v1/my/skills/reach"): "your bundle is yours",
    ("GET", "/api/v1/connect-skill"): "the bootstrap skill that teaches connecting",
    ("GET", "/api/v1/tenant"): "workspace name and domain — the room you stand in",
    ("GET", "/api/v1/console/bootstrap"): "who am I: the caller's own identity and grants",
    ("GET", "/api/v1/console/dashboard"): "counts of documents the member can list anyway",
}

# The machinery this audit closed, pinned by name so a revert is loud.
ADMIN_ONLY_READS: tuple[tuple[str, str], ...] = (
    ("GET", "/api/v1/skills"),
    ("GET", "/api/v1/skills/{skill_ref}"),
    ("GET", "/api/v1/skills/{skill_ref}/files/{file_path}"),
    ("GET", "/api/v1/skills/{skill_ref}/assignments"),
    ("GET", "/api/v1/flow-runs"),
    ("GET", "/api/v1/flow-subscriptions"),
    ("GET", "/api/v1/roles"),
    ("GET", "/api/v1/attachments/{attachment_id}"),
    ("GET", "/api/v1/attachments/{attachment_id}/content"),
    ("GET", "/api/v1/audit-logs"),
    # the setup report exposes the access topology — roles, who holds what,
    # what reaches nobody — the exact machinery this audit closed to members
    ("GET", "/api/v1/workspace/setup-report"),
    # the bank register is payroll-grade sensitive (cash position, salary
    # payout lines) — the cashier's capability gates reads too (separation of payment documents and bank-register duties)
    ("GET", "/api/v1/fin-accounts"),
    ("GET", "/api/v1/fin-account-transactions"),
    # contracts carry the prices negotiated with a factory or a customer —
    # the desk that files them reads them; everyone else asks that desk
    ("GET", "/api/v1/contracts"),
    ("GET", "/api/v1/contract-items"),
    ("GET", "/api/v1/contract-terms"),
    ("GET", "/api/v1/contract-documents"),
)


@pytest.fixture(scope="module")
def surface():
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Surface Co", email="admin@surface.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        nobody = invite_member(client, admin, "nobody", [], email="n@surface.example")

        from app.main import app
        FAKE = "00000000-0000-0000-0000-000000000000"
        reached = {}
        for path, item in app.openapi()["paths"].items():
            if not path.startswith("/api/v1/") or path.startswith("/api/v1/auth/"):
                continue
            for method in item:
                if method == "parameters":
                    continue
                url = re.sub(r"\{[^}]+\}", FAKE, path)
                r = client.request(method.upper(), url, headers=nobody,
                                   json={} if method in ("post", "patch", "put") else None)
                reached[(method.upper(), path)] = r.status_code
        yield reached


def test_retail_reads_follow_their_module_grants(client) -> None:
    tenant = provision_tenant(client, company_name="Retail Access", email="retail@surface.example")
    admin = {"X-API-Key": tenant["plain_text_api_key"]}
    identity = create(client, admin, "customer-identities", source="crm", external_id="C-100")
    order = create(client, admin, "sales-orders", title="Restricted order", customer_identity_id=identity["id"])
    identity_path = f"customer-identities/{identity['id']}"
    routes_by_grant = {
        "master_data.manage": (
            "customer-identities", "customer-identity-links", identity_path,
            f"{identity_path}/resolved", "product-classifications", "store-group-members",
        ),
        "inventory.read": ("stock-transfers", "transfer-requests"),
        "order.read_all": ("store-daily-reports", "store-daily-reports/summary"),
    }
    for index, grant in enumerate(routes_by_grant):
        reader = invite_member(client, admin, f"retailreader{index}", [grant])
        for other_grant, other_routes in routes_by_grant.items():
            for route in other_routes:
                response = client.get(f"/api/v1/{route}", headers=reader)
                expected = 200 if grant == other_grant else 403
                assert response.status_code == expected, (grant, route, response.status_code)
        if grant == "master_data.manage":
            graph = client.get(f"/api/v1/{identity_path}/resolved", headers=reader).json()["data"]
            assert graph["orders"] == []

    reader = invite_member(client, admin, "retaillead", ["master_data.manage", "order.read_all"])
    graph = client.get(f"/api/v1/{identity_path}/resolved", headers=reader).json()["data"]
    assert [row["order_id"] for row in graph["orders"]] == [order["id"]]

    stock_desk = invite_member(client, admin, "stockdesk", ["inventory.manage"])
    for route in routes_by_grant["inventory.read"]:
        assert client.get(f"/api/v1/{route}", headers=stock_desk).status_code == 200


def test_the_data_surface_is_exactly_the_decided_list(surface) -> None:
    flowing = {k for k, code in surface.items() if 200 <= code < 300}
    undecided = sorted(f"{m} {p} -> {surface[(m, p)]}" for m, p in flowing - set(MEMBER_READS))
    stale = sorted(f"{m} {p} -> {surface.get((m, p))}" for m, p in set(MEMBER_READS) - flowing)
    assert not undecided, (
        "routes returning data to a ZERO-capability member that nobody decided about "
        "(gate them, or add them to MEMBER_READS with a reason):\n  " + "\n  ".join(undecided)
    )
    assert not stale, (
        "MEMBER_READS entries that no longer return data — a stale claim is how "
        "the list stops being read:\n  " + "\n  ".join(stale)
    )


def test_the_machinery_is_admin_only(surface) -> None:
    for method, path in ADMIN_ONLY_READS:
        assert surface.get((method, path)) == 403, (
            f"{method} {path} must be 403 for a zero-capability member, "
            f"got {surface.get((method, path))}"
        )
