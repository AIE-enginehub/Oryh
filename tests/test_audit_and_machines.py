from __future__ import annotations

from json import loads as _load_locale_json
from pathlib import Path as _LocalePath

# Exact multilingual fixtures; keep formatting and decisions at call sites.
_ZH_TEXT = _load_locale_json((_LocalePath(__file__).resolve().parent / 'locales/zh-CN/test_audit_and_machines.json').read_text(encoding="utf-8"))


from collections.abc import Generator
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.business_rules import lock_rule_version_scope, rule_scope_code, rule_version_lock_key
from app.models import Tenant
from app.services.state_machines import DEFAULT_TIMESHEET_MACHINE

from conftest import create, make_client, provision_tenant, seeded_tenants


TEST_TENANT = "11111111-1111-1111-1111-111111111111"
OTHER_TENANT = "22222222-2222-2222-2222-222222222222"
TEST_API_KEY = "test-api-key"
OTHER_API_KEY = "other-api-key"
HEADERS = {"X-API-Key": TEST_API_KEY}
OTHER_HEADERS = {"X-API-Key": OTHER_API_KEY}


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    yield from seeded_tenants((TEST_TENANT, "Test Tenant", TEST_API_KEY), (OTHER_TENANT, "Other Tenant", OTHER_API_KEY))


def create_employee(client: TestClient, name: str = "Alice") -> str:
    return create(client, HEADERS, "employees", name=name)["id"]


def create_header(client: TestClient, employee_id: str, start="2026-06-01", end="2026-06-07") -> str:
    return create(client, HEADERS, "timesheet-headers", employee_id=employee_id, period_start=start, period_end=end)["id"]


# ---------------------------------------------------------------------------
# state machines
# ---------------------------------------------------------------------------

def test_default_timesheet_machine_guards_transitions(client: TestClient) -> None:
    employee_id = create_employee(client)
    header_id = create_header(client, employee_id)

    # draft -> approved is illegal
    response = client.patch(
        f"/api/v1/timesheet-headers/{header_id}", json={"status": "approved"}, headers=HEADERS
    )
    assert response.status_code == 409
    assert "illegal transition" in response.json()["detail"]

    # legal path: submit, then approve
    assert client.post(f"/api/v1/timesheet-headers/{header_id}/submit", json={}, headers=HEADERS).status_code == 200
    response = client.patch(
        f"/api/v1/timesheet-headers/{header_id}", json={"status": "approved"}, headers=HEADERS
    )
    assert response.status_code == 200

    # approved is terminal
    response = client.patch(
        f"/api/v1/timesheet-headers/{header_id}", json={"status": "draft"}, headers=HEADERS
    )
    assert response.status_code == 409

    # submitting an approved header is illegal too
    header2 = create_header(client, employee_id, start="2026-06-08", end="2026-06-14")
    client.post(f"/api/v1/timesheet-headers/{header2}/submit", json={}, headers=HEADERS)
    client.patch(f"/api/v1/timesheet-headers/{header2}", json={"status": "approved"}, headers=HEADERS)
    response = client.post(f"/api/v1/timesheet-headers/{header2}/submit", json={}, headers=HEADERS)
    assert response.status_code == 409


def test_tenant_custom_timesheet_machine(client: TestClient) -> None:
    # Lifecycle customization only — workflow nodes never become states.
    # This tenant forbids returning: submitted timesheets can only be
    # approved or rejected.
    machine = {
        "initial": "draft",
        "states": ["draft", "submitted", "approved", "rejected"],
        "transitions": {
            "draft": ["submitted"],
            "submitted": ["approved", "rejected"],
            "approved": [],
            "rejected": [],
        },
        "editable_states": ["draft"],
    }
    response = client.post(
        "/api/v1/object-type-definitions",
        json={
            "entity_kind": "builtin",
            "object_type": "timesheet_header",
            "title": "Timesheet without returns",
            "state_machine": machine,
        },
        headers=HEADERS,
    )
    assert response.status_code == 201, response.text

    employee_id = create_employee(client)
    header_id = create_header(client, employee_id)
    client.post(f"/api/v1/timesheet-headers/{header_id}/submit", json={}, headers=HEADERS)

    # returning is illegal for this tenant
    response = client.patch(
        f"/api/v1/timesheet-headers/{header_id}", json={"status": "returned"}, headers=HEADERS
    )
    assert response.status_code == 409
    assert client.patch(
        f"/api/v1/timesheet-headers/{header_id}", json={"status": "approved"}, headers=HEADERS
    ).status_code == 200

    # the other tenant still runs the default machine and may return
    other_employee = client.post("/api/v1/employees", json={"name": "Bob"}, headers=OTHER_HEADERS).json()["data"]["id"]
    other_header = client.post(
        "/api/v1/timesheet-headers",
        json={"employee_id": other_employee, "period_start": "2026-06-01", "period_end": "2026-06-07"},
        headers=OTHER_HEADERS,
    ).json()["data"]["id"]
    client.post(f"/api/v1/timesheet-headers/{other_header}/submit", json={}, headers=OTHER_HEADERS)
    assert client.patch(
        f"/api/v1/timesheet-headers/{other_header}", json={"status": "returned"}, headers=OTHER_HEADERS
    ).status_code == 200


