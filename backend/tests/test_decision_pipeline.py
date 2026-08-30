from datetime import datetime, UTC
from unittest.mock import patch

import pytest

from app.db.session import SessionLocal
from app.db.models import PaymentEvent, Decision
from app.decision.ev_engine import EVEngine
from app.orchestration.decision_pipeline import DecisionOrchestrator


@pytest.fixture
def db_session():
    """Real DB session, but every test rolls back -- no persisted test data."""
    db = SessionLocal()
    yield db
    db.rollback()
    db.close()


@pytest.fixture(scope="module")
def ev_engine():
    """Loaded once for the whole test file -- same pattern as test_ev_engine.py."""
    return EVEngine()


@pytest.fixture
def orchestrator(ev_engine):
    return DecisionOrchestrator(ev_engine=ev_engine)


def _make_event(db_session, **overrides):
    defaults = dict(
        payment_id="pay_pipeline_test", merchant_id="merchant_pipeline_test",
        method="upi", amount_inr=8499.0, attempt_number=1,
        decline_code="TEMP_RISK", decline_raw_message="ambiguous temporary risk decline",
        is_recurring=False, e_mandate_afa_required=False,
        timestamp=datetime.now(UTC), day_of_week="Friday", bank_holiday=False,
        customer_prior_success_rate=0.92,
    )
    defaults.update(overrides)
    event = PaymentEvent(**defaults)
    db_session.add(event)
    db_session.flush()
    return event


def test_known_decline_code_uses_deterministic_path(orchestrator, db_session):
    event = _make_event(db_session, decline_code="TEMP_RISK")
    result = orchestrator.process_payment_failure(event, db_session)
    assert result.decision.cause_source == "deterministic"
    assert result.decision.cause_category == "temporary_risk_decline"


def test_unknown_decline_code_falls_through_to_llm(orchestrator, db_session):
    event = _make_event(
        db_session,
        payment_id="pay_pipeline_llm_test",
        decline_code="SOME_UNRECOGNIZED_CODE",
        decline_raw_message="the bank rejected this due to an unusual pattern",
    )
    with patch(
        "app.orchestration.decision_pipeline.classify_decline_message"
    ) as mock_classify:
        from app.perception.llm_classifier import ClassificationResult
        mock_classify.return_value = ClassificationResult(
            cause_category="bank_decline", confidence=0.7, rationale="mocked", cause_source="llm"
        )
        result = orchestrator.process_payment_failure(event, db_session)

    assert result.decision.cause_source == "llm"
    assert result.decision.cause_category == "bank_decline"
    mock_classify.assert_called_once()


def test_decision_row_links_to_payment_event(orchestrator, db_session):
    event = _make_event(db_session, payment_id="pay_pipeline_link_test")
    result = orchestrator.process_payment_failure(event, db_session)
    assert result.decision.payment_event_id == event.id


def test_ev_table_present_and_has_all_actions(orchestrator, db_session):
    event = _make_event(db_session, payment_id="pay_pipeline_ev_test")
    result = orchestrator.process_payment_failure(event, db_session)
    assert set(result.decision.ev_table.keys()) == {
        "retry_now", "retry_after_6h", "retry_after_24h", "notify_customer", "escalate_human"
    }


def test_policy_trace_present_and_records_ml_preferred(orchestrator, db_session):
    event = _make_event(db_session, payment_id="pay_pipeline_trace_test")
    result = orchestrator.process_payment_failure(event, db_session)
    assert "was_overridden" in result.decision.policy_trace
    assert "candidates" in result.decision.policy_trace
    assert len(result.decision.policy_trace["candidates"]) > 0


def test_high_value_afa_context_overridden_to_escalate(orchestrator, db_session):
    """Integration-level Scenario 2 check -- through the FULL pipeline,
    not just the policy engine in isolation (test_policy_engine.py already
    covers the policy engine directly; this confirms the orchestrator wires
    real DB-derived context correctly too)."""
    event = _make_event(
        db_session,
        payment_id="pay_pipeline_scenario2_test",
        amount_inr=52000.0,
        attempt_number=3,
        e_mandate_afa_required=True,
        is_recurring=True,
        decline_code="AFA_REQUIRED",
    )
    result = orchestrator.process_payment_failure(event, db_session)
    assert result.decision.final_action == "escalate_human"
    assert result.decision.policy_trace["was_overridden"] is True


def test_no_commit_happens_inside_orchestrator(orchestrator, db_session):
    """Confirms the orchestrator only flushes, never commits -- transaction
    ownership stays with the caller. We verify by checking the decision
    is NOT visible from a completely separate session before the outer
    fixture's rollback runs."""
    event = _make_event(db_session, payment_id="pay_pipeline_no_commit_test")
    result = orchestrator.process_payment_failure(event, db_session)
    decision_id = result.decision.id
    assert decision_id is not None  # flush assigned an id

    other_db = SessionLocal()
    try:
        found = other_db.query(Decision).filter(Decision.id == decision_id).first()
        assert found is None  # not committed, so invisible to a fresh session
    finally:
        other_db.close()