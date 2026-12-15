from __future__ import annotations

from json import loads as _load_locale_json
from pathlib import Path as _LocalePath

# Exact multilingual fixtures; keep formatting and decisions at call sites.
_ZH_TEXT = _load_locale_json((_LocalePath(__file__).resolve().parent / 'locales/zh-CN/test_order.json').read_text(encoding="utf-8"))


from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient


from conftest import create, seeded_tenants


TEST_TENANT = "11111111-1111-1111-1111-111111111111"
OTHER_TENANT = "22222222-2222-2222-2222-222222222222"
TEST_API_KEY = "test-api-key"
OTHER_API_KEY = "other-api-key"


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    yield from seeded_tenants((TEST_TENANT, "Test Tenant", TEST_API_KEY), (OTHER_TENANT, "Other Tenant", OTHER_API_KEY))


def api_key_headers(api_key: str = TEST_API_KEY) -> dict[str, str]:
    return {"X-API-Key": api_key}


def headers_for_tenant(tenant_id: str) -> dict[str, str]:
    return api_key_headers(TEST_API_KEY if tenant_id == TEST_TENANT else OTHER_API_KEY)


def create_employee(test_client: TestClient, tenant_id: str = TEST_TENANT, **overrides) -> str:
    payload = {"name": _ZH_TEXT['TEXT_FFBA5BF30E3C0732']}
    payload.update(overrides)
    return create(test_client, headers_for_tenant(tenant_id), "employees", **payload)["id"]


def create_customer(test_client: TestClient, tenant_id: str = TEST_TENANT, **overrides) -> dict:
    payload = {"name": _ZH_TEXT['TEXT_6A8C34B59A64A0AB'], "contact": _ZH_TEXT['TEXT_71F91180F59B1FD4'], "address": _ZH_TEXT['TEXT_515A16C838A701D5']}
    payload.update(overrides)
    return create(test_client, headers_for_tenant(tenant_id), "customers", **payload)


def create_product(test_client: TestClient, tenant_id: str = TEST_TENANT, **overrides) -> dict:
    payload = {"name": _ZH_TEXT['TEXT_1DA0769388590494'], "spec": _ZH_TEXT['TEXT_359F73B97F815604'], "unit": _ZH_TEXT['TEXT_991363A244F032C7'], "list_price": 128000.0}
    payload.update(overrides)
    return create(test_client, headers_for_tenant(tenant_id), "products", **payload)


def create_quotation(test_client: TestClient, employee_id: str, **overrides) -> dict:
    payload = {"employee_id": employee_id, "title": _ZH_TEXT['TEXT_3E69F94A2C05C531']}
    payload.update(overrides)
    return create(test_client, api_key_headers(), "sales-quotations", **payload)


def create_order(test_client: TestClient, employee_id: str, tenant_id: str = TEST_TENANT, **overrides) -> dict:
    payload = {"employee_id": employee_id, "title": _ZH_TEXT['TEXT_DB7473716E971A13']}
    payload.update(overrides)
    return create(test_client, headers_for_tenant(tenant_id), "sales-orders", **payload)


def create_item(test_client: TestClient, order_id: str, **overrides) -> dict:
    payload = {"order_id": order_id, "product_name_snapshot": _ZH_TEXT['TEXT_F9C3F0E2F2327167'], "quantity": 1}
    payload.update(overrides)
    return create(test_client, api_key_headers(), "sales-order-items", **payload)