def test_builtin_machine_requires_anchors(client: TestClient) -> None:
    """The anchor is a ROLE now, not a name. A machine may call every state
    whatever the workspace calls it — what it cannot do is leave the server
    unable to find where /submit lands. Refusing must teach the fix, because
    the admin's agent reads this message mid-edit."""
    body = {
        "entity_kind": "builtin",
        "object_type": "timesheet_header",
        "state_machine": {
            "initial": "open",
            "states": ["open", "filed", "done"],
            "transitions": {"open": ["filed"], "filed": ["done"], "done": []},
        },
    }
    response = client.post("/api/v1/object-type-definitions", json=body, headers=HEADERS)
    assert response.status_code == 422
    assert '"roles"' in response.json()["detail"], response.json()["detail"]
    assert "submitted" in response.json()["detail"]

    # …and the taught fix works: same machine, roles declared, fully renamed
    body["state_machine"]["roles"] = {"submitted": "filed", "approved": "done"}
    accepted = client.post("/api/v1/object-type-definitions", json=body, headers=HEADERS)
    assert accepted.status_code == 201, accepted.text

    # builtin definitions must carry a machine
    response = client.post(
        "/api/v1/object-type-definitions",
        json={"entity_kind": "builtin", "object_type": "timesheet_header"},
        headers=HEADERS,
    )
    assert response.status_code == 422


def test_business_object_state_machine(client: TestClient) -> None:
    # `grant_application` rather than a builtin's name: a custom object may not
    # claim a word ORYH already ships, and the machine under test here never
    # depended on which word it was.
    response = client.post(
        "/api/v1/object-type-definitions",
        json={
            "object_type": "grant_application",
            "json_schema": {},
            "state_machine": {
                "initial": "open",
                "states": ["open", "approved", "rejected", "paid"],
                "transitions": {"open": ["approved", "rejected"], "approved": ["paid"], "rejected": [], "paid": []},
            },
        },
        headers=HEADERS,
    )
    assert response.status_code == 201, response.text

    # create mid-flow is allowed (recording an existing fact), unknown state is not
    response = client.post(
        "/api/v1/business-objects",
        json={"object_type": "grant_application", "title": "A", "status": "approved"},
        headers=HEADERS,
    )
    assert response.status_code == 201
    object_id = response.json()["data"]["id"]
    response = client.post(
        "/api/v1/business-objects",
        json={"object_type": "grant_application", "title": "B", "status": "nonsense"},
        headers=HEADERS,
    )
    assert response.status_code == 422

    # transition guard
    response = client.patch(
        f"/api/v1/business-objects/{object_id}", json={"status": "open"}, headers=HEADERS
    )
    assert response.status_code == 409
    assert client.patch(
        f"/api/v1/business-objects/{object_id}", json={"status": "paid"}, headers=HEADERS
    ).status_code == 200

    # types without a machine keep the default status set
    response = client.post(
        "/api/v1/business-objects",
        json={"object_type": "free_note", "title": "C", "status": "weird_state"},
        headers=HEADERS,
    )
    assert response.status_code == 422
    assert client.post(
        "/api/v1/business-objects",
        json={"object_type": "free_note", "title": "C", "status": "in_review"},
        headers=HEADERS,
    ).status_code == 201


# ---------------------------------------------------------------------------
# approval idempotency
# ---------------------------------------------------------------------------

