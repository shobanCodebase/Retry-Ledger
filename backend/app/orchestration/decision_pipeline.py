"""
Decision orchestration -- ties Perception -> Decision -> Control together.

This is the ONLY place these layers are wired together. Each layer
(perception, decision/ev_engine, policy) remains independently testable
and independently unaware of the others -- the orchestrator is the
integration point, not a place for new business logic.
"""

from dataclasses import dataclass
from datetime import datetime, UTC

from sqlalchemy.orm import Session

from app.db.models import Decision, PaymentEvent
from app.decision.ev_engine import EVEngine
from app.perception.decline_table import resolve_decline_code
from app.perception.llm_classifier import classify_decline_message
from app.policy.engine import decide


@dataclass
class OrchestrationResult:
    payment_event: PaymentEvent
    decision: Decision


class DecisionOrchestrator:
    """
    Loads the EV engine once at construction (models loaded once,
    reused across requests) -- meant to be instantiated once at
    app startup and passed into request handlers, not re-created
    per request.
    """

    def __init__(self, ev_engine: EVEngine | None = None):
        self.ev_engine = ev_engine or EVEngine()

    def _resolve_cause(self, decline_code: str | None, decline_raw_message: str | None) -> tuple[str, float, str]:
        """Perception layer: deterministic lookup first, LLM fallback second.
        Returns (cause_category, confidence, cause_source)."""
        resolved = resolve_decline_code(decline_code)
        if resolved is not None:
            return resolved.cause_category, resolved.confidence, resolved.cause_source

        # deterministic table missed -- fall through to LLM, using whatever
        # raw message we have (or the code itself if no raw message given)
        message = decline_raw_message or decline_code or "no decline information provided"
        llm_result = classify_decline_message(message)
        return llm_result.cause_category, llm_result.confidence, llm_result.cause_source

    def _build_ev_context(self, payment_event: PaymentEvent, db: Session) -> dict:
        """Builds the context dict the EV engine's feature builder expects,
        plus the extra fields the policy engine needs (queried from history)."""
        recent_automated_retries = (
            db.query(Decision)
            .join(PaymentEvent)
            .filter(
                PaymentEvent.merchant_id == payment_event.merchant_id,
                Decision.final_action.in_(["retry_now", "retry_after_6h", "retry_after_24h"]),
            )
            .count()
        )

        prior_events_same_payment = (
            db.query(PaymentEvent)
            .filter(
                PaymentEvent.payment_id == payment_event.payment_id,
                PaymentEvent.id != payment_event.id,
            )
            .order_by(PaymentEvent.timestamp.desc())
            .first()
        )
        hours_since_last_attempt = None
        if prior_events_same_payment is not None:
            delta = payment_event.timestamp - prior_events_same_payment.timestamp
            hours_since_last_attempt = delta.total_seconds() / 3600.0

        already_executed = (
            db.query(Decision)
            .join(PaymentEvent)
            .filter(
                PaymentEvent.payment_id == payment_event.payment_id,
                PaymentEvent.attempt_number == payment_event.attempt_number,
            )
            .count()
            > 0
        )

        return {
            "method": payment_event.method,
            "decline_code": payment_event.decline_code,
            "day_of_week": payment_event.day_of_week,
            "amount_inr": float(payment_event.amount_inr),
            "attempt_number": payment_event.attempt_number,
            "customer_prior_success_rate": float(payment_event.customer_prior_success_rate),
            "is_recurring": payment_event.is_recurring,
            "e_mandate_afa_required": payment_event.e_mandate_afa_required,
            "bank_holiday": payment_event.bank_holiday,
            "merchant_recent_automated_retries": recent_automated_retries,
            "hours_since_last_attempt": hours_since_last_attempt,
            "recent_failure_rate": None,  # requires outcome history -- wired once Phase 11 audit/outcomes are populated in practice
            "already_executed_this_attempt": already_executed,
        }

    def process_payment_failure(self, payment_event: PaymentEvent, db: Session) -> OrchestrationResult:
        """
        Full pipeline: Perception -> Decision (EV) -> Control (policy) -> persist.
        Does NOT execute anything (Phase 10's executor is separate and comes
        after this returns) and does NOT commit the session -- the caller
        (API layer, Phase 10) owns the transaction boundary.
        """
        cause_category, cause_confidence, cause_source = self._resolve_cause(
            payment_event.decline_code, payment_event.decline_raw_message
        )

        ev_context = self._build_ev_context(payment_event, db)
        ev_table = self.ev_engine.score_actions(ev_context)
        ranked_actions = self.ev_engine.rank_actions(ev_context)

        policy_decision = decide(ev_context, ranked_actions)

        decision = Decision(
            payment_event_id=payment_event.id,
            cause_category=cause_category,
            cause_confidence=cause_confidence,
            cause_source=cause_source,
            ev_table=ev_table,
            ml_preferred_action=policy_decision.ml_preferred_action,
            final_action=policy_decision.final_action,
            policy_trace={"was_overridden": policy_decision.was_overridden, "candidates": policy_decision.trace},
            created_at=datetime.now(UTC),
        )
        db.add(decision)
        db.flush()  # assigns decision.id without committing -- caller controls commit

        return OrchestrationResult(payment_event=payment_event, decision=decision)