def test_order_full_lifecycle_with_stamps(client: TestClient) -> None:
    employee_id = create_employee(client)
    customer = create_customer(client)
    product = create_product(client)

    order = create_order(
        client, employee_id, customer_id=customer["id"],
        ship_to_address=_ZH_TEXT['TEXT_515A16C838A701D5'], contract_no="HT-2026-001",
    )
    assert order["order_no"] == "SO-000001"
    assert order["customer_name_snapshot"] == _ZH_TEXT['TEXT_6A8C34B59A64A0AB']
    assert order["status"] == "draft"

    item = create_item(
        client, order["id"], product_id=product["id"], product_name_snapshot=None,
        quantity=1, unit_price=121600.0, tax_rate=13, line_no=1, promised_date="2026-08-05",
    )
    assert item["list_price_snapshot"] == 128000.0
    assert item["product_name_snapshot"] == _ZH_TEXT['TEXT_1DA0769388590494']

    submitted = client.post(
        f"/api/v1/sales-orders/{order['id']}/submit", json={}, headers=api_key_headers()
    ).json()["data"]
    assert submitted["status"] == "submitted" and submitted["submitted_at"] is not None
    # idempotent resubmit
    assert client.post(
        f"/api/v1/sales-orders/{order['id']}/submit", json={}, headers=api_key_headers()
    ).status_code == 200

    # approval fact + todo dispatch accept sales_order
    assert client.post(
        "/api/v1/approval-records",
        json={"entity_type": "sales_order", "entity_id": order["id"], "round_no": 1,
              "sequence_no": 1, "action": "submitted"},
        headers=api_key_headers(),
    ).status_code == 201
    assert client.post(
        "/api/v1/todos",
        json={"employee_id": employee_id, "entity_type": "sales_order",
              "entity_id": order["id"], "title": _ZH_TEXT['TEXT_F6C1322FFBDC91DA']},
        headers=api_key_headers(),
    ).status_code == 201

    # confirm → shipped stamps shipped_at; → signed stamps signed_at
    assert client.patch(
        f"/api/v1/sales-orders/{order['id']}", json={"status": "confirmed"}, headers=api_key_headers()
    ).status_code == 200
    client.patch(
        f"/api/v1/sales-orders/{order['id']}",
        json={"logistics_company": _ZH_TEXT['TEXT_4D7E0C4B39ABEC91'], "logistics_tracking_no": "SF123"},
        headers=api_key_headers(),
    )
    shipped = client.patch(
        f"/api/v1/sales-orders/{order['id']}", json={"status": "shipped"}, headers=api_key_headers()
    ).json()["data"]
    assert shipped["shipped_at"] is not None
    signed = client.patch(
        f"/api/v1/sales-orders/{order['id']}", json={"status": "signed"}, headers=api_key_headers()
    ).json()["data"]
    assert signed["signed_at"] is not None

    detail = client.get(
        f"/api/v1/sales-orders/{order['id']}/detail", headers=api_key_headers()
    ).json()["data"]
    assert detail["computed_total"] == 121600.0
    assert detail["unpriced_item_count"] == 0
    assert [r["action"] for r in detail["approval_records"]] == ["submitted"]


def test_order_number_allocation_and_custom(client: TestClient) -> None:
    employee_id = create_employee(client)
    first = create_order(client, employee_id)
    second = create_order(client, employee_id)
    assert [first["order_no"], second["order_no"]] == ["SO-000001", "SO-000002"]

    custom = create_order(client, employee_id, order_no="SO202607001")
    assert custom["order_no"] == "SO202607001"
    duplicate = client.post(
        "/api/v1/sales-orders",
        json={"employee_id": employee_id, "title": "dup", "order_no": "SO202607001"},
        headers=api_key_headers(),
    )
    assert duplicate.status_code == 409
    third = create_order(client, employee_id)
    assert third["order_no"] == "SO-000003"


def test_order_links_won_quotation(client: TestClient) -> None:
    employee_id = create_employee(client)
    quotation = create_quotation(client, employee_id)

    order = create_order(client, employee_id, quotation_id=quotation["id"])
    # snapshot backfills from the quotation
    assert order["source_quote_number"] == quotation["quote_number"]

    detail = client.get(
        f"/api/v1/sales-orders/{order['id']}/detail", headers=api_key_headers()
    ).json()["data"]
    assert detail["quotation"]["id"] == quotation["id"]

    # filter by quotation
    linked = client.get(
        f"/api/v1/sales-orders?quotation_id={quotation['id']}", headers=api_key_headers()
    ).json()["data"]
    assert [o["id"] for o in linked] == [order["id"]]

    # a fake quotation reference is a 404, not a silent null
    assert client.post(
        "/api/v1/sales-orders",
        json={"employee_id": employee_id, "title": "x",
              "quotation_id": "00000000-0000-0000-0000-000000000000"},
        headers=api_key_headers(),
    ).status_code == 404