def test_approval_record_idempotency(client: TestClient) -> None:
    response = client.post(
        "/api/v1/business-objects",
        json={"object_type": "claim", "title": "Claim"},
        headers=HEADERS,
    )
    object_id = response.json()["data"]["id"]
    body = {
        "entity_type": "business_object",
        "entity_id": object_id,
        "round_no": 1,
        "sequence_no": 1,
        "action": "submitted",
    }
    first = client.post("/api/v1/approval-records", json=body, headers=HEADERS)
    retry = client.post("/api/v1/approval-records", json=body, headers=HEADERS)
    assert first.json()["data"]["id"] == retry.json()["data"]["id"]

    records = client.get(
        f"/api/v1/approval-records?entity_type=business_object&entity_id={object_id}",
        headers=HEADERS,
    ).json()
    assert records["meta"]["total"] == 1


# ---------------------------------------------------------------------------
# audit trail
# ---------------------------------------------------------------------------

def e_is_semantic(entries: list[dict], action: str) -> bool:
    """Written by a `record_audit` call rather than by the ORM listener."""
    return any(
        entry["action"] == action and entry["detail"].get("source") != "orm"
        for entry in entries
    )


def test_audit_trail_records_actions(client: TestClient) -> None:
    employee_id = create_employee(client)
    header_id = create_header(client, employee_id)
    client.post(f"/api/v1/timesheet-headers/{header_id}/submit", json={}, headers=HEADERS)
    client.post(
        "/api/v1/todos",
        json={
            "employee_id": employee_id,
            "entity_type": "timesheet_header",
            "entity_id": header_id,
            "title": "Review timesheet",
        },
        headers=HEADERS,
    )
    client.patch(f"/api/v1/timesheet-headers/{header_id}", json={"status": "approved"}, headers=HEADERS)

    # newest first; every business change left a trail entry. `todo.cancelled`
    # is there because `approved` is terminal in the timesheet machine and not
    # editable: nothing further can happen to this document, so the open work
    # item on it is retired in the same transaction rather than left in
    # somebody's queue. It leads the list because it is written after the
    # status fact, inside the same request.
    response = client.get("/api/v1/audit-logs", headers=HEADERS)
    assert response.status_code == 200
    body = response.json()
    actions = [e["action"] for e in body["data"]]

    # The hand-written layer, unchanged and still in this order.
    semantic = [action for action in actions if e_is_semantic(body["data"], action)]
    assert semantic == [
        "todo.cancelled", "timesheet.status_changed", "todo.created", "timesheet.submitted",
    ]

    # Beneath it, the ORM layer now records the CONTENT changes that used to
    # leave no trace at all — creating the employee among them, which is the
    # defect this was reported for. It steps aside wherever the semantic layer
    # already named the same entity, so `todo.cancelled` is not doubled.
    mechanical = {
        entry["action"] for entry in body["data"] if entry["detail"].get("source") == "orm"
    }
    assert {"employee.created", "timesheet_header.created"} <= mechanical, mechanical
    assert "todo.cancelled" not in mechanical
    # By action rather than by position: the mechanical layer now writes entries
    # either side of this one, and "the oldest row" was never what this meant.
    submitted = next(
        entry
        for entry in body["data"]
        if entry["action"] == "timesheet.submitted" and entry["detail"].get("source") != "orm"
    )
    assert submitted["detail"]["employee_id"] == employee_id
    assert submitted["actor"].startswith("key:")

    # filters: entity, action, paging with before
    response = client.get(
        f"/api/v1/audit-logs?entity_type=timesheet_header&entity_id={header_id}", headers=HEADERS
    )
    # Three, not the two this used to see: `submitted` and `status_changed` from
    # the semantic layer, and now `timesheet_header.created` — the creation
    # itself, which left no trace at all before the ORM layer existed.
    assert response.json()["meta"]["total"] == 3
    response = client.get("/api/v1/audit-logs?action=todo.created", headers=HEADERS)
    assert response.json()["meta"]["total"] == 1
    newest_id = body["data"][0]["id"]
    older = client.get(f"/api/v1/audit-logs?before={newest_id}", headers=HEADERS)
    assert older.json()["meta"]["total"] == body["meta"]["total"] - 1

    # tenant isolation. Not "the other tenant has no entries" any more — the ORM
    # layer records its seeded api key, which is a real row somebody created.
    # What isolation means is that none of THIS tenant's records appear there.
    other = client.get("/api/v1/audit-logs", headers=OTHER_HEADERS).json()["data"]
    mine = {entry["entity_id"] for entry in body["data"]}
    assert not [entry for entry in other if entry["entity_id"] in mine]
    assert all(entry["action"].startswith("api_key.") for entry in other), other


