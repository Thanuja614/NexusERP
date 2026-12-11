"""Support & Service Management models: SLA Policies, Tickets, Escalations, Comments."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.mixins import Base, EnterpriseEntityMixin, utcnow


class SLAPolicy(EnterpriseEntityMixin, Base):
    """Service Level Agreement policy defining first-response and resolution targets."""

    __tablename__ = "sup_sla_policies"
    __table_args__ = (UniqueConstraint("organization_id", "code", name="uq_sup_sla_code"),)

    code: Mapped[str] = mapped_column(String(48), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    priority: Mapped[str] = mapped_column(String(24), nullable=False)
    first_response_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    resolution_minutes: Mapped[int] = mapped_column(Integer, default=480, nullable=False)
    escalation_role: Mapped[str] = mapped_column(String(64), default="OPERATIONS_MANAGER", nullable=False)


class SupportTicket(EnterpriseEntityMixin, Base):
    """Customer support ticket, complaint, or service request with SLA deadline & escalation."""

    __tablename__ = "sup_tickets"
    __table_args__ = (UniqueConstraint("organization_id", "ticket_number", name="uq_sup_ticket_num"),)

    ticket_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    customer_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    sales_order_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    sla_policy_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sup_sla_policies.id"), nullable=True
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True, index=True)
    ticket_type: Mapped[str] = mapped_column(String(32), default="INCIDENT", nullable=False)
    priority: Mapped[str] = mapped_column(String(24), default="MEDIUM", nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="OPEN", nullable=False, index=True)
    escalation_level: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sla_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    first_responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    csat_score: Mapped[int | None] = mapped_column(Integer, nullable=True)

    comments: Mapped[list[TicketComment]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan"
    )


class TicketComment(EnterpriseEntityMixin, Base):
    """Customer or internal agent comment on a support ticket."""

    __tablename__ = "sup_ticket_comments"

    ticket_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("sup_tickets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    author_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    is_internal_note: Mapped[bool] = mapped_column(default=False, nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    commented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    ticket: Mapped[SupportTicket] = relationship(back_populates="comments")
