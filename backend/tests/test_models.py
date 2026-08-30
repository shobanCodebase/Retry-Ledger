from datetime import datetime, timezone

from app.db.models import PaymentEvent, Decision
from app.db.session import SessionLocal


def test_create_payment_event_and_decision():
    db = SessionLocal()
    try:
        event = PaymentEvent(
            payment_id="pay_test_001",
            merchant_id="merchant_test",
            method="upi",
            amount_inr=8499.00,
            attempt_number=1,
            decline_code="TEMPORARY_DECLINE",
            decline_raw_message="ambiguous temporary/risk decline",
            is_recurring=False,
            e_mandate_afa_required=False,
            timestamp=datetime.now(timezone.utc),
            day_of_week="Friday",
            bank_holiday=False,
            customer_prior_success_rate=0.92,
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        assert event.id is not None

        decision = Decision(
            payment_event_id=event.id,
            cause_category="temporary_risk_decline",
            cause_confidence=0.85,
            cause_source="deterministic",
            ev_table={"retry_now": 1200.5, "escalate_human": -50.0},
            ml_preferred_action="retry_now",
            final_action="retry_now",
            policy_trace={"checks": [{"rule": "max_retries", "allowed": True}]},
        )
        db.add(decision)
        db.commit()
        db.refresh(decision)

        assert decision.id is not None
        assert decision.payment_event.payment_id == "pay_test_001"

    finally:
        # cleanup: remove test rows so repeated test runs stay idempotent
        db.query(Decision).filter(Decision.payment_event_id == event.id).delete()
        db.query(PaymentEvent).filter(PaymentEvent.id == event.id).delete()
        db.commit()
        db.close()