def test_todo_work_queue_and_due_dates(client: TestClient) -> None:
    employee_id = create_employee(client)
    header_id = create_header(client, employee_id)
    client.post(f"/api/v1/timesheet-headers/{header_id}/submit", json={}, headers=HEADERS)

    # flow-agent work queue: submitted headers nobody is assigned to yet
    queue = client.get(
        "/api/v1/timesheet-headers?status=submitted&without_open_todo=true", headers=HEADERS
    ).json()
    assert queue["meta"]["total"] == 1

    # assign an approval todo with a due date -> header leaves the queue
    response = client.post(
        "/api/v1/todos",
        json={
            "employee_id": employee_id,
            "entity_type": "timesheet_header",
            "entity_id": header_id,
            "title": "Approve timesheet",
            "due_at": "2026-07-04T09:00:00Z",
        },
        headers=HEADERS,
    )
    assert response.status_code == 201
    assert response.json()["data"]["due_at"] is not None
    queue = client.get(
        "/api/v1/timesheet-headers?status=submitted&without_open_todo=true", headers=HEADERS
    ).json()
    assert queue["meta"]["total"] == 0

    # escalation query: open todos due before a deadline
    overdue = client.get(
        "/api/v1/todos?status=open&due_before=2026-07-05T00:00:00Z", headers=HEADERS
    ).json()
    assert overdue["meta"]["total"] == 1
    none_due = client.get(
        "/api/v1/todos?status=open&due_before=2026-07-03T00:00:00Z", headers=HEADERS
    ).json()
    assert none_due["meta"]["total"] == 0


# ---------------------------------------------------------------------------
# product skill provisioning
# ---------------------------------------------------------------------------

def test_new_tenant_gets_product_skills_and_builtin_machine(client: TestClient) -> None:
    response = client.post(
        "/api/v1/tenants",
        json={"name": "Provisioned Co"},
        headers=HEADERS,
    )
    assert response.status_code == 201
    key = response.json()["data"]["plain_text_api_key"]
    headers = {"X-API-Key": key}

    skills = client.get("/api/v1/skills", headers=headers).json()["data"]
    names = {s["name"] for s in skills}
    assert "oryh-timesheet-submit" in names
    assert "oryh-approve" in names
    assert all(s["kind"] == "product" for s in skills)

    definitions = client.get(
        "/api/v1/object-type-definitions?entity_kind=builtin", headers=headers
    ).json()["data"]
    by_type = {d["object_type"]: d for d in definitions}
    # Derived from the registry rather than restated: this list was a literal
    # and the eighth family (leave) made it wrong without saying anything about
    # the behaviour under test, which is that EVERY builtin machine provisions.
    from app.services.state_machines import BUILTIN_MACHINES

    assert set(by_type) == set(BUILTIN_MACHINES)
    # and each seeded machine is the shipped default, whole — spot checks let
    # a mangled transitions table or a dropped editable_states ship unseen
    for object_type, machine in BUILTIN_MACHINES.items():
        assert by_type[object_type]["state_machine"] == machine, (
            f"fresh tenant's {object_type} machine differs from the shipped default"
        )

    # editing a product skill forks it to custom so catalog syncs keep hands off
    skill_name = "oryh-timesheet-submit"
    full = client.get(f"/api/v1/skills/{skill_name}", headers=headers).json()["data"]
    assert full["catalog_required_capability"] == full["required_capability"]  # untouched default
    new_files = dict(full["files"], **{"SKILL.md": full["files"]["SKILL.md"] + "\n<!-- tenant note -->\n"})
    response = client.patch(f"/api/v1/skills/{skill_name}", json={"files": new_files}, headers=headers)
    assert response.status_code == 200
    assert response.json()["data"]["kind"] == "custom"
    assert response.json()["data"]["version"] == 2
    # a custom skill has no catalog baseline to track
    assert response.json()["data"]["catalog_required_capability"] is None


