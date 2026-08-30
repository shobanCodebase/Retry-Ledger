import pytest

from app.perception.decline_table import resolve_decline_code, known_codes, ResolvedCause


@pytest.mark.parametrize(
    "code,expected_category",
    [
        ("TEMP_RISK", "temporary_risk_decline"),
        ("INSUFF_FUNDS", "insufficient_funds"),
        ("BANK_DECLINE", "bank_decline"),
        ("CARD_EXPIRED", "expired_card"),
        ("AFA_REQUIRED", "afa_required"),
        ("BANK_TIMEOUT", "bank_timeout"),
    ],
)
def test_known_codes_resolve_deterministically(code, expected_category):
    result = resolve_decline_code(code)
    assert result is not None
    assert result.cause_category == expected_category
    assert result.confidence == 1.0
    assert result.cause_source == "deterministic"


def test_case_insensitive_and_whitespace_tolerant():
    result = resolve_decline_code("  temp_risk  ")
    assert result is not None
    assert result.cause_category == "temporary_risk_decline"


def test_unknown_code_returns_none():
    assert resolve_decline_code("SOME_UNKNOWN_CODE") is None


def test_none_input_returns_none():
    assert resolve_decline_code(None) is None


def test_empty_string_returns_none():
    assert resolve_decline_code("") is None


def test_known_codes_lists_all_six():
    codes = known_codes()
    assert len(codes) == 6
    assert codes == sorted(codes)  # confirms sorted output
    assert "TEMP_RISK" in codes


def test_resolved_cause_is_frozen_dataclass_shape():
    result = resolve_decline_code("TEMP_RISK")
    assert isinstance(result, ResolvedCause)