"""Sales & CRM REST API endpoints."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.iam.dependencies import require_permissions
from app.modules.sales_crm.models import (
    Customer,
    CustomerCommunication,
    Opportunity,
    SalesLead,
    SalesOrder,
    SalesQuotation,
)
from app.modules.sales_crm.schemas import (
    CommunicationCreate,
    CustomerCreate,
    CustomerResponse,
    LeadCreate,
    OpportunityCreate,
    QuotationCreate,
    SalesOrderCreate,
    SalesOrderResponse,
    SalesTargetCreate,
)
from app.modules.sales_crm.rfm_service import CustomerRFMService
from app.modules.sales_crm.service import SalesCRMService

router = APIRouter(prefix="/sales", tags=["Sales & CRM"])


@router.get("/customers", response_model=list[CustomerResponse])
def list_customers(
    tenant: TenantContext = Depends(require_permissions("sales.crm:read")),
    db: Session = Depends(get_db),
) -> list[CustomerResponse]:
    rows = db.scalars(
        select(Customer)
        .where(Customer.organization_id == tenant.organization_id, Customer.is_deleted.is_(False))
        .order_by(Customer.customer_code)
    ).all()
    return [CustomerResponse.model_validate(r) for r in rows]


@router.post("/customers", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> CustomerResponse:
    return CustomerResponse.model_validate(SalesCRMService(db).create_customer(tenant, payload))


@router.post("/leads", status_code=status.HTTP_201_CREATED)
def create_lead(
    payload: LeadCreate,
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    lead = SalesCRMService(db).create_lead(tenant, payload)
    return {"id": str(lead.id), "lead_number": lead.lead_number, "status": lead.status, "score": lead.score}


@router.get("/leads")
def list_leads(
    tenant: TenantContext = Depends(require_permissions("sales.crm:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(SalesLead).where(SalesLead.organization_id == tenant.organization_id, SalesLead.is_deleted.is_(False))
    ).all()
    return [
        {
            "id": str(r.id),
            "lead_number": r.lead_number,
            "company_name": r.company_name,
            "contact_name": r.contact_name,
            "score": r.score,
            "status": r.status,
            "estimated_value": str(r.estimated_value),
        }
        for r in rows
    ]


@router.post("/leads/{lead_id}/convert")
def convert_lead(
    lead_id: uuid.UUID,
    customer_code: str = Query(...),
    expected_close_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    res = SalesCRMService(db).convert_lead_to_customer_and_opportunity(
        tenant, lead_id, customer_code=customer_code, expected_close_date=expected_close_date
    )
    return {
        "customer_id": str(res["customer"].id),
        "opportunity_id": str(res["opportunity"].id),
    }


@router.post("/opportunities", status_code=status.HTTP_201_CREATED)
def create_opportunity(
    payload: OpportunityCreate,
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    opp = SalesCRMService(db).create_opportunity(tenant, payload)
    return {"id": str(opp.id), "opportunity_number": opp.opportunity_number, "stage": opp.stage}


@router.get("/opportunities")
def list_opportunities(
    tenant: TenantContext = Depends(require_permissions("sales.crm:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(Opportunity).where(
            Opportunity.organization_id == tenant.organization_id, Opportunity.is_deleted.is_(False)
        )
    ).all()
    return [
        {
            "id": str(r.id),
            "opportunity_number": r.opportunity_number,
            "title": r.title,
            "stage": r.stage,
            "probability_percent": r.probability_percent,
            "expected_value": str(r.expected_value),
        }
        for r in rows
    ]


@router.patch("/opportunities/{opp_id}/stage")
def advance_opportunity(
    opp_id: uuid.UUID,
    stage: str = Query(...),
    probability_percent: int = Query(..., ge=0, le=100),
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    opp = SalesCRMService(db).advance_opportunity_stage(tenant, opp_id, stage, probability_percent)
    return {"id": str(opp.id), "stage": opp.stage, "probability_percent": opp.probability_percent}


@router.post("/quotations", status_code=status.HTTP_201_CREATED)
def create_quotation(
    payload: QuotationCreate,
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = SalesCRMService(db).create_quotation(tenant, payload)
    return {"id": str(q.id), "quote_number": q.quote_number, "total_amount": str(q.total_amount)}


@router.get("/quotations")
def list_quotations(
    tenant: TenantContext = Depends(require_permissions("sales.crm:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(SalesQuotation).where(
            SalesQuotation.organization_id == tenant.organization_id, SalesQuotation.is_deleted.is_(False)
        )
    ).all()
    return [
        {"id": str(r.id), "quote_number": r.quote_number, "total_amount": str(r.total_amount), "status": r.status}
        for r in rows
    ]


@router.get("/orders", response_model=list[SalesOrderResponse])
def list_sales_orders(
    tenant: TenantContext = Depends(require_permissions("sales.crm:read")),
    db: Session = Depends(get_db),
) -> list[SalesOrderResponse]:
    rows = db.scalars(
        select(SalesOrder)
        .options(selectinload(SalesOrder.lines))
        .where(SalesOrder.organization_id == tenant.organization_id, SalesOrder.is_deleted.is_(False))
        .order_by(SalesOrder.order_date.desc())
    ).all()
    return [SalesOrderResponse.model_validate(r) for r in rows]


@router.post("/orders", response_model=SalesOrderResponse, status_code=status.HTTP_201_CREATED)
def create_sales_order(
    payload: SalesOrderCreate,
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> SalesOrderResponse:
    return SalesOrderResponse.model_validate(SalesCRMService(db).create_sales_order(tenant, payload))


@router.post("/orders/{order_id}/fulfill", response_model=SalesOrderResponse)
def fulfill_and_invoice_order(
    order_id: uuid.UUID,
    dispatch_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> SalesOrderResponse:
    return SalesOrderResponse.model_validate(
        SalesCRMService(db).fulfill_and_invoice_order(tenant, order_id, dispatch_date)
    )


@router.post("/communications", status_code=status.HTTP_201_CREATED)
def log_communication(
    payload: CommunicationCreate,
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    c = SalesCRMService(db).log_communication(tenant, payload)
    return {"id": str(c.id), "channel": c.channel, "subject": c.subject}


@router.post("/targets", status_code=status.HTTP_201_CREATED)
def upsert_target(
    payload: SalesTargetCreate,
    tenant: TenantContext = Depends(require_permissions("sales.crm:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    t = SalesCRMService(db).upsert_sales_target(tenant, payload)
    return {"id": str(t.id), "target_period": t.target_period, "target_amount": str(t.target_amount)}


@router.get("/analytics")
def get_sales_analytics(
    tenant: TenantContext = Depends(require_permissions("sales.crm:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return SalesCRMService(db).sales_analytics(tenant)


@router.get("/analytics/rfm")
def get_rfm_segmentation(
    as_of_date: date | None = None,
    tenant: TenantContext = Depends(require_permissions("sales.crm:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return CustomerRFMService(db).compute_rfm_segmentation(tenant, as_of_date=as_of_date)