# ---------------------------------------------------------------------------
# workflow definitions (natural language, append-only versions)
# ---------------------------------------------------------------------------

def test_workflow_publish_lock_uses_stable_postgres_transaction_lock() -> None:
    postgres_db = Mock(spec=Session)
    postgres_db.get_bind.return_value = SimpleNamespace(
        dialect=SimpleNamespace(name="postgresql")
    )

    code = rule_scope_code("approval_flow", "builtin", "timesheet_header", "default")
    lock_rule_version_scope(postgres_db, TEST_TENANT, code)

    postgres_db.execute.assert_called_once()
    statement, params = postgres_db.execute.call_args.args
    assert "pg_advisory_xact_lock" in str(statement)
    assert params == {"lock_key": rule_version_lock_key(TEST_TENANT, code)}
    assert params["lock_key"] != rule_version_lock_key(
        TEST_TENANT, rule_scope_code("approval_flow", "builtin", "timesheet_header", "alternate"),
    )


def test_workflow_publish_lock_is_sqlite_compatible() -> None:
    sqlite_db = Mock(spec=Session)
    sqlite_db.get_bind.return_value = SimpleNamespace(
        dialect=SimpleNamespace(name="sqlite")
    )

    lock_rule_version_scope(
        sqlite_db, TEST_TENANT, rule_scope_code("approval_flow", "builtin", "timesheet_header", "default"),
    )

    sqlite_db.execute.assert_not_called()


def test_workflow_definition_versioning(client: TestClient) -> None:
    definition = client.post(
        "/api/v1/object-type-definitions",
        json={
            "entity_kind": "builtin",
            "object_type": "timesheet_header",
            "json_schema": {},
            "state_machine": DEFAULT_TIMESHEET_MACHINE,
        },
        headers=HEADERS,
    )
    assert definition.status_code == 201, definition.text
    v1_text = _ZH_TEXT['TEXT_C78FF3B6E8883960']
    response = client.post(
        "/api/v1/business-rules/publish",
        json={"kind": "approval_flow", "entity_kind": "builtin", "object_type": "timesheet_header", "body": v1_text},
        headers=HEADERS,
    )
    assert response.status_code == 201, response.text
    v1 = response.json()["data"]["current"]
    assert v1["version"] == 1 and v1["status"] == "published"

    v2_text = _ZH_TEXT['TEXT_530B7E1AC5579E20']
    response = client.post(
        "/api/v1/business-rules/publish",
        json={"kind": "approval_flow", "entity_kind": "builtin", "object_type": "timesheet_header", "body": v2_text},
        headers=HEADERS,
    )
    v2 = response.json()["data"]["current"]
    assert v2["version"] == 2 and v2["status"] == "published"
    assert response.json()["data"]["superseded"]["id"] == v1["id"]

    # the published filter returns only the version in force
    listing = client.get(
        "/api/v1/business-rules?kind=approval_flow&entity_kind=builtin&object_type=timesheet_header&status=published",
        headers=HEADERS,
    ).json()
    assert listing["meta"]["total"] == 1
    assert listing["data"][0]["version"] == 2
    assert listing["data"][0]["body"] == v2_text

    # every version stays; superseded v1 is still fetchable by id
    history = client.get(
        "/api/v1/business-rules?kind=approval_flow&object_type=timesheet_header",
        headers=HEADERS,
    ).json()
    assert history["meta"]["total"] == 2
    old = client.get(f"/api/v1/business-rules/{v1['id']}", headers=HEADERS).json()["data"]
    assert old["status"] == "superseded"
    assert old["body"] == v1_text

    paged = client.get(
        "/api/v1/business-rules",
        params={
            "kind": "approval_flow",
            "status": "published",
            "keyword": _ZH_TEXT['TEXT_52A7C7B39F6E24AA'],
            "page": 1,
            "size": 1,
        },
        headers=HEADERS,
    ).json()
    assert paged["meta"] == {"total": 1, "page": 1, "page_size": 1, "pages": 1}
    assert paged["data"][0]["id"] == v2["id"]

    # publishing left an audit entry
    audit = client.get("/api/v1/audit-logs?action=approval_flow.published", headers=HEADERS).json()
    assert audit["meta"]["total"] == 2

    # tenant isolation
    other = client.get("/api/v1/business-rules?kind=approval_flow&status=published", headers=OTHER_HEADERS).json()
    assert other["meta"]["total"] == 0
    assert client.get(
        f"/api/v1/business-rules/{v1['id']}", headers=OTHER_HEADERS
    ).status_code == 404