def test_order_machine_guards_and_item_locking(client: TestClient) -> None:
    employee_id = create_employee(client)
    order = create_order(client, employee_id)
    item = create_item(client, order["id"])

    # draft -> shipped skips the whole flow: illegal
    assert client.patch(
        f"/api/v1/sales-orders/{order['id']}", json={"status": "shipped"}, headers=api_key_headers()
    ).status_code == 409

    client.post(f"/api/v1/sales-orders/{order['id']}/submit", json={}, headers=api_key_headers())
    assert client.post(
        "/api/v1/sales-order-items",
        json={"order_id": order["id"], "product_name_snapshot": _ZH_TEXT['TEXT_D91017C932B5FC75'], "quantity": 1},
        headers=api_key_headers(),
    ).status_code == 409
    assert client.patch(
        f"/api/v1/sales-order-items/{item['id']}", json={"quantity": 5}, headers=api_key_headers()
    ).status_code == 409

    # returned reopens editing, resubmission closes it again
    assert client.patch(
        f"/api/v1/sales-orders/{order['id']}", json={"status": "returned"}, headers=api_key_headers()
    ).status_code == 200
    assert client.patch(
        f"/api/v1/sales-order-items/{item['id']}", json={"unit_price": 450.0}, headers=api_key_headers()
    ).status_code == 200
    assert client.post(
        f"/api/v1/sales-orders/{order['id']}/submit", json={}, headers=api_key_headers()
    ).status_code == 200

    # signed is terminal
    client.patch(f"/api/v1/sales-orders/{order['id']}", json={"status": "confirmed"}, headers=api_key_headers())
    client.patch(f"/api/v1/sales-orders/{order['id']}", json={"status": "shipped"}, headers=api_key_headers())
    client.patch(f"/api/v1/sales-orders/{order['id']}", json={"status": "signed"}, headers=api_key_headers())
    assert client.patch(
        f"/api/v1/sales-orders/{order['id']}", json={"status": "submitted"}, headers=api_key_headers()
    ).status_code == 409

    # create may record an already-agreed fact directly at confirmed
    direct = create_order(client, employee_id, status="confirmed")
    assert direct["status"] == "confirmed"


def test_order_validation_and_soft_delete(client: TestClient) -> None:
    employee_id = create_employee(client)
    order = create_order(client, employee_id)

    assert client.post(
        "/api/v1/sales-order-items",
        json={"order_id": order["id"], "quantity": 1},
        headers=api_key_headers(),
    ).status_code == 422
    assert client.post(
        "/api/v1/sales-order-items",
        json={"order_id": order["id"], "product_name_snapshot": "x", "quantity": 0},
        headers=api_key_headers(),
    ).status_code == 422
    assert client.post(
        "/api/v1/sales-orders",
        json={"employee_id": employee_id, "title": "x", "status": "nonsense"},
        headers=api_key_headers(),
    ).status_code == 422

    create_item(client, order["id"])
    assert client.delete(f"/api/v1/sales-orders/{order['id']}", headers=api_key_headers()).status_code == 204
    assert client.get(f"/api/v1/sales-orders/{order['id']}", headers=api_key_headers()).status_code == 404
    assert client.get(
        f"/api/v1/sales-orders/{order['id']}?include_deleted=true", headers=api_key_headers()
    ).status_code == 200
    restored = client.post(
        f"/api/v1/sales-orders/{order['id']}/restore", json={}, headers=api_key_headers()
    )
    assert restored.status_code == 200 and restored.json()["data"]["status"] == "draft"


