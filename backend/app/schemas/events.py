from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict


class PaymentFailedRequest(BaseModel):
    """Inbound payload for POST /events/payment_failed"""

    payment_id: str = Field(..., max_length=64)
    merchant_id: str = Field(..., max_length=64)
    method: str = Field(..., max_length=32)
    amount_inr: float = Field(..., gt=0)
    attempt_number: int = Field(..., ge=1)
    decline_code: str | None = Field(None, max_length=32)
    decline_raw_message: str | None = None
    is_recurring: bool = False
    e_mandate_afa_required: bool = False
    timestamp: datetime
    day_of_week: str = Field(..., max_length=16)
    bank_holiday: bool = False
    customer_prior_success_rate: float = Field(..., ge=0, le=1)


class PaymentEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_id: str
    merchant_id: str
    method: str
    amount_inr: float
    attempt_number: int
    decline_code: str | None
    decline_raw_message: str | None
    is_recurring: bool
    e_mandate_afa_required: bool
    timestamp: datetime
    day_of_week: str
    bank_holiday: bool
    customer_prior_success_rate: float
    created_at: datetime