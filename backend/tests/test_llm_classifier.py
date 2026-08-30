from unittest.mock import patch

from app.perception.llm_classifier import (
    classify_decline_message,
    ClassificationResult,
    ALLOWED_CAUSE_CATEGORIES,
)


def _mock_response(json_text: str):
    """Helper to patch _call_llm so no real API call happens in tests."""
    return patch("app.perception.llm_classifier._call_llm", return_value=json_text)


def test_valid_response_parses_correctly():
    with _mock_response('{"cause_category": "bank_decline", "confidence": 0.9, "rationale": "clear bank rejection"}'):
        result = classify_decline_message("some raw decline text")

    assert isinstance(result, ClassificationResult)
    assert result.cause_category == "bank_decline"
    assert result.confidence == 0.9
    assert result.cause_source == "llm"


def test_malformed_json_falls_back_to_unknown():
    with _mock_response("this is not json at all"):
        result = classify_decline_message("garbled message")

    assert result.cause_category == "unknown"
    assert result.confidence == 0.0
    assert "classification_failed" in result.rationale


def test_invalid_category_falls_back_to_unknown():
    with _mock_response('{"cause_category": "made_up_category", "confidence": 0.9, "rationale": "test"}'):
        result = classify_decline_message("some message")

    assert result.cause_category == "unknown"
    assert result.confidence == 0.0


def test_out_of_range_confidence_falls_back_to_unknown():
    with _mock_response('{"cause_category": "bank_decline", "confidence": 1.5, "rationale": "test"}'):
        result = classify_decline_message("some message")

    assert result.cause_category == "unknown"
    assert result.confidence == 0.0


def test_missing_fields_falls_back_to_unknown():
    with _mock_response('{"cause_category": "bank_decline"}'):
        result = classify_decline_message("some message")

    assert result.cause_category == "unknown"
    assert result.confidence == 0.0


def test_llm_explicit_unknown_is_accepted_as_valid():
    with _mock_response('{"cause_category": "unknown", "confidence": 0.2, "rationale": "ambiguous message"}'):
        result = classify_decline_message("truly ambiguous text")

    assert result.cause_category == "unknown"
    assert result.confidence == 0.2  # NOT forced to 0.0 -- this was a valid, honest LLM response


def test_allowed_categories_includes_unknown():
    assert "unknown" in ALLOWED_CAUSE_CATEGORIES