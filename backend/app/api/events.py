"""
POST /events/payment_failed -- thin HTTP adapter.
Translates the request into existing Perception->Decision->Policy->
Execution->Audit calls. No business logic lives here.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.audit.ledger import record_decision_made, record_execution_result
from app.db.models import PaymentEvent
from app.db.session import get_db
from app.execution.executor import Executor
from app.orchestration.decision_pipeline import DecisionOrchestrator
from app.schemas.events import PaymentFailedRequest, PaymentEventResponse
from app.schemas.decisions import DecisionResponse

router = APIRouter()

# Singletons, loaded once at import time -- same pattern as
# EVEngine (Phase 7) and DecisionOrchestrator (Phase 9): heavy
# resources (trained models) load once, reused across requests.
# Executor's idempotency store is therefore process-lifetime,
# matching its documented Phase 10 scope.
_orchestrator = DecisionOrchestrator()
_executor = Executor()


@router.post("/events/payment_failed")
def payment_failed(payload: PaymentFailedRequest, db: Session = Depends(get_db)):
    event = PaymentEvent(**payload.model_dump())
    db.add(event)
    db.flush()

    try:
        result = _orchestrator.process_payment_failure(event, db)
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Decision pipeline failed: {type(e).__name__}")

    decision = result.decision

    exec_result = _executor.execute(
        payment_id=event.payment_id,
        attempt_number=event.attempt_number,
        action=decision.final_action,
        amount_inr=float(event.amount_inr),
    )

    record_decision_made(db, decision.id, decision.final_action, decision.policy_trace["was_overridden"])
    record_execution_result(db, decision.id, exec_result)

    db.commit()  # API layer owns the transaction boundary
    db.refresh(decision)

    return {
        "payment_event": PaymentEventResponse.model_validate(event),
        "decision": DecisionResponse.model_validate(decision),
        "execution": {
            "execution_id": exec_result.execution_id,
            "action": exec_result.action,
            "execution_mode": exec_result.execution_mode.value,
            "status": exec_result.status.value,
            "idempotency_key": exec_result.idempotency_key,
            "message": exec_result.message,
            "external_api_called": exec_result.external_api_called,
            "no_real_payment_processed": exec_result.no_real_payment_processed,
        },
    }