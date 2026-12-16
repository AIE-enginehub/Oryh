"""A single Northwind user submits and routes two quotations without approving."""

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.business_date import business_today
from app.core.config import settings
from app.models import BusinessRule, Invoice, User
from conftest import make_stack
from scripts.ensure_standalone_tenant import ensure_standalone_tenant


def boot(client: TestClient):
    with client.session_factory() as db:
        created = ensure_standalone_tenant(db)
    response = client.post("/api/v1/auth/login", json={
        "email": created["admin_email"], "password": created["admin_password"],
    })
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["data"]["session_token"]}


def test_one_person_can_route_but_does_not_approve(monkeypatch):
    monkeypatch.setattr(settings, "edition", "standalone")
    monkeypatch.setattr(settings, "standalone_seed_sample", True)
    with make_stack() as (client, _):
        headers = boot(client)
        client.cookies.clear()

        def call(method, path, **kwargs):
            response = client.request(method, "/api/v1/" + path, headers=headers, **kwargs)
            assert response.is_success, (path, response.status_code, response.text[:200])
            return response.json()["data"]

        def dashboard():
            return call("GET", "console/dashboard")["routing_trial"]

        identity = call("GET", "auth/me")
        trial = dashboard()
        assert trial["quotes"] == [] and trial["current"]["version"] == 1
        with client.session_factory() as db:
            assert len(db.scalars(select(User)).all()) == 1
        scope = dict(kind="approval_flow", entity_kind="builtin", object_type="sales_quotation")

        def effective(name):
            row, = call("GET", "business-rules", params={
                **scope, "name": name, "in_force_on": business_today().isoformat(),
            })
            return row

        standard = effective("default")
        first = effective("trial")
        assert first["code"] == trial["code"] != standard["code"]
        assert "Avery Reviewer (NW-004)" in first["body"]

        def route(n, person):
            rule = effective("trial")
            assert person in rule["body"]
            employee, = call("GET", "employees", params={"keyword": person})
            number = f"NW-ROUTE-{n}"
            q = call("POST", "sales-quotations", json={
                "employee_id": identity["employee_id"], "quote_number": number,
                "title": "Routing trial", "customer_name_snapshot": "Trial Customer",
                "quote_date": business_today().isoformat(), "currency": "USD",
                "items": [{"product_name_snapshot": "Trial kit", "quantity": 1, "unit_price": 100}],
            })
            assert q["quote_number"] == number
            path = "sales-quotations/" + q["id"]
            call("POST", path + "/submit", json={})
            assert dashboard()["quotes"][-1]["tasks"] == []
            task = dict(employee_id=employee["id"], entity_id=q["id"], entity_type="sales_quotation",
                        title="Review " + number, todo_type="approval",
                        metadata=dict(rule_code=rule["code"], rule_version=rule["version"], round_no=1, sequence_no=2))
            created = call("POST", "todos", json=task)
            assert call("POST", "todos", json=task)["id"] == created["id"]
            row = dashboard()["quotes"][-1]
            assert row["id"] == q["id"] and row["number"] == number and row["status"] == "submitted"
            assert row["currency"] == "USD" and row["amount"] == 100
            item, = row["tasks"]
            assert item["id"] == created["id"] and item["status"] == "open"
            assert item["recipient"] == person and item["employee_id"] == employee["id"]
            assert item["rule"] == {"version": n, "body": rule["body"]}
            assert [r["action"] for r in call("GET", path + "/detail")["approval_records"]] == ["submitted"]
            return row

        one = route(1, "Avery Reviewer")
        call("POST", "business-rules/publish", json={
            **scope, "name": "trial", "title": first["title"],
            "body": first["body"].replace("Avery Reviewer (NW-004)", "Blair Backup (NW-005)"),
        })
        two = route(2, "Blair Backup")
        assert dashboard()["quotes"] == [one, two]
        assert effective("default") == standard
        with client.session_factory() as db:
            assert ensure_standalone_tenant(db) is None
            assert db.scalar(select(BusinessRule.version).where(BusinessRule.code == "SALES-DISC-01")) == 1
        assert dashboard()["quotes"] == [one, two]
        with client.session_factory() as db:
            db.scalar(select(Invoice)).title = "Renamed invoice"
            db.commit()
        assert dashboard()["quotes"] == [one, two]
        assert "sample_invoice_id" not in call("GET", "console/dashboard")
        monkeypatch.setattr(settings, "edition", "cloud")
        assert "routing_trial" not in call("GET", "console/dashboard")


def test_empty_standalone_has_no_routing_exercise(monkeypatch):
    monkeypatch.setattr(settings, "edition", "standalone")
    monkeypatch.setattr(settings, "standalone_seed_sample", False)
    with make_stack() as (client, _):
        headers = boot(client)
        assert "routing_trial" not in client.get("/api/v1/console/dashboard", headers=headers).json()["data"]
        with client.session_factory() as db:
            assert not db.scalar(select(BusinessRule.id).filter_by(name="trial"))