def test_workflow_publish_rejects_typos_and_accepts_known_custom_types(
    client: TestClient,
) -> None:
    unknown_builtin = client.post(
        "/api/v1/business-rules/publish",
        json={
            "kind": "approval_flow",
            "entity_kind": "builtin",
            "object_type": "timeshet_header",
            "body": "typo",
        },
        headers=HEADERS,
    )
    assert unknown_builtin.status_code == 422
    assert "unknown builtin" in unknown_builtin.json()["detail"]

    # a browsable collection with no lifecycle is not a workflow subject at
    # all: there is no state machine for a definition to route
    machineless = client.post(
        "/api/v1/business-rules/publish",
        json={
            "kind": "approval_flow",
            "entity_kind": "builtin",
            "object_type": "resource_booking",
            "body": "not configured",
        },
        headers=HEADERS,
    )
    assert machineless.status_code == 422
    assert "unknown builtin" in machineless.json()["detail"]

    # ...while a real workflow subject this tenant has not had provisioned yet
    # is refused for the other reason
    missing_builtin_definition = client.post(
        "/api/v1/business-rules/publish",
        json={
            "kind": "approval_flow",
            "entity_kind": "builtin",
            "object_type": "invoice",
            "body": "not configured",
        },
        headers=HEADERS,
    )
    assert missing_builtin_definition.status_code == 422
    assert "no active definition" in missing_builtin_definition.json()["detail"]

    typo_custom = client.post(
        "/api/v1/business-rules/publish",
        json={
            "kind": "approval_flow",
            "entity_kind": "business_object",
            "object_type": "waranty_card",
            "body": "typo",
        },
        headers=HEADERS,
    )
    assert typo_custom.status_code == 422
    assert "neither an active definition nor existing data" in typo_custom.json()["detail"]

    definition = client.post(
        "/api/v1/object-type-definitions",
        json={"object_type": "defined_type", "json_schema": {}},
        headers=HEADERS,
    )
    assert definition.status_code == 201
    assert client.post(
        "/api/v1/business-rules/publish",
        json={
            "kind": "approval_flow",
            "entity_kind": "business_object",
            "object_type": "defined_type",
            "body": "definition-backed",
        },
        headers=HEADERS,
    ).status_code == 201

    assert client.post(
        "/api/v1/business-objects",
        json={"object_type": "data_only_type", "title": "Existing object"},
        headers=HEADERS,
    ).status_code == 201
    assert client.post(
        "/api/v1/business-rules/publish",
        json={
            "kind": "approval_flow",
            "entity_kind": "business_object",
            "object_type": "data_only_type",
            "body": "data-backed",
        },
        headers=HEADERS,
    ).status_code == 201


def test_filtering_on_a_renamed_state_fails_loudly_instead_of_returning_nothing(
    client: TestClient,
) -> None:
    """The silent wrong answer, pinned.

    Only `draft` and `submitted` are anchored; a tenant may rename every other
    state. Filtering on a name it no longer uses returned 200 with zero rows,
    which reads as "nothing to do" rather than "you asked the wrong question" —
    an agent following a product skill's `?status=returned` told its principal
    there was nothing waiting while work sat in the tenant's own state.

    A status outside the machine can never match a row, so refusing it loses no
    legitimate query.
    """
    client.post(
        "/api/v1/object-type-definitions",
        json={
            "entity_kind": "builtin",
            "object_type": "timesheet_header",
            "title": "Timesheet without returns",
            "state_machine": {
                "initial": "draft",
                "states": ["draft", "submitted", "approved", "rejected"],
                "transitions": {
                    "draft": ["submitted"],
                    "submitted": ["approved", "rejected"],
                    "approved": [],
                    "rejected": [],
                },
                "editable_states": ["draft"],
            },
        },
        headers=HEADERS,
    )

    response = client.get("/api/v1/timesheet-headers?status=returned", headers=HEADERS)
    assert response.status_code == 422, response.text
    detail = response.json()["detail"]
    # names what this workspace actually uses, so the agent can retry correctly
    assert "returned" in detail
    assert "approved" in detail and "draft" in detail

    # states this tenant does use still answer normally, empty or not
    for state in ("draft", "submitted", "approved"):
        assert client.get(f"/api/v1/timesheet-headers?status={state}", headers=HEADERS).status_code == 200

    # and the guard is per tenant: the default machine still has `returned`
    assert client.get(
        "/api/v1/timesheet-headers?status=returned", headers=OTHER_HEADERS
    ).status_code == 200


