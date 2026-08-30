"""
BankSimulator: generates hidden ground-truth outcome probabilities
for payment recovery actions.

CRITICAL DESIGN RULE:
The parameters defined here (true success curves, noise) must NEVER
be exposed as model-training features. They exist only so the
simulator can generate observed outcomes. The ML model in `ml/`
only ever sees the OBSERVABLE fields produced by generate_dataset.py.
"""

from dataclasses import dataclass, field

import numpy as np

ACTIONS = ["retry_now", "retry_after_6h", "retry_after_24h", "notify_customer", "escalate_human"]

# Hidden base success-rate parameters by (method, cause_category).
# These are simulator-internal "world truth" -- never fed to the model.
_BASE_SUCCESS_RATES: dict[tuple[str, str], dict[str, float]] = {
    ("upi", "temporary_risk_decline"): {
        "retry_now": 0.55, "retry_after_6h": 0.62, "retry_after_24h": 0.58,
        "notify_customer": 0.30, "escalate_human": 0.10,
    },
    ("upi", "insufficient_funds"): {
        "retry_now": 0.12, "retry_after_6h": 0.28, "retry_after_24h": 0.45,
        "notify_customer": 0.35, "escalate_human": 0.10,
    },
    ("card", "bank_decline"): {
        "retry_now": 0.20, "retry_after_6h": 0.30, "retry_after_24h": 0.33,
        "notify_customer": 0.25, "escalate_human": 0.15,
    },
    ("card", "expired_card"): {
        "retry_now": 0.02, "retry_after_6h": 0.03, "retry_after_24h": 0.04,
        "notify_customer": 0.40, "escalate_human": 0.20,
    },
    ("emandate", "afa_required"): {
        "retry_now": 0.05, "retry_after_6h": 0.08, "retry_after_24h": 0.15,
        "notify_customer": 0.20, "escalate_human": 0.35,
    },
    ("netbanking", "bank_timeout"): {
        "retry_now": 0.40, "retry_after_6h": 0.48, "retry_after_24h": 0.44,
        "notify_customer": 0.28, "escalate_human": 0.12,
    },
}

_DEFAULT_RATES = {
    "retry_now": 0.15, "retry_after_6h": 0.20, "retry_after_24h": 0.22,
    "notify_customer": 0.20, "escalate_human": 0.10,
}

CAUSE_CATEGORIES = sorted({cause for (_, cause) in _BASE_SUCCESS_RATES})


@dataclass
class SimulatedContext:
    """Everything the simulator uses internally to resolve an outcome.
    `true_cause` is hidden -- written only to the simulator-only output file."""
    method: str
    true_cause: str
    amount_inr: float
    customer_prior_success_rate: float
    attempt_number: int
    bank_holiday: bool


class BankSimulator:
    def __init__(self, rng: np.random.Generator):
        self.rng = rng

    def true_success_probability(self, ctx: SimulatedContext, action: str) -> float:
        """Hidden ground-truth P(success | action, true_cause, context).
        Never called by anything outside the simulator/generator."""
        base = _BASE_SUCCESS_RATES.get((ctx.method, ctx.true_cause), _DEFAULT_RATES)[action]

        # customer history nudges probability up/down slightly
        adjusted = base + 0.15 * (ctx.customer_prior_success_rate - 0.5)

        # repeated attempts fatigue: each extra attempt erodes success chance a bit
        adjusted -= 0.03 * max(0, ctx.attempt_number - 1)

        # bank holidays slightly hurt anything requiring bank-side processing
        if ctx.bank_holiday and action in ("retry_now", "retry_after_6h"):
            adjusted -= 0.05

        return float(np.clip(adjusted, 0.01, 0.95))

    def resolve_outcome(self, ctx: SimulatedContext, action: str) -> tuple[str, float]:
        """Samples a binary outcome from the hidden true probability,
        returns (observed_outcome, reward)."""
        p_success = self.true_success_probability(ctx, action)
        success = self.rng.random() < p_success

        action_cost = {
            "retry_now": 5.0, "retry_after_6h": 5.0, "retry_after_24h": 5.0,
            "notify_customer": 15.0, "escalate_human": 120.0,
        }[action]

        if success:
            reward = ctx.amount_inr - action_cost
            observed_outcome = "recovered"
        else:
            reward = -action_cost
            observed_outcome = "not_recovered"

        return observed_outcome, reward