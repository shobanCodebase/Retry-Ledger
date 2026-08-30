"""
LLM residual classifier -- Perception layer, fallback path only.

STRICT BOUNDARY (non-negotiable, enforced structurally, not just documented):
- This module ONLY returns a validated ClassificationResult.
- It NEVER calls any execution/payment API.
- It NEVER selects a final action.
- If the LLM returns anything that doesn't validate against the schema,
  we treat it as classification failure -- caller falls through to
  policy, which can force escalate_human.
"""

import json

from pydantic import BaseModel, ValidationError

from app.config import settings

# Must match simulator's CAUSE_CATEGORIES + resolver's known categories,
# plus one explicit "unknown" for cases the LLM itself can't confidently place.
ALLOWED_CAUSE_CATEGORIES = [
    "temporary_risk_decline",
    "insufficient_funds",
    "bank_decline",
    "expired_card",
    "afa_required",
    "bank_timeout",
    "unknown",
]


class ClassificationResult(BaseModel):
    cause_category: str
    confidence: float
    rationale: str
    cause_source: str = "llm"

    def model_post_init(self, __context) -> None:
        if self.cause_category not in ALLOWED_CAUSE_CATEGORIES:
            raise ValueError(f"cause_category '{self.cause_category}' not in allowed set")
        if not (0.0 <= self.confidence <= 1.0):
            raise ValueError("confidence must be between 0 and 1")


_SYSTEM_PROMPT = f"""You are a payment-decline classifier. Given a raw decline message,
classify it into exactly one of these categories: {", ".join(ALLOWED_CAUSE_CATEGORIES)}.

If the message is genuinely ambiguous or doesn't clearly match any category,
use "unknown" with a low confidence score rather than guessing.

Respond with ONLY a JSON object, no other text, in this exact shape:
{{"cause_category": "<one of the allowed categories>", "confidence": <float 0-1>, "rationale": "<one short sentence>"}}
"""


def classify_decline_message(raw_message: str) -> ClassificationResult:
    """
    Calls the LLM with a strict prompt, parses and validates the response.
    Returns a low-confidence "unknown" result on ANY failure (parse error,
    invalid category, API error) rather than raising -- callers should
    always get a usable (if uncertain) result, never an exception to handle.
    """
    try:
        raw_response = _call_llm(raw_message)
        parsed = json.loads(raw_response)
        return ClassificationResult(**parsed)
    except (json.JSONDecodeError, ValidationError, KeyError, TypeError) as e:
        return ClassificationResult(
            cause_category="unknown",
            confidence=0.0,
            rationale=f"classification_failed: {type(e).__name__}",
        )


def _call_llm(raw_message: str) -> str:
    """Isolated so it's the only function that knows about the specific
    LLM provider/SDK -- swapping providers later touches only this function."""
    from openai import OpenAI

    client = OpenAI(
        api_key=settings.groq_api_key,
        base_url="https://api.groq.com/openai/v1",
    )
    response = client.chat.completions.create(
        model=settings.model_name,
        max_tokens=200,
        messages=[
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": f"Decline message: {raw_message}"},
        ],
    )
    return response.choices[0].message.content