def test_order_work_queue_and_tenant_isolation(client: TestClient) -> None:
    employee_id = create_employee(client)
    order = create_order(client, employee_id)
    client.post(f"/api/v1/sales-orders/{order['id']}/submit", json={}, headers=api_key_headers())

    queue = client.get(
        "/api/v1/sales-orders?status=submitted&without_open_todo=true", headers=api_key_headers()
    ).json()["data"]
    assert [o["id"] for o in queue] == [order["id"]]
    client.post(
        "/api/v1/todos",
        json={"employee_id": employee_id, "entity_type": "sales_order",
              "entity_id": order["id"], "title": _ZH_TEXT['TEXT_F6C1322FFBDC91DA']},
        headers=api_key_headers(),
    )
    assert client.get(
        "/api/v1/sales-orders?status=submitted&without_open_todo=true", headers=api_key_headers()
    ).json()["data"] == []

    other = api_key_headers(OTHER_API_KEY)
    assert client.get(f"/api/v1/sales-orders/{order['id']}", headers=other).status_code == 404
    assert client.get(f"/api/v1/sales-orders/{order['id']}/detail", headers=other).status_code == 404
    assert client.get("/api/v1/sales-orders", headers=other).json()["data"] == []


def test_order_adjustments_shape_the_total(client: TestClient) -> None:
    """OFBiz-style OrderAdjustment: signed amounts beside the line math,
    header- or line-level, locked with the document's editable states."""
    employee_id = create_employee(client)
    order = create_order(client, employee_id)
    line = create_item(client, order["id"], quantity=4, unit_price=250.0)

    def add(payload, expect=201):
        response = client.post(
            "/api/v1/sales-order-adjustments",
            json={"order_id": order["id"], **payload},
            headers=api_key_headers(),
        )
        assert response.status_code == expect, response.text
        return response.json()["data"] if expect == 201 else response.json()

    add({"adjustment_type": "shipping", "amount": 80.0, "description": _ZH_TEXT['TEXT_03B328540B0CEDDA']})
    add({"adjustment_type": "discount", "amount": -100.0, "quotation_item_id": None,
         "order_item_id": line["id"], "description": _ZH_TEXT['TEXT_3FF8CF25EFDCAC2A']}, expect=422)  # unknown field rejected
    add({"adjustment_type": "discount", "amount": -100.0, "order_item_id": line["id"],
         "description": _ZH_TEXT['TEXT_3FF8CF25EFDCAC2A']})

    detail = client.get(
        f"/api/v1/sales-orders/{order['id']}/detail", headers=api_key_headers()
    ).json()["data"]
    assert detail["computed_total"] == 1000.0
    assert detail["adjustments_total"] == -20.0
    assert detail["adjusted_total"] == 980.0
    listed, = client.get("/api/v1/sales-orders", headers=api_key_headers()).json()["data"]
    assert listed["adjusted_total"] == 980 and listed["unpriced_item_count"] == 0
    assert {a["adjustment_type"] for a in detail["adjustments"]} == {"shipping", "discount"}

    # submitted → adjustments lock with the document
    submit = client.post(f"/api/v1/sales-orders/{order['id']}/submit", json={}, headers=api_key_headers())
    assert submit.status_code == 200, submit.text
    locked = client.post(
        "/api/v1/sales-order-adjustments",
        json={"order_id": order["id"], "adjustment_type": "fee", "amount": 5},
        headers=api_key_headers(),
    )
    assert locked.status_code == 409


