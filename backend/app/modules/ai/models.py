"""AI & Analytics persistence models: Predictions, Anomaly Alerts, and Executive Briefings."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, DateTime, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.mixins import Base, EnterpriseEntityMixin, utcnow


class AIPredictionRecord(EnterpriseEntityMixin, Base):
    """Persisted model prediction & accuracy metrics for forecasting and optimization."""

    __tablename__ = "ai_predictions"

    domain: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    target_entity_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    horizon_days: Mapped[int] = mapped_column(default=30, nullable=False)
    predicted_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    confidence_score: Mapped[Decimal] = mapped_column(Numeric(5, 4), default=Decimal("0.8500"), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIAnomalyAlert(EnterpriseEntityMixin, Base):
    """Detected business anomaly with statistical evidence and investigation status."""

    __tablename__ = "ai_anomaly_alerts"

    domain: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False)
    anomaly_score: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    evidence_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AIInsightLog(EnterpriseEntityMixin, Base):
    """Natural-language BI query and generated insight audit log."""

    __tablename__ = "ai_insight_logs"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    detected_intent: Mapped[str] = mapped_column(String(64), nullable=False)
    answer_summary: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_data_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    queried_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
