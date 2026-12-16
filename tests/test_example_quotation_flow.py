"""Offline walk-through: real dispatcher, service bundle and API, scripted model turns.

Run with: uv run --extra dev pytest -q -s tests/test_example_quotation_flow.py
"""

import json
import re
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from conftest import create, invite_member, provision_tenant

from app.services import provisioning
from app.services.flow_subscriptions import provision_flow_subscriptions
from flow_runner.adapter import RunResult
from flow_runner.bundles import BundleStore
from flow_runner.client import OryhClient, business_today
from flow_runner.dispatcher import Dispatcher
from scripts.import_skill import import_skill


DRIVER = "example-quotation-approval-flow"
EXAMPLE = Path(__file__).resolve().parents[1] / "examples/flow-runner" / DRIVER
BASE = "http://testserver/api/v1"
REVIEWER = "reviewer@example.test"
RULE = f"Only {REVIEWER} reviews each quotation. Mark it approved only after their explicit approval."


class LocalTransport:
    def __init__(self, client):
        self.client = client

    def request(self, method, url, *, headers, body, timeout):
        response = self.client.request(method, url, headers=headers, content=body)
        return response.status_code, response.content


class Replay:
    """Replay the two example writes from the installed SKILL.md, not an LLM evaluation."""

    def __init__(self, api, workspace):
        self.api = api
        self.bundles = BundleStore(workspace, transport=api.transport)
        self.turns = 0

    def get(self, path, **params):
        return self.api.call("GET", path, params=params)["data"]

    def run(self, request):
        self.turns += 1
        assert request.driver_skill == DRIVER and request.entity_type == "sales_quotation"
        assert request.queue_filter == {"status": "submitted"}
        bundle = self.bundles.ensure(request.base_url, request.api_key, request.tenant_id)
        skill = bundle.skill_path(DRIVER)
        assert (skill / "scripts/oryh_request.py").is_file()
        text = (skill / "SKILL.md").read_text()
        task_json, final_json = re.findall(r"```json\n(.*?)\n```", text, re.S)

        quote, = self.get("/sales-quotations", **request.queue_filter, without_open_todo=True,
                          order_by="submitted_at", page=1, size=1)
        assert quote["title"] == "Flow Runner lab"
        path = f"/sales-quotations/{quote['id']}"
        detail = self.get(path + "/detail")
        trail = sorted(detail["approval_records"], key=lambda fact: fact["sequence_no"])
        assert trail[0]["action"] == "submitted"
        tasks = self.get("/todos", entity_type=request.entity_type, entity_id=quote["id"])
        rule, = self.get("/business-rules", entity_kind="builtin", object_type=request.entity_type,
                         in_force_on=business_today().isoformat())
        assert rule["kind"] == "approval_flow" and rule["body"] == RULE
        reviewer, = self.get("/auth/users", status="active", keyword=REVIEWER)
        assert reviewer["employee_id"] != quote["employee_id"]
        role, = [row for row in self.get("/roles") if row["name"] == reviewer["role"]]
        assert "approval.record" in role["permissions"]
        task = json.loads(task_json)
        task.update(employee_id=reviewer["employee_id"], entity_id=quote["id"])
        task["metadata"].update(rule_code=rule["code"], rule_version=rule["version"])
        if self.turns == 1:
            assert not tasks and len(trail) == 1
            created = self.api.call("POST", "/todos", payload=task)["data"]
            assert created["status"] == "open"
            print("1. Submission found: one approval task assigned.")
        else:
            done, = tasks
            assert done["status"] == "completed" and done["metadata"] == task["metadata"]
            assert done["employee_id"] == reviewer["employee_id"]
            submission, decision = trail
            assert (decision["round_no"], decision["sequence_no"], decision["action"]) == (1, 2, "approved")
            assert decision["approver_id"] == done["completed_by"] == f"user:{reviewer['id']}"
            result = self.api.call("PATCH", path, payload=json.loads(final_json))
            assert result["data"]["status"] == "approved"
            print("4. Next pass: the recorded decision advances the quote to approved.")
        return RunResult(ok=True)


def test_example_quotation_flow(client, monkeypatch, tmp_path):
    # Isolate the example from any other drivers installed in a source checkout.
    monkeypatch.setattr(provisioning, "PRODUCT_SKILLS_DIR", tmp_path / "empty")
    workspace = provision_tenant(client)
    tenant_id = workspace["tenant"]["id"]
    key = workspace["plain_text_api_key"]
    admin = {"X-API-Key": key}
    with redirect_stdout(StringIO()):  # keep the test invitation out of the walkthrough
        reviewer = invite_member(client, admin, "reviewer", ["approval.record"],
                                 employee="Avery Reviewer", email=REVIEWER)
    seller = create(client, admin, "employees", name="Alex Seller")
    with client.session_factory() as db:
        skill = import_skill(db, tenant_id, EXAMPLE)
        assert skill.name == DRIVER and skill.required_capability == "quotation.advance"
        assert provision_flow_subscriptions(db, tenant_id) == 1
        assert provision_flow_subscriptions(db, tenant_id) == 0
        db.commit()

    api = OryhClient(BASE, key, LocalTransport(client))
    replay = Replay(api, tmp_path / "bundles")

    def poll():
        # A fresh dispatcher makes the subscription due without waiting five minutes.
        return Dispatcher(api, replay, tenant_id, BASE).poll_once()

    quote = create(client, admin, "sales-quotations", employee_id=seller["id"],
                   title="Flow Runner lab", quote_date=business_today().isoformat(),
                   items=[{"product_name_snapshot": "Lab kit", "quantity": 1, "unit_price": 100}])
    path = f"/sales-quotations/{quote['id']}"
    api.call("POST", path + "/submit")
    poll()
    assert replay.turns == 0
    print("0. No effective rule: no model turn.")
    api.call("POST", "/business-rules/publish", payload={
        "kind": "approval_flow", "entity_kind": "builtin", "object_type": "sales_quotation",
        "title": "Lab review", "body": RULE,
    })
    assert poll()[0]["items_advanced"] == 1
    poll()
    assert replay.turns == 1
    target = {"entity_type": "sales_quotation", "entity_id": quote["id"]}
    todo, = replay.get("/todos", **target)
    assert todo["employee_id"] == reviewer.employee_id and todo["todo_type"] == "approval"
    print("2. Repeat poll: still one task; no extra model turn.")

    response = client.post("/api/v1/approval-records", headers=reviewer, json={
        **target, "round_no": todo["metadata"]["round_no"],
        "sequence_no": todo["metadata"]["sequence_no"], "action": "approved",
    })
    assert response.status_code == 201, response.text
    assert response.json()["meta"]["completed_todo_ids"] == [todo["id"]]
    assert replay.get(path)["status"] == "submitted"
    print("3. Reviewer approved: task closed; quotation still submitted.")
    assert poll()[0]["items_advanced"] == 1
    poll()
    assert replay.turns == 2 and replay.get(path)["status"] == "approved"
    assert len(replay.get("/todos", **target)) == 1
    assert len(replay.get("/approval-records", **target)) == 2
