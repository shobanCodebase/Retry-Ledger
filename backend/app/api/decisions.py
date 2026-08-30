from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.audit.ledger import get_audit_trail
from app.db.models import Decision, PaymentEvent
from app.db.session import get_db
from app.schemas.decisions import DecisionResponse

router = APIRouter()


@router.get("/decisions")
def list_decisions(
    merchant_id: str | None = None,
    final_action: str | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Decision)
        .join(PaymentEvent)
        .options(joinedload(Decision.payment_event))
    )
    if merchant_id:
        query = query.filter(PaymentEvent.merchant_id == merchant_id)
    if final_action:
        query = query.filter(Decision.final_action == final_action)

    total = query.count()
    decisions = query.order_by(Decision.created_at.desc()).offset(offset).limit(limit).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "decisions": [
            {
                **DecisionResponse.model_validate(d).model_dump(),
                "payment_id": d.payment_event.payment_id,
                "merchant_id": d.payment_event.merchant_id,
                "amount_inr": float(d.payment_event.amount_inr),
            }
            for d in decisions
        ],
    }


@router.get("/decisions/{payment_id}")
def get_decision_detail(payment_id: str, db: Session = Depends(get_db)):
    event = db.query(PaymentEvent).filter(PaymentEvent.payment_id == payment_id).first()
    if event is None:
        raise HTTPException(status_code=404, detail=f"No payment event found for payment_id={payment_id!r}")

    decision = (
        db.query(Decision)
        .filter(Decision.payment_event_id == event.id)
        .order_by(Decision.created_at.desc())
        .first()
    )
    if decision is None:
        raise HTTPException(status_code=404, detail=f"No decision found for payment_id={payment_id!r}")

    audit_entries = get_audit_trail(db, "decision", decision.id)

    return {
        "payment_event": {
            "payment_id": event.payment_id,
            "merchant_id": event.merchant_id,
            "method": event.method,
            "amount_inr": float(event.amount_inr),
            "attempt_number": event.attempt_number,
            "decline_code": event.decline_code,
            "decline_raw_message": event.decline_raw_message,
            "is_recurring": event.is_recurring,
            "e_mandate_afa_required": event.e_mandate_afa_required,
            "timestamp": event.timestamp,
        },
        "decision": DecisionResponse.model_validate(decision),
        "audit_trail": [
            {"event_type": a.event_type, "actor": a.actor, "payload": a.payload, "created_at": a.created_at}
            for a in audit_entries
        ],
    }