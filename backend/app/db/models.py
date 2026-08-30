from datetime import datetime, UTC

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class PaymentEvent(Base):
    __tablename__ = "payment_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    merchant_id: Mapped[str] = mapped_column(String(64), index=True)
    method: Mapped[str] = mapped_column(String(32))
    amount_inr: Mapped[float] = mapped_column(Numeric(12, 2))
    attempt_number: Mapped[int] = mapped_column(Integer)
    decline_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    decline_raw_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_recurring: Mapped[bool] = mapped_column(Boolean, default=False)
    e_mandate_afa_required: Mapped[bool] = mapped_column(Boolean, default=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    day_of_week: Mapped[str] = mapped_column(String(16))
    bank_holiday: Mapped[bool] = mapped_column(Boolean, default=False)
    customer_prior_success_rate: Mapped[float] = mapped_column(Numeric(5, 4))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    decisions: Mapped[list["Decision"]] = relationship(back_populates="payment_event")


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    training_run_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    metrics: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    artifact_path: Mapped[str | None] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)


class PolicyVersion(Base):
    __tablename__ = "policy_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    version_tag: Mapped[str] = mapped_column(String(64))
    rules_snapshot: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)


class Decision(Base):
    __tablename__ = "decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    payment_event_id: Mapped[int] = mapped_column(ForeignKey("payment_events.id"), index=True)
    cause_category: Mapped[str] = mapped_column(String(64))
    cause_confidence: Mapped[float] = mapped_column(Numeric(5, 4))
    cause_source: Mapped[str] = mapped_column(String(16))  # "deterministic" | "llm"
    ev_table: Mapped[dict] = mapped_column(JSONB)
    ml_preferred_action: Mapped[str] = mapped_column(String(32))
    final_action: Mapped[str] = mapped_column(String(32))
    policy_trace: Mapped[dict] = mapped_column(JSONB)
    model_version_id: Mapped[int | None] = mapped_column(ForeignKey("model_versions.id"), nullable=True)
    policy_version_id: Mapped[int | None] = mapped_column(ForeignKey("policy_versions.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))

    payment_event: Mapped["PaymentEvent"] = relationship(back_populates="decisions")
    outcome: Mapped["Outcome | None"] = relationship(back_populates="decision", uselist=False)


class Outcome(Base):
    __tablename__ = "outcomes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    decision_id: Mapped[int] = mapped_column(ForeignKey("decisions.id"), unique=True, index=True)
    observed_outcome: Mapped[str] = mapped_column(String(32))
    reward: Mapped[float] = mapped_column(Numeric(12, 2))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    verification_source: Mapped[str] = mapped_column(String(32))

    decision: Mapped["Decision"] = relationship(back_populates="outcome")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[int] = mapped_column(Integer)
    event_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSONB)
    actor: Mapped[str] = mapped_column(String(16))  # "system" | "human"
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(UTC))