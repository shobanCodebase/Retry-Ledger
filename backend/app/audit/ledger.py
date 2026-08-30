"""
Audit ledger -- append-only recording layer.

Uses the audit_log table (Phase 2). Application-level append-only:
no update/delete methods are exposed anywhere in this module. This
is the durable, cross-process record Phase 10's in-memory idempotency
store explicitly is NOT.
"""

from datetime import datetime, UTC

from sqlalchemy.orm import Session

from app.db.models import AuditLog


def record_event(
    db: Session,
    *,
    entity_type: str,
    entity_id: int,
    event_type: str,
    payload: dict,
    actor: str = "system",
) -> AuditLog:
    """
    Appends one audit entry. Does not commit -- caller owns the
    transaction boundary, same convention as the orchestrator (Phase 9).

    No update_event / delete_event functions exist in this module,
    by design -- append-only is enforced by omission, not by a
    runtime check.
    """
    if actor not in ("system", "human"):
        raise ValueError(f"actor must be 'system' or 'human', got {actor!r}")

    entry = AuditLog(
        entity_type=entity_type,
        entity_id=entity_id,
        event_type=event_type,
        payload=payload,
        actor=actor,
        created_at=datetime.now(UTC),
    )
    db.add(entry)
    db.flush()
    return entry


def record_decision_made(db: Session, decision_id: int, final_action: str, was_overridden: bool) -> AuditLog:
    """Convenience wrapper for the most common audit event -- a
    decision was produced by the orchestrator (Phase 9)."""
    return record_event(
        db,
        entity_type="decision",
        entity_id=decision_id,
        event_type="decision_made",
        payload={"final_action": final_action, "was_overridden": was_overridden},
    )


def record_execution_result(db: Session, decision_id: int, execution_result) -> AuditLog:
    """Convenience wrapper for recording a Phase 10 ExecutionResult
    against the decision it executed. Accepts the ExecutionResult
    dataclass directly and serializes only its structured fields --
    never assumes execution_result has extra hidden attributes."""
    payload = {
        "execution_id": execution_result.execution_id,
        "action": execution_result.action,
        "execution_mode": execution_result.execution_mode.value,
        "status": execution_result.status.value,
        "idempotency_key": execution_result.idempotency_key,
        "message": execution_result.message,
        "external_api_called": execution_result.external_api_called,
        "no_real_payment_processed": execution_result.no_real_payment_processed,
    }
    return record_event(
        db,
        entity_type="decision",
        entity_id=decision_id,
        event_type="execution_completed",
        payload=payload,
    )


def record_human_review(db: Session, decision_id: int, reviewer_note: str, approved_action: str) -> AuditLog:
    """For Phase 15's POST /decisions/{id}/human_review endpoint."""
    return record_event(
        db,
        entity_type="decision",
        entity_id=decision_id,
        event_type="human_review",
        payload={"reviewer_note": reviewer_note, "approved_action": approved_action},
        actor="human",
    )


def get_audit_trail(db: Session, entity_type: str, entity_id: int) -> list[AuditLog]:
    """Read-only retrieval, ordered chronologically -- the only way
    to consume the ledger. No filtering by actor/event_type here
    deliberately kept minimal for Phase 11; the API layer (Phase 15)
    can add query params if needed without touching this module."""
    return (
        db.query(AuditLog)
        .filter(AuditLog.entity_type == entity_type, AuditLog.entity_id == entity_id)
        .order_by(AuditLog.created_at.asc())
        .all()
    )