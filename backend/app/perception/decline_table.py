"""
Deterministic decline-code resolver.

This is the FIRST stop in Perception. Any decline_code we recognize
gets resolved here with full confidence and zero LLM involvement.
Only codes NOT in this table fall through to the LLM classifier (Phase 5).
"""

from dataclasses import dataclass


@dataclass
class ResolvedCause:
    cause_category: str
    confidence: float
    cause_source: str  # always "deterministic" when returned from here


# Known decline codes -> normalized cause_category.
# Must match CAUSE_CATEGORIES used by the simulator (simulator/bank_simulator.py)
# so that features fed to the ML model are consistent between training and inference.
_DECLINE_CODE_TABLE: dict[str, str] = {
    "TEMP_RISK": "temporary_risk_decline",
    "INSUFF_FUNDS": "insufficient_funds",
    "BANK_DECLINE": "bank_decline",
    "CARD_EXPIRED": "expired_card",
    "AFA_REQUIRED": "afa_required",
    "BANK_TIMEOUT": "bank_timeout",
}


def resolve_decline_code(decline_code: str | None) -> ResolvedCause | None:
    """
    Returns a ResolvedCause with confidence=1.0 if the code is a known,
    exact match. Returns None if the code is missing or unrecognized --
    callers (the orchestrator, in a later phase) must then fall through
    to the LLM classifier.
    """
    if decline_code is None:
        return None

    normalized_code = decline_code.strip().upper()
    cause = _DECLINE_CODE_TABLE.get(normalized_code)

    if cause is None:
        return None

    return ResolvedCause(cause_category=cause, confidence=1.0, cause_source="deterministic")


def known_codes() -> list[str]:
    """Exposes the set of codes this table recognizes -- useful for tests
    and for the orchestrator to log/audit what fraction of traffic hits
    the deterministic path vs. the LLM fallback."""
    return sorted(_DECLINE_CODE_TABLE.keys())