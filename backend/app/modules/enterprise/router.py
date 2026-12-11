"""Enterprise Ecosystem REST API endpoints covering Section 5 extended ERP modules."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.scheduler import scheduler_registry
from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.enterprise.data_import_service import EnterpriseDataImportService
from app.modules.enterprise.models import (
    BackupSnapshot,
    ComplianceRiskItem,
    ContractDocument,
    CustomFieldDefinition,
    EnterpriseNotification,
    FixedAsset,
    FleetVehicle,
    KnowledgeArticle,
    LogisticsShipment,
    LoyaltyAccount,
    MaintenanceOrder,
    ReportTemplate,
    SubscriptionPlan,
)
from app.modules.enterprise.service import EnterpriseOperationsService
from app.modules.iam.dependencies import get_current_tenant, require_permissions

router = APIRouter(prefix="/enterprise", tags=["Enterprise Ecosystem Modules"])


class AssetCreate(BaseModel):
    asset_code: str
    name: str
    category: str = "EQUIPMENT"
    purchase_date: date
    purchase_cost: Decimal = Field(..., gt=0)
    salvage_value: Decimal = Field(default=Decimal("0.00"), ge=0)
    useful_life_months: int = Field(default=60, ge=1)
    depreciation_method: str = Field(default="STRAIGHT_LINE", pattern="^(STRAIGHT_LINE|DECLINING_BALANCE)$")


class MaintenanceCreate(BaseModel):
    order_number: str
    asset_id: uuid.UUID
    maintenance_type: str = "PREVENTIVE"
    scheduled_date: date
    cost: Decimal = Field(default=Decimal("0.00"), ge=0)
    notes: str = ""


class VehicleCreate(BaseModel):
    vehicle_code: str
    plate_number: str
    make_model: str
    odometer_km: Decimal = Field(default=Decimal("0.0"), ge=0)


class ShipmentCreate(BaseModel):
    tracking_number: str
    carrier_name: str
    destination_address: str
    vehicle_id: uuid.UUID | None = None
    sales_order_id: uuid.UUID | None = None
    freight_cost: Decimal = Field(default=Decimal("0.00"), ge=0)


class ContractCreate(BaseModel):
    doc_number: str
    title: str
    doc_type: str = "CONTRACT"
    counterparty_name: str = ""
    effective_date: date
    expiry_date: date | None = None


class ComplianceRiskCreate(BaseModel):
    record_code: str
    record_domain: str = Field(..., pattern="^(COMPLIANCE|AUDIT|RISK|QMS_CAPA)$")
    title: str
    severity: str = "MEDIUM"
    likelihood: int = Field(default=3, ge=1, le=5)
    impact: int = Field(default=3, ge=1, le=5)
    mitigation_plan: str = ""


class SubscriptionCreate(BaseModel):
    subscription_code: str
    customer_id: uuid.UUID
    plan_name: str
    billing_cycle: str = Field(default="MONTHLY", pattern="^(MONTHLY|ANNUAL)$")
    recurring_amount: Decimal = Field(..., gt=0)
    next_billing_date: date


class KnowledgeCreate(BaseModel):
    slug: str
    category: str = "SOP"
    title: str
    body: str
    is_announcement: bool = False


class CustomFieldCreate(BaseModel):
    entity_type: str
    field_key: str
    label: str
    field_type: str = Field(default="TEXT", pattern="^(TEXT|NUMBER|DATE|SELECT|BOOLEAN)$")
    is_required: bool = False
    options: list[str] = Field(default_factory=list)


class ReportTemplateCreate(BaseModel):
    code: str
    name: str
    dataset: str
    columns: list[str] = Field(default_factory=list)
    filters: dict[str, Any] = Field(default_factory=dict)


@router.get("/assets")
def list_assets(
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(FixedAsset).where(FixedAsset.organization_id == tenant.organization_id, FixedAsset.is_deleted.is_(False))
    ).all()
    return [
        {
            "id": str(r.id),
            "asset_code": r.asset_code,
            "name": r.name,
            "category": r.category,
            "purchase_cost": str(r.purchase_cost),
            "accumulated_depreciation": str(r.accumulated_depreciation),
            "net_book_value": str(r.purchase_cost - r.accumulated_depreciation),
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/assets", status_code=status.HTTP_201_CREATED)
def register_asset(
    payload: AssetCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    a = EnterpriseOperationsService(db).register_asset(tenant, **payload.model_dump())
    return {"id": str(a.id), "asset_code": a.asset_code, "purchase_cost": str(a.purchase_cost)}


@router.post("/assets/{asset_id}/depreciate")
def depreciate_asset(
    asset_id: uuid.UUID,
    company_id: uuid.UUID = Query(...),
    posting_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return EnterpriseOperationsService(db).run_monthly_depreciation(tenant, company_id, asset_id, posting_date)


@router.post("/maintenance", status_code=status.HTTP_201_CREATED)
def schedule_maintenance(
    payload: MaintenanceCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    m = EnterpriseOperationsService(db).schedule_maintenance(tenant, **payload.model_dump())
    return {"id": str(m.id), "order_number": m.order_number, "status": m.status}


@router.get("/maintenance")
def list_maintenance(
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(MaintenanceOrder).where(MaintenanceOrder.organization_id == tenant.organization_id)).all()
    return [
        {"id": str(r.id), "order_number": r.order_number, "maintenance_type": r.maintenance_type, "status": r.status, "cost": str(r.cost)}
        for r in rows
    ]


@router.post("/fleet/vehicles", status_code=status.HTTP_201_CREATED)
def register_vehicle(
    payload: VehicleCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    v = EnterpriseOperationsService(db).register_vehicle(tenant, **payload.model_dump())
    return {"id": str(v.id), "vehicle_code": v.vehicle_code, "plate_number": v.plate_number}


@router.get("/fleet/vehicles")
def list_vehicles(
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(FleetVehicle).where(FleetVehicle.organization_id == tenant.organization_id)).all()
    return [{"id": str(r.id), "vehicle_code": r.vehicle_code, "plate_number": r.plate_number, "make_model": r.make_model, "status": r.status} for r in rows]


@router.post("/logistics/shipments", status_code=status.HTTP_201_CREATED)
def create_shipment(
    payload: ShipmentCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    s = EnterpriseOperationsService(db).create_shipment(tenant, **payload.model_dump())
    return {"id": str(s.id), "tracking_number": s.tracking_number, "status": s.status}


@router.post("/logistics/shipments/{shipment_id}/events")
def append_shipment_event(
    shipment_id: uuid.UUID,
    status_val: str = Query(...),
    location: str = Query(...),
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    s = EnterpriseOperationsService(db).append_shipment_event(tenant, shipment_id, status_val, location)
    return {"id": str(s.id), "status": s.status, "events": s.events_json}


@router.get("/logistics/shipments")
def list_shipments(
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(LogisticsShipment).where(LogisticsShipment.organization_id == tenant.organization_id)).all()
    return [
        {"id": str(r.id), "tracking_number": r.tracking_number, "carrier_name": r.carrier_name, "status": r.status, "events": r.events_json}
        for r in rows
    ]


@router.post("/contracts", status_code=status.HTTP_201_CREATED)
def create_contract_doc(
    payload: ContractCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    c = ContractDocument(
        organization_id=tenant.organization_id,
        company_id=tenant.company_id,
        doc_number=payload.doc_number.strip().upper(),
        title=payload.title.strip(),
        doc_type=payload.doc_type,
        counterparty_name=payload.counterparty_name,
        effective_date=payload.effective_date,
        expiry_date=payload.expiry_date,
        created_by=tenant.user_id,
        updated_by=tenant.user_id,
    )
    db.add(c)
    db.flush()
    return {"id": str(c.id), "doc_number": c.doc_number, "status": c.status}


@router.get("/contracts")
def list_contracts(
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(ContractDocument).where(ContractDocument.organization_id == tenant.organization_id)).all()
    return [{"id": str(r.id), "doc_number": r.doc_number, "title": r.title, "doc_type": r.doc_type, "status": r.status} for r in rows]


@router.post("/compliance-risk", status_code=status.HTTP_201_CREATED)
def create_compliance_risk(
    payload: ComplianceRiskCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    item = ComplianceRiskItem(
        organization_id=tenant.organization_id,
        company_id=tenant.company_id,
        record_code=payload.record_code.strip().upper(),
        record_domain=payload.record_domain,
        title=payload.title.strip(),
        severity=payload.severity.upper(),
        likelihood=payload.likelihood,
        impact=payload.impact,
        owner_user_id=tenant.user_id,
        mitigation_plan=payload.mitigation_plan,
        created_by=tenant.user_id,
        updated_by=tenant.user_id,
    )
    db.add(item)
    db.flush()
    return {"id": str(item.id), "record_code": item.record_code, "risk_score": item.likelihood * item.impact}


@router.get("/compliance-risk")
def list_compliance_risk(
    record_domain: str | None = None,
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(ComplianceRiskItem).where(ComplianceRiskItem.organization_id == tenant.organization_id)
    if record_domain:
        stmt = stmt.where(ComplianceRiskItem.record_domain == record_domain.upper())
    rows = db.scalars(stmt).all()
    return [
        {
            "id": str(r.id),
            "record_code": r.record_code,
            "record_domain": r.record_domain,
            "title": r.title,
            "severity": r.severity,
            "risk_score": r.likelihood * r.impact,
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/subscriptions", status_code=status.HTTP_201_CREATED)
def create_subscription(
    payload: SubscriptionCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    s = EnterpriseOperationsService(db).create_subscription(tenant, **payload.model_dump())
    return {"id": str(s.id), "subscription_code": s.subscription_code, "status": s.status}


@router.post("/subscriptions/{subscription_id}/bill")
def bill_subscription(
    subscription_id: uuid.UUID,
    company_id: uuid.UUID = Query(...),
    bill_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return EnterpriseOperationsService(db).bill_subscription(tenant, company_id, subscription_id, bill_date)


@router.post("/loyalty/points")
def adjust_loyalty_points(
    customer_id: uuid.UUID = Query(...),
    points_delta: int = Query(...),
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    acct = EnterpriseOperationsService(db).add_loyalty_points(tenant, customer_id, points_delta)
    return {"customer_id": str(acct.customer_id), "tier": acct.tier, "points_balance": acct.points_balance}


@router.post("/knowledge", status_code=status.HTTP_201_CREATED)
def publish_knowledge(
    payload: KnowledgeCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    art = KnowledgeArticle(
        organization_id=tenant.organization_id,
        company_id=tenant.company_id,
        slug=payload.slug.strip().lower(),
        category=payload.category.upper(),
        title=payload.title.strip(),
        body=payload.body,
        is_announcement=payload.is_announcement,
        created_by=tenant.user_id,
        updated_by=tenant.user_id,
    )
    db.add(art)
    db.flush()
    return {"id": str(art.id), "slug": art.slug, "title": art.title}


@router.get("/knowledge")
def list_knowledge(
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(KnowledgeArticle)
        .where(KnowledgeArticle.organization_id == tenant.organization_id)
        .order_by(desc(KnowledgeArticle.published_at))
    ).all()
    return [{"id": str(r.id), "slug": r.slug, "category": r.category, "title": r.title, "body": r.body, "is_announcement": r.is_announcement} for r in rows]


@router.get("/notifications")
def list_my_notifications(
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(EnterpriseNotification)
        .where(
            EnterpriseNotification.organization_id == tenant.organization_id,
            EnterpriseNotification.recipient_user_id == tenant.user_id,
        )
        .order_by(desc(EnterpriseNotification.created_at))
        .limit(50)
    ).all()
    return [
        {"id": str(r.id), "title": r.title, "message": r.message, "severity": r.severity, "category": r.category, "is_read": r.is_read}
        for r in rows
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: uuid.UUID,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    n = db.get(EnterpriseNotification, notification_id)
    if n and n.organization_id == tenant.organization_id:
        n.is_read = True
        db.flush()
    return {"id": str(notification_id), "is_read": True}


@router.get("/reports/run")
def run_dynamic_report(
    dataset: str = Query(...),
    export_format: str = Query(default="JSON", pattern="^(JSON|CSV)$"),
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return EnterpriseOperationsService(db).run_dynamic_report(tenant, dataset, export_format=export_format)


@router.post("/reports/templates", status_code=status.HTTP_201_CREATED)
def save_report_template(
    payload: ReportTemplateCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tpl = ReportTemplate(
        organization_id=tenant.organization_id,
        company_id=tenant.company_id,
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        dataset=payload.dataset.upper(),
        columns_json=payload.columns,
        filters_json=payload.filters,
        created_by=tenant.user_id,
        updated_by=tenant.user_id,
    )
    db.add(tpl)
    db.flush()
    return {"id": str(tpl.id), "code": tpl.code}


@router.post("/backups/snapshot", status_code=status.HTTP_201_CREATED)
def create_backup_snapshot(
    snapshot_code: str = Query(...),
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    snap = EnterpriseOperationsService(db).create_backup_snapshot(tenant, snapshot_code)
    return {"id": str(snap.id), "snapshot_code": snap.snapshot_code, "sha256": snap.sha256, "record_count": snap.record_count}


@router.get("/backups/snapshots")
def list_backups(
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(select(BackupSnapshot).where(BackupSnapshot.organization_id == tenant.organization_id)).all()
    return [{"id": str(r.id), "snapshot_code": r.snapshot_code, "sha256": r.sha256, "record_count": r.record_count, "status": r.status} for r in rows]


@router.post("/custom-fields", status_code=status.HTTP_201_CREATED)
def define_custom_field(
    payload: CustomFieldCreate,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cf = CustomFieldDefinition(
        organization_id=tenant.organization_id,
        company_id=tenant.company_id,
        entity_type=payload.entity_type.upper(),
        field_key=payload.field_key.strip().lower(),
        label=payload.label.strip(),
        field_type=payload.field_type,
        is_required=payload.is_required,
        options_json=payload.options,
        created_by=tenant.user_id,
        updated_by=tenant.user_id,
    )
    db.add(cf)
    db.flush()
    return {"id": str(cf.id), "entity_type": cf.entity_type, "field_key": cf.field_key}


@router.get("/custom-fields")
def list_custom_fields(
    entity_type: str | None = None,
    tenant: TenantContext = Depends(get_current_tenant),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(CustomFieldDefinition).where(CustomFieldDefinition.organization_id == tenant.organization_id)
    if entity_type:
        stmt = stmt.where(CustomFieldDefinition.entity_type == entity_type.upper())
    rows = db.scalars(stmt).all()
    return [
        {"id": str(r.id), "entity_type": r.entity_type, "field_key": r.field_key, "label": r.label, "field_type": r.field_type, "is_required": r.is_required}
        for r in rows
    ]


class CsvImportRequest(BaseModel):
    csv_content: str = Field(..., min_length=5)
    dry_run: bool = True


@router.post("/imports/customers")
def import_customers_csv(
    payload: CsvImportRequest,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return EnterpriseDataImportService(db).import_customers_csv(tenant, payload.csv_content, dry_run=payload.dry_run)


@router.post("/imports/inventory-items")
def import_inventory_items_csv(
    payload: CsvImportRequest,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return EnterpriseDataImportService(db).import_inventory_items_csv(tenant, payload.csv_content, dry_run=payload.dry_run)


@router.get("/scheduler/jobs")
def list_scheduled_jobs(
    tenant: TenantContext = Depends(require_permissions("enterprise:read")),
) -> list[dict[str, Any]]:
    return scheduler_registry.list_jobs()


@router.post("/scheduler/jobs/{job_name}/toggle")
def toggle_scheduled_job(
    job_name: str,
    enabled: bool = Query(...),
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
) -> dict[str, Any]:
    return scheduler_registry.toggle_job(job_name, enabled)


@router.post("/scheduler/jobs/{job_name}/run")
def run_scheduled_job_now(
    job_name: str,
    tenant: TenantContext = Depends(require_permissions("enterprise:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return scheduler_registry.run_job_now(job_name, db, tenant)