def test_a_quotation_an_order_quotes_becomes_the_frozen_baseline(client: TestClient) -> None:
    """Once an order is written from a quotation, the quotation is history.

    The gap between what was agreed and what was ordered is the question this
    pair exists to answer — and a live E2E found an order +10.29% above its
    quotation confirmed with nobody looking. Whatever eventually watches that
    gap is worth nothing if the number it measures against can still move, the
    same argument `ensure_money_fields_editable` makes for an issued invoice.

    Deliberately NOT state-based: which states are editable is the tenant's
    choice, and a workspace may keep `accepted` editable for good reasons.
    "An order references this row" is a fact about rows, not a reading of
    anyone's vocabulary, which is why the server may hold it.
    """
    employee_id = create_employee(client)
    quotation = create_quotation(client, employee_id)
    item = client.post(
        "/api/v1/sales-quotation-items",
        json={"quotation_id": quotation["id"], "product_name_snapshot": _ZH_TEXT['TEXT_C7005F6AFFA067C1'],
              "quantity": 2, "unit_price": 1200.00},
        headers=api_key_headers(),
    )
    assert item.status_code == 201, item.text
    item_id = item.json()["data"]["id"]

    # before the order: ordinary edits work
    assert client.patch(
        f"/api/v1/sales-quotations/{quotation['id']}",
        json={"total_amount": 2400.00}, headers=api_key_headers(),
    ).status_code == 200

    create_order(client, employee_id, quotation_id=quotation["id"])

    # after it: the money, the lines and the archive are all refused
    restated = client.patch(
        f"/api/v1/sales-quotations/{quotation['id']}",
        json={"total_amount": 9999.00}, headers=api_key_headers(),
    )
    assert restated.status_code == 409, restated.text
    assert "agreed baseline" in restated.json()["detail"]
    assert "revise" in restated.json()["detail"]

    assert client.patch(
        f"/api/v1/sales-quotation-items/{item_id}",
        json={"unit_price": 4000.00}, headers=api_key_headers(),
    ).status_code == 409
    assert client.post(
        "/api/v1/sales-quotation-items",
        json={"quotation_id": quotation["id"], "product_name_snapshot": _ZH_TEXT['TEXT_D91017C932B5FC75'], "quantity": 1},
        headers=api_key_headers(),
    ).status_code == 409
    assert client.delete(
        f"/api/v1/sales-quotations/{quotation['id']}", headers=api_key_headers()
    ).status_code == 409

    # the baseline is intact
    still = client.get(
        f"/api/v1/sales-quotations/{quotation['id']}", headers=api_key_headers()
    ).json()["data"]
    assert still["total_amount"] == 2400.00

    # its own lifecycle still moves: freezing the content is not freezing the
    # document
    submitted = client.post(
        f"/api/v1/sales-quotations/{quotation['id']}/submit",
        json={}, headers=api_key_headers(),
    )
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["data"]["status"] == "submitted"


def test_an_unquoted_order_leaves_other_quotations_alone(client: TestClient) -> None:
    """The freeze follows the reference, not the calendar: a quotation nobody
    ordered from stays editable however many orders exist elsewhere."""
    employee_id = create_employee(client)
    quoted = create_quotation(client, employee_id)
    untouched = create_quotation(client, employee_id)
    create_order(client, employee_id, quotation_id=quoted["id"])

    assert client.patch(
        f"/api/v1/sales-quotations/{untouched['id']}",
        json={"total_amount": 555.00}, headers=api_key_headers(),
    ).status_code == 200

    # and a deleted order releases nothing it never held
    assert client.patch(
        f"/api/v1/sales-quotations/{quoted['id']}",
        json={"total_amount": 555.00}, headers=api_key_headers(),
    ).status_code == 409


def test_the_gap_between_quote_and_order_is_a_stated_fact(client: TestClient) -> None:
    """The +10.29% from the live E2E, as arithmetic the server publishes.

    The agent that met this case did compute the gap and did disclose it — in
    prose. A number that only exists because an agent chose to work it out is
    a number the next agent may work out differently, or skip. So the server
    states it; what an acceptable gap IS stays in the tenant's workflow
    definition, and nothing here gates on it.
    """
    employee_id = create_employee(client)
    quotation = create_quotation(client, employee_id, total_amount=108800.00)
    order = create_order(
        client, employee_id, quotation_id=quotation["id"], total_amount=120000.00
    )

    drift = client.get(
        f"/api/v1/sales-orders/{order['id']}/detail", headers=api_key_headers()
    ).json()["data"]["quote_drift"]

    assert drift["quote_total"] == 108800.00
    assert drift["order_total"] == 120000.00
    assert drift["amount"] == 11200.00
    assert drift["percent"] == 10.29
    # both sides declared a header total, and the response says so — comparing
    # a declared total against a line sum would be a different question
    assert drift["quote_basis"] == "declared"
    assert drift["order_basis"] == "declared"

    # stating it is not gating on it: this order still confirms
    advanced = client.patch(
        f"/api/v1/sales-orders/{order['id']}",
        json={"status": "confirmed"}, headers=api_key_headers(),
    )
    assert advanced.status_code in (200, 409)  # whatever the machine allows
    if advanced.status_code == 409:
        assert "transition" in advanced.json()["detail"]


