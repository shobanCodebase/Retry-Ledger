import uuid
from datetime import datetime, UTC

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_list_decisions_returns_paginated_structure():
    client.post("/events/payment_failed", json={
        "payment_id": f"pay_list_test_{uuid.uuid4().hex[:8]}", "merchant_id": "m_list_test", "method": "upi",
        "amount_inr": 1000.0, "attempt_number": 1, "decline_code": "TEMP_RISK",
        "decline_raw_message": "x", "is_recurring": False, "e_mandate_afa_required": False,
        "timestamp": datetime.now(UTC).isoformat(), "day_of_week": "Friday",
        "bank_holiday": False, "customer_prior_success_rate": 0.5,
    })
    resp = client.get("/decisions")
    assert resp.status_code == 200
    body = resp.json()
    assert "total" in body and "decisions" in body


def test_get_decision_detail_includes_audit_trail():
    payment_id = f"pay_detail_test_{uuid.uuid4().hex[:8]}"
    client.post("/events/payment_failed", json={
        "payment_id": payment_id, "merchant_id": "m_detail_test", "method": "upi",
        "amount_inr": 1000.0, "attempt_number": 1, "decline_code": "TEMP_RISK",
        "decline_raw_message": "x", "is_recurring": False, "e_mandate_afa_required": False,
        "timestamp": datetime.now(UTC).isoformat(), "day_of_week": "Friday",
        "bank_holiday": False, "customer_prior_success_rate": 0.5,
    })
    resp = client.get(f"/decisions/{payment_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["payment_event"]["payment_id"] == payment_id
    assert len(body["audit_trail"]) >= 2


def test_missing_payment_id_returns_404():
    resp = client.get("/decisions/pay_does_not_exist_xyz")
    assert resp.status_code == 404

def test_list_decisions_includes_payment_id_merchant_amount():
    payment_id = f"pay_list_fields_{uuid.uuid4().hex[:8]}"
    client.post("/events/payment_failed", json={
        "payment_id": payment_id, "merchant_id": "m_fields_test", "method": "upi",
        "amount_inr": 4321.50, "attempt_number": 1, "decline_code": "TEMP_RISK",
        "decline_raw_message": "x", "is_recurring": False, "e_mandate_afa_required": False,
        "timestamp": datetime.now(UTC).isoformat(), "day_of_week": "Friday",
        "bank_holiday": False, "customer_prior_success_rate": 0.5,
    })
    resp = client.get("/decisions", params={"merchant_id": "m_fields_test"})
    assert resp.status_code == 200
    body = resp.json()
    matching = [d for d in body["decisions"] if d["payment_id"] == payment_id]
    assert len(matching) == 1
    entry = matching[0]
    assert entry["merchant_id"] == "m_fields_test"
    assert entry["amount_inr"] == 4321.50


def test_list_decisions_existing_fields_still_present():
    resp = client.get("/decisions")
    assert resp.status_code == 200
    body = resp.json()
    assert body["decisions"], "expected at least one decision from prior tests"
    entry = body["decisions"][0]
    for field in ("id", "payment_event_id", "cause_category", "cause_confidence",
                  "cause_source", "ev_table", "ml_preferred_action", "final_action",
                  "policy_trace", "created_at"):
        assert field in entry


def test_list_decisions_pagination_still_works():
    resp = client.get("/decisions", params={"limit": 1, "offset": 0})
    assert resp.status_code == 200
    body = resp.json()
    assert body["limit"] == 1
    assert len(body["decisions"]) <= 1


def test_list_decisions_final_action_filter_still_works():
    resp = client.get("/decisions", params={"final_action": "escalate_human"})
    assert resp.status_code == 200
    body = resp.json()
    for d in body["decisions"]:
        assert d["final_action"] == "escalate_human"


def test_list_decisions_returned_payment_id_works_with_detail_endpoint():
    payment_id = f"pay_list_to_detail_{uuid.uuid4().hex[:8]}"
    client.post("/events/payment_failed", json={
        "payment_id": payment_id, "merchant_id": "m_chain_test", "method": "upi",
        "amount_inr": 999.0, "attempt_number": 1, "decline_code": "TEMP_RISK",
        "decline_raw_message": "x", "is_recurring": False, "e_mandate_afa_required": False,
        "timestamp": datetime.now(UTC).isoformat(), "day_of_week": "Friday",
        "bank_holiday": False, "customer_prior_success_rate": 0.5,
    })
    list_resp = client.get("/decisions", params={"merchant_id": "m_chain_test"})
    entry = next(d for d in list_resp.json()["decisions"] if d["payment_id"] == payment_id)

    detail_resp = client.get(f"/decisions/{entry['payment_id']}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["payment_event"]["payment_id"] == payment_id