def test_status_filter_guard_covers_every_builtin_document(client: TestClient) -> None:
    """One family fixed and the rest left silent would be the worst outcome —
    the skills hardcode default names across all of them."""
    for path in (
        "timesheet-headers",
        "expense-claims",
        "purchase-requests",
        "sales-quotations",
        "sales-orders",
        "purchase-orders",
    ):
        response = client.get(f"/api/v1/{path}?status=no_such_state", headers=HEADERS)
        assert response.status_code == 422, f"{path}: {response.status_code} {response.text}"

    # custom objects too, when the query names the type whose machine to check
    assert client.get(
        "/api/v1/business-objects?object_type=contract_review&status=no_such_state", headers=HEADERS
    ).status_code == 422
    # ...and not when it does not — the query spans types with different machines
    assert client.get(
        "/api/v1/business-objects?status=no_such_state", headers=HEADERS
    ).status_code == 200


def test_a_capability_that_reaches_nobody_is_reported() -> None:
    """Three releases shipped a capability that reached nobody who needed it —
    settlement, payroll, leave — and each was found days later by a 403 in somebody's
    flow. `provision_system_roles` cannot fix it (a capability missing from a
    role the tenant designed might be a decision, not an omission), but the
    deploy log can say so.

    The condition has to be exactly right or the alarm is useless, and the two
    obvious versions both are. Asking "does any role hold it" can never fire —
    `admin` is topped up with everything. Asking "does `member` hold what our
    defaults give `member`" always fires on any workspace that tuned its
    baseline, which our own demo seed does on purpose. Both are pinned here."""
    from sqlalchemy import select

    from app.core.permissions import DEFAULT_ROLE_PERMISSIONS
    from app.models import Role
    from app.services.provisioning import unheld_shipped_capabilities
    from conftest import provision_tenant

    with make_client([]) as client:
        data = provision_tenant(client, company_name="Gap Co",
                                email="admin@gap-co.com", password="gap-pass1234")
        root = {"X-API-Key": data["plain_text_api_key"]}
        with client.session_factory() as db:
            tenant_id = db.scalar(select(Tenant.id))
            # a fresh tenant is complete: every shipped capability reaches someone
            assert unheld_shipped_capabilities(db, tenant_id) == {}

        # take it off `member`, the way a tenant older than the capability looks
        stripped = [p for p in DEFAULT_ROLE_PERMISSIONS["member"] if p != "leave.submit_own"]
        client.patch("/api/v1/roles/member", json={"permissions": stripped}, headers=root)

        with client.session_factory() as db:
            report = unheld_shipped_capabilities(db, tenant_id)
            assert report.get("leave.submit_own") == ["member"]
            # `admin` still holding it must NOT silence the report — that is the
            # bug which made the first version permanently quiet
            admin = db.scalar(
                select(Role).where(Role.tenant_id == tenant_id, Role.name == "admin")
            )
            assert "leave.submit_own" in (admin.permissions_jsonb or [])

        # a capability a CUSTOM role carries is a workspace organising itself,
        # not a gap — the noise that made the second version permanently loud
        client.post("/api/v1/roles",
                    json={"name": "leave_desk", "permissions": ["leave.submit_own"]},
                    headers=root)
        with client.session_factory() as db:
            assert "leave.submit_own" not in unheld_shipped_capabilities(db, tenant_id)