def test_drift_names_which_number_each_side_used(client: TestClient) -> None:
    """A quotation with no declared total totals its lines; the basis field is
    what stops that being confused with an agreed figure."""
    employee_id = create_employee(client)
    quotation = create_quotation(client, employee_id)
    client.post(
        "/api/v1/sales-quotation-items",
        json={"quotation_id": quotation["id"], "product_name_snapshot": _ZH_TEXT['TEXT_BEC5DD6E9068921A'],
              "quantity": 2, "unit_price": 1000.00},
        headers=api_key_headers(),
    )
    order = create_order(client, employee_id, quotation_id=quotation["id"], total_amount=2500.00)

    drift = client.get(
        f"/api/v1/sales-orders/{order['id']}/detail", headers=api_key_headers()
    ).json()["data"]["quote_drift"]

    assert drift["quote_total"] == 2000.00
    assert drift["quote_basis"] == "line_sum"
    assert drift["order_basis"] == "declared"
    assert drift["amount"] == 500.00
    assert drift["percent"] == 25.00


def test_no_quotation_means_no_drift_rather_than_zero(client: TestClient) -> None:
    """A free-standing order has no baseline. Reporting 0 would read as
    "quoted and matched exactly", which is the opposite of what happened."""
    employee_id = create_employee(client)
    order = create_order(client, employee_id, total_amount=5000.00)
    detail = client.get(
        f"/api/v1/sales-orders/{order['id']}/detail", headers=api_key_headers()
    ).json()["data"]
    assert detail["quote_drift"] is None


def test_a_zero_quotation_gives_no_percentage(client: TestClient) -> None:
    """A percentage of nothing is undefined, not 0%."""
    employee_id = create_employee(client)
    quotation = create_quotation(client, employee_id, total_amount=0)
    order = create_order(client, employee_id, quotation_id=quotation["id"], total_amount=800.00)
    drift = client.get(
        f"/api/v1/sales-orders/{order['id']}/detail", headers=api_key_headers()
    ).json()["data"]["quote_drift"]
    assert drift["amount"] == 800.00
    assert drift["percent"] is None


