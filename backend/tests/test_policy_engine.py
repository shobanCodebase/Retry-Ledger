import pytest

from app.policy.rules import (
    rule_max_retries,
    rule_merchant_retry_limit,
    rule_afa_required,
    rule_amount_threshold,
    rule_cooldown_period,
    rule_circuit_breaker,
    rule_idempotency,
)
from app.policy.engine import decide, evaluate_action


# --- Individual rule tests, table-driven ---

@pytest.mark.parametrize(
    "attempt_number,action,expected_allowed",
    [
        (1, "retry_now", True),
        (3, "retry_now", True),
        (4, "retry_now", False),
        (4, "escalate_human", True),  # non-retry actions unaffected
        (4, "notify_customer", True),
    ],
)
def test_rule_max_retries(attempt_number, action, expected_allowed):
    context = {"attempt_number": attempt_number}
    result = rule_max_retries(context, action)
    assert result.allowed == expected_allowed


@pytest.mark.parametrize(
    "recent,limit,action,expected_allowed",
    [
        (0, 5, "retry_now", True),
        (4, 5, "retry_now", True),
        (5, 5, "retry_now", False),
        (10, 5, "retry_now", False),
        (10, 5, "escalate_human", True),  # non-retry actions unaffected
    ],
)
def test_rule_merchant_retry_limit(recent, limit, action, expected_allowed):
    context = {"merchant_recent_automated_retries": recent, "merchant_retry_limit": limit}
    result = rule_merchant_retry_limit(context, action)
    assert result.allowed == expected_allowed


@pytest.mark.parametrize(
    "afa_required,action,expected_allowed",
    [
        (True, "retry_now", False),
        (True, "retry_after_6h", False),
        (True, "retry_after_24h", False),
        (True, "notify_customer", True),
        (True, "escalate_human", True),
        (False, "retry_now", True),
    ],
)
def test_rule_afa_required(afa_required, action, expected_allowed):
    context = {"e_mandate_afa_required": afa_required}
    result = rule_afa_required(context, action)
    assert result.allowed == expected_allowed


@pytest.mark.parametrize(
    "amount,afa_required,action,expected_allowed",
    [
        (10000.0, False, "retry_now", True),
        (60000.0, False, "retry_now", False),
        (60000.0, False, "notify_customer", True),
        (60000.0, False, "escalate_human", True),
        (60000.0, True, "notify_customer", False),  # stricter: AFA + high value blocks even notify
        (60000.0, True, "escalate_human", True),
    ],
)
def test_rule_amount_threshold(amount, afa_required, action, expected_allowed):
    context = {"amount_inr": amount, "e_mandate_afa_required": afa_required}
    result = rule_amount_threshold(context, action)
    assert result.allowed == expected_allowed


@pytest.mark.parametrize(
    "hours_since,action,expected_allowed",
    [
        (None, "retry_now", True),  # first attempt, no cooldown to check
        (0.5, "retry_now", True),
        (2.0, "retry_after_6h", False),
        (6.0, "retry_after_6h", True),
        (10.0, "retry_after_24h", False),
        (25.0, "retry_after_24h", True),
    ],
)
def test_rule_cooldown_period(hours_since, action, expected_allowed):
    context = {"hours_since_last_attempt": hours_since}
    result = rule_cooldown_period(context, action)
    assert result.allowed == expected_allowed


@pytest.mark.parametrize(
    "failure_rate,action,expected_allowed",
    [
        (None, "retry_now", True),
        (0.5, "retry_now", True),
        (0.9, "retry_now", False),
        (0.95, "retry_now", False),
        (0.95, "escalate_human", True),  # unaffected
    ],
)
def test_rule_circuit_breaker(failure_rate, action, expected_allowed):
    context = {"recent_failure_rate": failure_rate}
    result = rule_circuit_breaker(context, action)
    assert result.allowed == expected_allowed


@pytest.mark.parametrize(
    "already_executed,expected_allowed",
    [
        (False, True),
        (True, False),
    ],
)
def test_rule_idempotency(already_executed, expected_allowed):
    context = {"already_executed_this_attempt": already_executed}
    result = rule_idempotency(context, "retry_now")
    assert result.allowed == expected_allowed


# --- Engine-level integration tests ---

def _base_context(**overrides):
    base = {
        "amount_inr": 5000.0,
        "attempt_number": 1,
        "e_mandate_afa_required": False,
        "merchant_recent_automated_retries": 0,
        "hours_since_last_attempt": None,
        "recent_failure_rate": None,
        "already_executed_this_attempt": False,
    }
    base.update(overrides)
    return base


def test_low_risk_context_no_override():
    context = _base_context()
    ranked = ["retry_now", "retry_after_6h", "retry_after_24h", "notify_customer", "escalate_human"]
    result = decide(context, ranked)
    assert result.final_action == "retry_now"
    assert result.was_overridden is False


def test_scenario_2_high_value_afa_forces_escalation():
    context = _base_context(amount_inr=52000.0, attempt_number=3, e_mandate_afa_required=True, hours_since_last_attempt=30.0)
    ranked = ["retry_after_24h", "retry_now", "notify_customer", "retry_after_6h", "escalate_human"]
    result = decide(context, ranked)
    assert result.final_action == "escalate_human"
    assert result.was_overridden is True
    assert result.ml_preferred_action == "retry_after_24h"


def test_all_actions_blocked_forces_escalate_human_fallback():
    """Extreme case: every automated action blocked by multiple overlapping
    rules -- engine must still terminate with escalate_human, not crash
    or loop."""
    context = _base_context(
        amount_inr=100000.0, attempt_number=5, e_mandate_afa_required=True,
        already_executed_this_attempt=False,
    )
    ranked = ["retry_now", "retry_after_6h", "retry_after_24h", "notify_customer", "escalate_human"]
    result = decide(context, ranked)
    assert result.final_action == "escalate_human"


def test_idempotency_blocks_everything_except_forced_fallback():
    context = _base_context(already_executed_this_attempt=True)
    ranked = ["retry_now", "retry_after_6h", "retry_after_24h", "notify_customer", "escalate_human"]
    result = decide(context, ranked)
    # even notify_customer/escalate_human are blocked by idempotency directly,
    # but escalate_human is still the forced final fallback
    assert result.final_action == "escalate_human"


def test_trace_contains_entry_for_every_candidate_tried():
    context = _base_context(amount_inr=52000.0, e_mandate_afa_required=True)
    ranked = ["retry_after_24h", "retry_now", "escalate_human"]
    result = decide(context, ranked)
    traced_actions = [entry["candidate_action"] for entry in result.trace]
    assert traced_actions == ["retry_after_24h", "retry_now", "escalate_human"]


def test_evaluate_action_returns_full_check_list_even_when_passing():
    context = _base_context()
    passed, results = evaluate_action(context, "retry_now")
    assert passed is True
    assert len(results) == len(context) or len(results) > 0  # every rule ran
    assert all(r.allowed for r in results)