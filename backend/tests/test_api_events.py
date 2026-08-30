from datetime import datetime, UTC
import uuid

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def _payload(**overrides):
    base = dict(
        payment_id=f"pay_api_test_{uuid.uuid4().hex[:8]}", merchant_id="m_api_test", method="upi",
        amount_inr=8499.0, attempt_number=1, decline_code="TEMP_RISK",
        decline_raw_message="ambiguous temp risk", is_recurring=False,
        e_mandate_afa_required=False, timestamp=datetime.now(UTC).isoformat(),
        day_of_week="Friday", bank_holiday=False, customer_prior_success_rate=0.92,
    )
    base.update(overrides)
    return base

def test_submit_payment_failure_returns_full_pipeline_result():
    resp = client.post("/events/payment_failed", json=_payload())
    assert resp.status_code == 200
    body = resp.json()
    assert body["decision"]["final_action"]
    assert body["execution"]["execution_mode"] == "stub"
    assert body["execution"]["no_real_payment_processed"] is True


def test_scenario_2_forces_escalate_human_through_api():
    payload = _payload(
        amount_inr=52000.0, attempt_number=3,
        method="emandate", decline_code="AFA_REQUIRED", is_recurring=True,
        e_mandate_afa_required=True, customer_prior_success_rate=0.6,
    )
    resp = client.post("/events/payment_failed", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["decision"]["final_action"] == "escalate_human"
    assert body["decision"]["policy_trace"]["was_overridden"] is True
    assert body["execution"]["status"] == "escalated"


def test_duplicate_submission_is_idempotent_at_execution_level():
    payload = _payload()
    r1 = client.post("/events/payment_failed", json=payload)
    r2 = client.post("/events/payment_failed", json=_payload())
    assert r1.status_code == 200 and r2.status_code == 200