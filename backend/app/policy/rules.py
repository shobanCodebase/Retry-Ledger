"""
Individual deterministic policy rules -- Control layer.

Each rule is a pure function: (context, action) -> RuleResult.
Rules never call the EV engine, never call execution, never mutate state.
They only read the context dict and decide allow/block.
"""

from dataclasses import dataclass


@dataclass
class RuleResult:
    rule_name: str
    allowed: bool
    reason: str


def rule_max_retries(context: dict, action: str) -> RuleResult:
    """No more than 3 automated retry attempts total for a given payment."""
    max_allowed = 3
    if action in ("retry_now", "retry_after_6h", "retry_after_24h") and context["attempt_number"] > max_allowed:
        return RuleResult("max_retries", False, f"attempt_number {context['attempt_number']} exceeds max {max_allowed}")
    return RuleResult("max_retries", True, "within retry limit")


def rule_merchant_retry_limit(context: dict, action: str) -> RuleResult:
    """Merchant-specific automated-retry cap within a rolling window.
    context must include 'merchant_recent_automated_retries' (int),
    supplied by the orchestrator from recent decision history."""
    limit = context.get("merchant_retry_limit", 5)
    recent = context.get("merchant_recent_automated_retries", 0)
    if action in ("retry_now", "retry_after_6h", "retry_after_24h") and recent >= limit:
        return RuleResult("merchant_retry_limit", False, f"merchant automation limit exceeded ({recent}/{limit})")
    return RuleResult("merchant_retry_limit", True, "within merchant automation limit")


def rule_afa_required(context: dict, action: str) -> RuleResult:
    """AFA (Additional Factor Authentication) required transactions cannot
    be automatically retried -- they need explicit customer/human involvement."""
    if context.get("e_mandate_afa_required") and action in ("retry_now", "retry_after_6h", "retry_after_24h"):
        return RuleResult("afa_required", False, "AFA required -- automated retry not permitted")
    return RuleResult("afa_required", True, "AFA not required or action is not an automated retry")


def rule_amount_threshold(context: dict, action: str) -> RuleResult:
    """High-value transactions require human approval before any
    automated action beyond notification. AFA-required high-value
    transactions are stricter still: only escalate_human is safe,
    since notifying the customer doesn't satisfy the AFA requirement."""
    threshold = context.get("high_value_threshold", 50000.0)
    if context["amount_inr"] > threshold:
        if context.get("e_mandate_afa_required") and action != "escalate_human":
            return RuleResult("amount_threshold", False, f"amount {context['amount_inr']} exceeds threshold {threshold} with AFA required -- only escalate_human permitted")
        if not context.get("e_mandate_afa_required") and action not in ("notify_customer", "escalate_human"):
            return RuleResult("amount_threshold", False, f"amount {context['amount_inr']} exceeds threshold {threshold}, requires human review")
    return RuleResult("amount_threshold", True, "amount within automated-action threshold")


def rule_cooldown_period(context: dict, action: str) -> RuleResult:
    """Minimum time must have passed since the last attempt before retrying.
    context must include 'hours_since_last_attempt' (float), supplied by
    the orchestrator; None means this is the first attempt (always allowed)."""
    min_hours = {"retry_now": 0, "retry_after_6h": 6, "retry_after_24h": 24}
    hours_since = context.get("hours_since_last_attempt")
    if action in min_hours and hours_since is not None and hours_since < min_hours[action]:
        return RuleResult("cooldown_period", False, f"only {hours_since}h since last attempt, {action} requires {min_hours[action]}h")
    return RuleResult("cooldown_period", True, "cooldown satisfied")


def rule_circuit_breaker(context: dict, action: str) -> RuleResult:
    """If a merchant/method combination has a very high recent failure rate,
    stop attempting automated retries until a human looks at it.
    context must include 'recent_failure_rate' (float 0-1)."""
    breaker_threshold = context.get("circuit_breaker_threshold", 0.9)
    recent_failure_rate = context.get("recent_failure_rate")
    if (
        recent_failure_rate is not None
        and recent_failure_rate >= breaker_threshold
        and action in ("retry_now", "retry_after_6h", "retry_after_24h")
    ):
        return RuleResult("circuit_breaker", False, f"recent failure rate {recent_failure_rate} triggers circuit breaker")
    return RuleResult("circuit_breaker", True, "circuit breaker not triggered")


def rule_idempotency(context: dict, action: str) -> RuleResult:
    """An action must not be executed twice for the same (payment_id, attempt_number).
    context must include 'already_executed_this_attempt' (bool), supplied by
    the orchestrator after checking the audit log / decisions table."""
    if context.get("already_executed_this_attempt", False):
        return RuleResult("idempotency", False, "action already executed for this payment_id + attempt_number")
    return RuleResult("idempotency", True, "no prior execution recorded for this attempt")


ALL_RULES = [
    rule_idempotency,       # cheapest, most fundamental -- check first
    rule_afa_required,
    rule_max_retries,
    rule_cooldown_period,
    rule_circuit_breaker,
    rule_merchant_retry_limit,
    rule_amount_threshold,
]