def test_a_line_change_shows_up_on_the_document_it_belongs_to(client: TestClient) -> None:
    """HKG-015: a timesheet was approved twice, six entries were moved to
    another project, and it was resubmitted — and the audit carried the three
    status transitions and NOTHING about the edit. The change survived only
    because `updated_at` happened to be there.

    The row is written against the header, not the entry, on purpose: whoever
    asks later what happened to a document reads one trail. Auditing under the
    entry's id would mean already knowing which entries to ask about, which is
    exactly what the question does not know.
    """
    employee_id = create_employee(client)
    header_id = create_header(client, employee_id)
    created = client.post(
        "/api/v1/timesheet-entries",
        json={
            "header_id": header_id,
            "employee_id": employee_id,
            "work_date": "2026-06-01",
            "hours": 4,
            "project_name_snapshot": _ZH_TEXT['TEXT_9E41B6CD97911E37'],
        },
        headers=HEADERS,
    )
    assert created.status_code == 201, created.text
    entry_id = created.json()["data"]["id"]

    moved = client.patch(
        f"/api/v1/timesheet-entries/{entry_id}",
        json={"project_name_snapshot": _ZH_TEXT['TEXT_F5B1FD843D0F43B5']},
        headers=HEADERS,
    )
    assert moved.status_code == 200, moved.text

    trail = client.get(
        f"/api/v1/audit-logs?entity_type=timesheet_header&entity_id={header_id}",
        headers=HEADERS,
    ).json()["data"]
    actions = [row["action"] for row in trail]
    assert "timesheet.line_added" in actions, actions
    assert "timesheet.line_changed" in actions, actions

    changed = next(row for row in trail if row["action"] == "timesheet.line_changed")
    assert changed["detail"]["line_id"] == entry_id
    # the fields, not their values: a trail, not a second copy of the record
    assert changed["detail"]["fields"] == ["project_name_snapshot"]
    assert changed["detail"]["employee_id"] == employee_id

    removed = client.delete(f"/api/v1/timesheet-entries/{entry_id}", headers=HEADERS)
    assert removed.status_code == 204, removed.text
    trail = client.get(
        f"/api/v1/audit-logs?entity_type=timesheet_header&entity_id={header_id}",
        headers=HEADERS,
    ).json()["data"]
    assert "timesheet.line_removed" in [row["action"] for row in trail]


def test_a_machine_change_leaves_both_snapshots_in_the_trail() -> None:
    """The machine is the one rule the server enforces, and the only one that
    had no trail: a renamed state that broke a route could not be traced to
    the afternoon it was renamed. The PATCH now records before and after."""
    with make_client([]) as client:
        t = provision_tenant(client, company_name="Trail Co", email="admin@trail-co.example")
        admin = {"X-API-Key": t["plain_text_api_key"]}
        definition = next(d for d in client.get("/api/v1/object-type-definitions?entity_kind=builtin&object_type=expense_claim",
                                                headers=admin).json()["data"])
        machine = dict(definition["state_machine"])
        renamed = {**machine, "states": [_ZH_TEXT['TEXT_BC37A6110A07493F'] if s == "submitted" else s for s in machine["states"]],
                   "roles": {**(machine.get("roles") or {}), "submitted": _ZH_TEXT['TEXT_BC37A6110A07493F']},
                   "transitions": {(_ZH_TEXT['TEXT_BC37A6110A07493F'] if k == "submitted" else k): [_ZH_TEXT['TEXT_BC37A6110A07493F'] if v == "submitted" else v for v in vs]
                                   for k, vs in machine["transitions"].items()},
                   "editable_states": [_ZH_TEXT['TEXT_BC37A6110A07493F'] if s == "submitted" else s for s in machine.get("editable_states") or []]}
        r = client.patch(f"/api/v1/object-type-definitions/{definition['id']}", headers=admin, json={"state_machine": renamed})
        assert r.status_code == 200, r.text
        trail = client.get("/api/v1/audit-logs?entity_type=object_type_definition&action=rule.machine_changed", headers=admin).json()["data"]
        assert len(trail) == 1
        detail = trail[0]["detail"]
        assert detail["object_type"] == "expense_claim" and detail["version"] == definition["version"] + 1
        assert "submitted" in detail["before"]["states"] and _ZH_TEXT['TEXT_BC37A6110A07493F'] in detail["after"]["states"]
        # a PATCH that does not touch the machine writes no such line
        client.patch(f"/api/v1/object-type-definitions/{definition['id']}", headers=admin, json={"title": _ZH_TEXT['TEXT_5DFBE843E2E8CE0D']})
        assert len(client.get("/api/v1/audit-logs?entity_type=object_type_definition&action=rule.machine_changed",
                              headers=admin).json()["data"]) == 1