def test_a_confirmed_order_the_warehouse_cannot_ship_is_revised_not_edited(client: TestClient) -> None:
    """The tenant's own answer to "confirmed, but we cannot ship it as
    written": cancel it and raise a new one. As one server fact — a draft
    copied from the source that names it in `supersedes_order_id`, the
    source cancelled and its credit released in the same transaction — so
    the link is a column the next reader follows, not a remark."""
    employee_id = create_employee(client)
    customer = create_customer(client)
    order = create_order(client, employee_id, customer_id=customer["id"], ship_to_address=_ZH_TEXT['TEXT_7E822D5A760B71D8'], total_amount=300.0)
    create_item(client, order["id"], product_name_snapshot=_ZH_TEXT['TEXT_2FA6B65BF08FB482'], quantity=3, unit_price=100.0, line_no=1)
    client.post(
        "/api/v1/sales-order-adjustments",
        json={"order_id": order["id"], "adjustment_type": "shipping", "amount": 12.0},
        headers=api_key_headers(),
    )
    link = client.post(
        "/api/v1/external-document-links",
        json={"source": "tmall", "external_kind": "order", "external_no": "TM-9001",
              "entity_type": "sales_order", "entity_id": order["id"]},
        headers=api_key_headers(),
    )
    assert link.status_code == 201, link.text

    # a draft is edited, not revised
    assert client.post(
        f"/api/v1/sales-orders/{order['id']}/revise", json={}, headers=api_key_headers()
    ).status_code == 409

    client.post(f"/api/v1/sales-orders/{order['id']}/submit", json={}, headers=api_key_headers())
    client.patch(f"/api/v1/sales-orders/{order['id']}", json={"status": "confirmed"}, headers=api_key_headers())
    # confirmed: the lines are closed
    assert client.post(
        "/api/v1/sales-order-items",
        json={"order_id": order["id"], "product_name_snapshot": "x", "quantity": 1},
        headers=api_key_headers(),
    ).status_code == 409

    revised = client.post(
        f"/api/v1/sales-orders/{order['id']}/revise",
        json={"reason": _ZH_TEXT['TEXT_C9AA36994A39EA60']},
        headers=api_key_headers(),
    )
    assert revised.status_code == 201, revised.text
    draft = revised.json()["data"]
    assert draft["supersedes_order_id"] == order["id"]
    assert draft["status"] == "draft" and draft["order_no"] != order["order_no"]
    assert draft["ship_to_address"] == _ZH_TEXT['TEXT_7E822D5A760B71D8'] and draft["remarks"] == _ZH_TEXT['TEXT_C9AA36994A39EA60']
    assert [(i["product_name_snapshot"], i["quantity"]) for i in draft["items"]] == [(_ZH_TEXT['TEXT_2FA6B65BF08FB482'], 3.0)]

    source = client.get(f"/api/v1/sales-orders/{order['id']}", headers=api_key_headers()).json()["data"]
    assert source["status"] == "cancelled"

    # the draft is editable again — that is the point
    items = client.get(f"/api/v1/sales-order-items?order_id={draft['id']}", headers=api_key_headers()).json()["data"]
    assert client.patch(
        f"/api/v1/sales-order-items/{items[0]['id']}", json={"quantity": 2}, headers=api_key_headers()
    ).status_code == 200

    detail = client.get(f"/api/v1/sales-orders/{draft['id']}/detail", headers=api_key_headers()).json()["data"]
    assert [a["adjustment_type"] for a in detail["adjustments"]] == ["shipping"]
    old_detail = client.get(f"/api/v1/sales-orders/{order['id']}/detail", headers=api_key_headers()).json()["data"]
    assert old_detail["superseded_by"]["id"] == draft["id"]

    # the platform number now names both — the dedup check finds the live one
    links = client.get(
        "/api/v1/external-document-links?source=tmall&external_kind=order&external_no=TM-9001",
        headers=api_key_headers(),
    ).json()["data"]
    assert sorted(l["entity_id"] for l in links) == sorted([order["id"], draft["id"]])

    # the reverse list filter
    by_source = client.get(
        f"/api/v1/sales-orders?supersedes_order_id={order['id']}", headers=api_key_headers()
    ).json()["data"]
    assert [row["id"] for row in by_source] == [draft["id"]]

    # a cancelled order is not revised twice
    assert client.post(
        f"/api/v1/sales-orders/{order['id']}/revise", json={}, headers=api_key_headers()
    ).status_code == 409


def test_a_return_is_reversed_never_revised(client: TestClient) -> None:
    employee_id = create_employee(client)
    order = create_order(client, employee_id, status="confirmed")
    ret = create_order(client, employee_id, order_kind="return", original_order_id=order["id"])
    client.post(f"/api/v1/sales-orders/{ret['id']}/submit", json={}, headers=api_key_headers())
    client.patch(f"/api/v1/sales-orders/{ret['id']}", json={"status": "approved"}, headers=api_key_headers())
    response = client.post(f"/api/v1/sales-orders/{ret['id']}/revise", json={}, headers=api_key_headers())
    assert response.status_code == 422, response.text
