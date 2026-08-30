from datetime import datetime

from pydantic import BaseModel, ConfigDict


class OutcomeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    observed_outcome: str
    reward: float
    observed_at: datetime
    verification_source: str


class DecisionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    payment_event_id: int
    cause_category: str
    cause_confidence: float
    cause_source: str
    ev_table: dict
    ml_preferred_action: str
    final_action: str
    policy_trace: dict
    model_version_id: int | None
    policy_version_id: int | None
    created_at: datetime
    outcome: OutcomeResponse | None = None


class HumanReviewRequest(BaseModel):
    reviewer_note: str
    approved_action: str