"""Customer Support & Service Management service and REST API endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.mixins import ensure_utc, utcnow
from app.db.session import get_db
from app.modules.iam.dependencies import require_permissions
from app.modules.support.models import SLAPolicy, SupportTicket, TicketComment


class SLAPolicyCreate(BaseModel):
    code: str
    name: str
    priority: str = Field(..., pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    first_response_minutes: int = Field(default=60, ge=5)
    resolution_minutes: int = Field(default=480, ge=15)
    escalation_role: str = "OPERATIONS_MANAGER"


class TicketCreate(BaseModel):
    ticket_number: str = Field(..., min_length=2, max_length=64)
    customer_id: uuid.UUID | None = None
    sales_order_id: uuid.UUID | None = None
    assigned_user_id: uuid.UUID | None = None
    ticket_type: str = Field(default="INCIDENT", pattern="^(INCIDENT|COMPLAINT|SERVICE_REQUEST)$")
    priority: str = Field(default="MEDIUM", pattern="^(LOW|MEDIUM|HIGH|CRITICAL)$")
    subject: str = Field(..., min_length=3, max_length=255)
    description: str = ""


class TicketResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    ticket_number: str
    customer_id: uuid.UUID | None
    ticket_type: str
    priority: str
    subject: str
    status: str
    escalation_level: int
    sla_due_at: datetime | None
    resolved_at: datetime | None
    csat_score: int | None


class SupportService:
    """Manages ticket triage, SLA target calculation, escalation workflows, and analytics."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_sla_policy(self, tenant: TenantContext, payload: SLAPolicyCreate) -> SLAPolicy:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(SLAPolicy).where(
                SLAPolicy.organization_id == tenant.organization_id,
                SLAPolicy.code == code,
                SLAPolicy.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"SLA policy '{code}' already exists.")
        sla = SLAPolicy(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            priority=payload.priority,
            first_response_minutes=payload.first_response_minutes,
            resolution_minutes=payload.resolution_minutes,
            escalation_role=payload.escalation_role,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(sla)
        self.db.flush()
        return sla

    def create_ticket(
        self, tenant: TenantContext, payload: TicketCreate, *, is_sample_data: bool = False
    ) -> SupportTicket:
        num = payload.ticket_number.strip().upper()
        dup = self.db.scalar(
            select(SupportTicket).where(
                SupportTicket.organization_id == tenant.organization_id,
                SupportTicket.ticket_number == num,
                SupportTicket.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Ticket '{num}' already exists.")

        sla = self.db.scalar(
            select(SLAPolicy).where(
                SupportTicket.organization_id == tenant.organization_id
                if False
                else SLAPolicy.organization_id == tenant.organization_id,
                SLAPolicy.priority == payload.priority,
                SLAPolicy.is_deleted.is_(False),
            )
        )
        res_minutes = sla.resolution_minutes if sla else 480
        due_at = utcnow() + timedelta(minutes=res_minutes)
        ticket = SupportTicket(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            ticket_number=num,
            customer_id=payload.customer_id,
            sales_order_id=payload.sales_order_id,
            sla_policy_id=sla.id if sla else None,
            assigned_user_id=payload.assigned_user_id,
            ticket_type=payload.ticket_type,
            priority=payload.priority,
            subject=payload.subject.strip(),
            description=payload.description,
            status="OPEN",
            sla_due_at=due_at,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(ticket)
        self.db.flush()
        return ticket

    def add_comment(
        self, tenant: TenantContext, ticket_id: uuid.UUID, body: str, is_internal_note: bool = False
    ) -> TicketComment:
        ticket = self.db.get(SupportTicket, ticket_id)
        if ticket is None or ticket.is_deleted:
            raise ResourceNotFoundError("Support ticket not found.")
        tenant.assert_same_organization(ticket.organization_id)
        if ticket.first_responded_at is None and not is_internal_note:
            ticket.first_responded_at = utcnow()
        comment = TicketComment(
            organization_id=tenant.organization_id,
            company_id=ticket.company_id,
            ticket_id=ticket.id,
            author_user_id=tenant.user_id,
            is_internal_note=is_internal_note,
            body=body,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(comment)
        self.db.flush()
        return comment

    def escalate_ticket(self, tenant: TenantContext, ticket_id: uuid.UUID) -> SupportTicket:
        ticket = self.db.get(SupportTicket, ticket_id)
        if ticket is None or ticket.is_deleted:
            raise ResourceNotFoundError("Ticket not found.")
        tenant.assert_same_organization(ticket.organization_id)
        if ticket.status in {"RESOLVED", "CLOSED"}:
            raise BusinessRuleViolationError("Cannot escalate a resolved/closed ticket.")
        ticket.escalation_level += 1
        ticket.status = "ESCALATED"
        ticket.priority = "CRITICAL" if ticket.escalation_level >= 2 else "HIGH"
        self.db.flush()
        return ticket

    def resolve_ticket(
        self, tenant: TenantContext, ticket_id: uuid.UUID, csat_score: int | None = None
    ) -> SupportTicket:
        ticket = self.db.get(SupportTicket, ticket_id)
        if ticket is None or ticket.is_deleted:
            raise ResourceNotFoundError("Ticket not found.")
        tenant.assert_same_organization(ticket.organization_id)
        ticket.status = "RESOLVED"
        ticket.resolved_at = utcnow()
        if csat_score is not None:
            ticket.csat_score = csat_score
        self.db.flush()
        return ticket

    def analytics(self, tenant: TenantContext) -> dict[str, Any]:
        tickets = list(
            self.db.scalars(
                select(SupportTicket).where(
                    SupportTicket.organization_id == tenant.organization_id,
                    SupportTicket.is_deleted.is_(False),
                )
            ).all()
        )
        now = utcnow()
        breached = [
            t
            for t in tickets
            if t.sla_due_at
            and (
                (t.resolved_at and ensure_utc(t.resolved_at) > ensure_utc(t.sla_due_at))
                or (not t.resolved_at and now > ensure_utc(t.sla_due_at))
            )
        ]
        resolved = [t for t in tickets if t.resolved_at and t.created_at]
        avg_res_mins = (
            round(
                sum(
                    (ensure_utc(t.resolved_at) - ensure_utc(t.created_at)).total_seconds() / 60.0
                    for t in resolved
                )
                / len(resolved),
                2,
            )
            if resolved
            else 0.0
        )
        csats = [t.csat_score for t in tickets if t.csat_score is not None]
        return {
            "total_tickets": len(tickets),
            "open_tickets": len([t for t in tickets if t.status not in {"RESOLVED", "CLOSED"}]),
            "escalated_tickets": len([t for t in tickets if t.status == "ESCALATED"]),
            "sla_breached_count": len(breached),
            "sla_compliance_percent": round(((len(tickets) - len(breached)) / len(tickets)) * 100, 2) if tickets else 100.0,
            "mean_time_to_resolve_minutes": avg_res_mins,
            "average_csat": round(sum(csats) / len(csats), 2) if csats else None,
        }


router = APIRouter(prefix="/support", tags=["Customer Support & SLA"])


@router.post("/sla-policies", status_code=status.HTTP_201_CREATED)
def create_sla_policy(
    payload: SLAPolicyCreate,
    tenant: TenantContext = Depends(require_permissions("support:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    sla = SupportService(db).create_sla_policy(tenant, payload)
    return {"id": str(sla.id), "code": sla.code, "priority": sla.priority}


@router.get("/tickets", response_model=list[TicketResponse])
def list_tickets(
    status_filter: str | None = None,
    tenant: TenantContext = Depends(require_permissions("support:read")),
    db: Session = Depends(get_db),
) -> list[TicketResponse]:
    stmt = select(SupportTicket).where(
        SupportTicket.organization_id == tenant.organization_id, SupportTicket.is_deleted.is_(False)
    )
    if status_filter:
        stmt = stmt.where(SupportTicket.status == status_filter.upper())
    rows = db.scalars(stmt.order_by(SupportTicket.created_at.desc())).all()
    return [TicketResponse.model_validate(r) for r in rows]


@router.post("/tickets", response_model=TicketResponse, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreate,
    tenant: TenantContext = Depends(require_permissions("support:write")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    return TicketResponse.model_validate(SupportService(db).create_ticket(tenant, payload))


@router.post("/tickets/{ticket_id}/comments", status_code=status.HTTP_201_CREATED)
def add_ticket_comment(
    ticket_id: uuid.UUID,
    body: str = Query(..., min_length=1),
    is_internal_note: bool = False,
    tenant: TenantContext = Depends(require_permissions("support:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    c = SupportService(db).add_comment(tenant, ticket_id, body, is_internal_note=is_internal_note)
    return {"id": str(c.id), "commented_at": c.commented_at.isoformat()}


@router.post("/tickets/{ticket_id}/escalate", response_model=TicketResponse)
def escalate_ticket(
    ticket_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("support:write")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    return TicketResponse.model_validate(SupportService(db).escalate_ticket(tenant, ticket_id))


@router.post("/tickets/{ticket_id}/resolve", response_model=TicketResponse)
def resolve_ticket(
    ticket_id: uuid.UUID,
    csat_score: int | None = Query(default=None, ge=1, le=5),
    tenant: TenantContext = Depends(require_permissions("support:write")),
    db: Session = Depends(get_db),
) -> TicketResponse:
    return TicketResponse.model_validate(SupportService(db).resolve_ticket(tenant, ticket_id, csat_score=csat_score))


@router.get("/analytics")
def get_support_analytics(
    tenant: TenantContext = Depends(require_permissions("support:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return SupportService(db).analytics(tenant)
