"""AI & Business Intelligence REST API router covering all 8 AI-powered capabilities."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.ai.anomaly_executive_service import AnomalyAndExecutiveAIService
from app.modules.ai.bi_assistant import LocalBIIntelligenceAssistant
from app.modules.ai.forecasting_service import DemandAndInventoryAIService
from app.modules.ai.intelligence_service import DomainIntelligenceService
from app.modules.ai.models import AIAnomalyAlert
from app.modules.iam.dependencies import require_permissions

router = APIRouter(prefix="/ai", tags=["AI & Decision Intelligence"])


class BIQueryRequest(BaseModel):
    company_id: uuid.UUID
    query: str = Field(..., min_length=3, max_length=1000)


class DemandForecastRequest(BaseModel):
    item_id: uuid.UUID
    horizon_months: int = Field(default=3, ge=1, le=24)
    synthetic_history: list[float] | None = None


@router.post("/bi-assistant/query")
def query_bi_assistant(
    payload: BIQueryRequest,
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return LocalBIIntelligenceAssistant(db).answer_query(
        tenant, company_id=payload.company_id, query=payload.query
    )


@router.post("/demand-forecast")
def run_demand_forecast(
    payload: DemandForecastRequest,
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return DemandAndInventoryAIService(db).forecast_item_demand(
        tenant,
        payload.item_id,
        horizon_months=payload.horizon_months,
        synthetic_history=payload.synthetic_history,
    )


@router.get("/inventory-optimization")
def get_inventory_optimization(
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return DemandAndInventoryAIService(db).smart_inventory_optimization(tenant)


@router.get("/predictive-finance")
def get_predictive_finance(
    company_id: uuid.UUID = Query(...),
    horizon_months: int = Query(default=3, ge=1, le=12),
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return DomainIntelligenceService(db).predictive_financial_analytics(
        tenant, company_id, horizon_months=horizon_months
    )


@router.get("/employee-intelligence")
def get_employee_intelligence(
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return DomainIntelligenceService(db).employee_performance_intelligence(tenant)


@router.get("/vendor-risk")
def get_vendor_risk(
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return DomainIntelligenceService(db).vendor_risk_analysis(tenant)


@router.post("/anomalies/scan")
def scan_anomalies(
    company_id: uuid.UUID = Query(...),
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return AnomalyAndExecutiveAIService(db).scan_business_anomalies(tenant, company_id, persist_alerts=True)


@router.get("/anomalies/alerts")
def list_anomaly_alerts(
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(AIAnomalyAlert)
        .where(AIAnomalyAlert.organization_id == tenant.organization_id)
        .order_by(desc(AIAnomalyAlert.detected_at))
        .limit(100)
    ).all()
    return [
        {
            "id": str(r.id),
            "domain": r.domain,
            "severity": r.severity,
            "entity_type": r.entity_type,
            "title": r.title,
            "anomaly_score": str(r.anomaly_score),
            "evidence": r.evidence_json,
            "is_acknowledged": r.is_acknowledged,
        }
        for r in rows
    ]


@router.get("/executive-briefing")
def get_executive_briefing(
    company_id: uuid.UUID = Query(...),
    include_chart_png: bool = False,
    tenant: TenantContext = Depends(require_permissions("ai.analytics:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return AnomalyAndExecutiveAIService(db).executive_decision_intelligence(
        tenant, company_id, include_chart_png=include_chart_png
    )
