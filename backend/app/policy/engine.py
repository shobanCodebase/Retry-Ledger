"""
Policy engine -- orchestrates rule evaluation over EV-ranked actions.

Iterates the EV-ranked action list top-down; for each candidate, runs
ALL rules. First candidate where every rule passes wins. If every
candidate is blocked, falls back to escalate_human (which itself
still passes through rule evaluation for full audit consistency).
"""

from dataclasses import dataclass, field

from app.policy.rules import ALL_RULES, RuleResult


@dataclass
class PolicyDecision:
    final_action: str
    ml_preferred_action: str
    was_overridden: bool
    trace: list[dict] = field(default_factory=list)


def evaluate_action(context: dict, action: str) -> tuple[bool, list[RuleResult]]:
    """Runs every rule against one candidate action. Returns
    (all_passed, list_of_rule_results) -- the full trace is always
    returned, even for a passing action, for complete auditability."""
    results = [rule(context, action) for rule in ALL_RULES]
    all_passed = all(r.allowed for r in results)
    return all_passed, results


def decide(context: dict, ranked_actions: list[str]) -> PolicyDecision:
    """
    ranked_actions: EV-ranked action list from EVEngine.rank_actions(),
    highest EV first.

    Walks the ranked list top-down; the first action that passes every
    rule is the final decision. If none pass, forces escalate_human
    (running it through the rules too, purely for a complete audit trace --
    escalate_human is exempt from every current rule by design, but this
    keeps the trace format uniform and catches any future rule that might
    accidentally also block escalate_human, which would be a real bug worth
    surfacing rather than silently overriding).
    """
    ml_preferred = ranked_actions[0]
    trace = []

    for action in ranked_actions:
        passed, results = evaluate_action(context, action)
        trace.append({
            "candidate_action": action,
            "allowed": passed,
            "checks": [{"rule": r.rule_name, "allowed": r.allowed, "reason": r.reason} for r in results],
        })
        if passed:
            return PolicyDecision(
                final_action=action,
                ml_preferred_action=ml_preferred,
                was_overridden=(action != ml_preferred),
                trace=trace,
            )

    # every candidate blocked -- forced fallback
    passed, results = evaluate_action(context, "escalate_human")
    trace.append({
        "candidate_action": "escalate_human",
        "allowed": True,  # forced -- always the final fallback regardless of its own rule outcome
        "checks": [{"rule": r.rule_name, "allowed": r.allowed, "reason": r.reason} for r in results],
        "forced_fallback": True,
    })
    return PolicyDecision(
        final_action="escalate_human",
        ml_preferred_action=ml_preferred,
        was_overridden=True,
        trace=trace,
    )