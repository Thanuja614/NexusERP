"""Workflow Automation Engine models: Definitions, Steps, Instances, Approval Tasks, and History Logs."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import Base, EnterpriseEntityMixin, utcnow


class WorkflowDefinition(EnterpriseEntityMixin, Base):
    """Configurable event/threshold/schedule-driven business workflow template."""

    __tablename__ = "wf_definitions"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_wf_def_code"),)

    code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    module: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    trigger_type: Mapped[str] = mapped_column(String(24), default="EVENT", nullable=False)
    trigger_event: Mapped[str] = mapped_column(String(80), nullable=False)
    department_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    condition_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    steps_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    actions_json: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    visual_graph_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    escalation_minutes: Mapped[int] = mapped_column(Integer, default=1440, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class WorkflowInstance(EnterpriseEntityMixin, Base):
    """Runtime execution instance of a WorkflowDefinition bound to a business record."""

    __tablename__ = "wf_instances"

    definition_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("wf_definitions.id"), nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    current_step_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="IN_PROGRESS", nullable=False, index=True)
    context_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tasks: Mapped[list[WorkflowApprovalTask]] = relationship(
        back_populates="instance", cascade="all, delete-orphan"
    )
    logs: Mapped[list[WorkflowAuditLog]] = relationship(
        back_populates="instance", cascade="all, delete-orphan"
    )


class WorkflowApprovalTask(EnterpriseEntityMixin, Base):
    """Individual step approval task assigned to a role or specific user."""

    __tablename__ = "wf_approval_tasks"

    instance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("wf_instances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    step_name: Mapped[str] = mapped_column(String(160), nullable=False)
    assigned_role: Mapped[str] = mapped_column(String(64), nullable=False)
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="PENDING", nullable=False, index=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    acted_by_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    acted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    comments: Mapped[str] = mapped_column(Text, default="", nullable=False)

    instance: Mapped[WorkflowInstance] = relationship(back_populates="tasks")


class WorkflowAuditLog(EnterpriseEntityMixin, Base):
    """Immutable step transition and automated action audit trail."""

    __tablename__ = "wf_audit_logs"

    instance_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("wf_instances.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    event_name: Mapped[str] = mapped_column(String(64), nullable=False)
    details: Mapped[str] = mapped_column(Text, default="", nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    instance: Mapped[WorkflowInstance] = relationship(back_populates="logs")
