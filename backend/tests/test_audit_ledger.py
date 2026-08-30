import pytest

from app.db.session import SessionLocal
from app.audit.ledger import (
    record_event, record_decision_made, record_execution_result,
    record_human_review, get_audit_trail,
)
from app.execution.executor import Executor, ExecutionMode


@pytest.fixture
def db_session():
    db = SessionLocal()
    yield db
    db.rollback()
    db.close()


def test_record_event_appends_entry(db_session):
    entry = record_event(
        db_session, entity_type="decision", entity_id=1, event_type="test_event",
        payload={"key": "value"},
    )
    assert entry.id is not None
    assert entry.actor == "system"


def test_record_event_rejects_invalid_actor(db_session):
    with pytest.raises(ValueError):
        record_event(
            db_session, entity_type="decision", entity_id=1, event_type="test_event",
            payload={}, actor="not_a_valid_actor",
        )


def test_record_decision_made_payload_shape(db_session):
    entry = record_decision_made(db_session, decision_id=1, final_action="escalate_human", was_overridden=True)
    assert entry.event_type == "decision_made"
    assert entry.payload == {"final_action": "escalate_human", "was_overridden": True}


def test_record_execution_result_serializes_correctly(db_session):
    executor = Executor(mode=ExecutionMode.STUB)
    result = executor.execute(payment_id="audit_test_1", attempt_number=1, action="retry_now", amount_inr=1000.0)
    entry = record_execution_result(db_session, decision_id=1, execution_result=result)
    assert entry.event_type == "execution_completed"
    assert entry.payload["execution_id"] == result.execution_id
    assert entry.payload["execution_mode"] == "stub"
    assert entry.payload["status"] == "success"


def test_record_human_review_sets_human_actor(db_session):
    entry = record_human_review(db_session, decision_id=1, reviewer_note="ok", approved_action="retry_now")
    assert entry.actor == "human"


def test_get_audit_trail_returns_chronological_order(db_session):
    import random
    entity_id = random.randint(30_000_001, 40_000_000)
    record_event(db_session, entity_type="decision", entity_id=entity_id, event_type="first", payload={})
    record_event(db_session, entity_type="decision", entity_id=entity_id, event_type="second", payload={})
    record_event(db_session, entity_type="decision", entity_id=entity_id, event_type="third", payload={})

    trail = get_audit_trail(db_session, "decision", entity_id)
    event_types = [e.event_type for e in trail]
    assert event_types == ["first", "second", "third"]


def test_get_audit_trail_filters_by_entity(db_session):
    import random
    entity_a = random.randint(10_000_000, 20_000_000)
    entity_b = random.randint(20_000_001, 30_000_000)

    record_event(db_session, entity_type="decision", entity_id=entity_a, event_type="for_a", payload={})
    record_event(db_session, entity_type="decision", entity_id=entity_b, event_type="for_b", payload={})

    trail_a = get_audit_trail(db_session, "decision", entity_a)
    assert len(trail_a) == 1
    assert trail_a[0].event_type == "for_a"


def test_no_update_or_delete_functions_exist():
    """Structural test proving append-only-by-omission -- fails loudly
    if someone later adds an update/delete function to this module
    without deliberately reconsidering the append-only design."""
    import app.audit.ledger as ledger_module
    module_functions = [name for name in dir(ledger_module) if not name.startswith("_")]
    forbidden = {"update_event", "delete_event", "update_audit_log", "delete_audit_log"}
    assert not (forbidden & set(module_functions))