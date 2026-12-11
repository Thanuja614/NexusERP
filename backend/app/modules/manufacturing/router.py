"""Manufacturing & Production REST API endpoints."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.iam.dependencies import require_permissions
from app.modules.manufacturing.models import (
    BillOfMaterials,
    QualityInspection,
    WorkCenter,
    WorkOrder,
)
from app.modules.manufacturing.schemas import (
    BOMCreate,
    QualityInspectionCreate,
    WorkCenterCreate,
    WorkOrderCreate,
    WorkOrderResponse,
)
from app.modules.manufacturing.service import ManufacturingService

router = APIRouter(prefix="/manufacturing", tags=["Manufacturing & Production"])


@router.get("/work-centers")
def list_work_centers(
    tenant: TenantContext = Depends(require_permissions("manufacturing:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(WorkCenter).where(WorkCenter.organization_id == tenant.organization_id, WorkCenter.is_deleted.is_(False))
    ).all()
    return [
        {
            "id": str(r.id),
            "code": r.code,
            "name": r.name,
            "hourly_overhead_rate": str(r.hourly_overhead_rate),
            "daily_capacity_hours": str(r.daily_capacity_hours),
        }
        for r in rows
    ]


@router.post("/work-centers", status_code=status.HTTP_201_CREATED)
def create_work_center(
    payload: WorkCenterCreate,
    tenant: TenantContext = Depends(require_permissions("manufacturing:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    wc = ManufacturingService(db).create_work_center(tenant, payload)
    return {"id": str(wc.id), "code": wc.code, "name": wc.name}


@router.get("/boms")
def list_boms(
    tenant: TenantContext = Depends(require_permissions("manufacturing:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(BillOfMaterials)
        .options(selectinload(BillOfMaterials.components))
        .where(BillOfMaterials.organization_id == tenant.organization_id, BillOfMaterials.is_deleted.is_(False))
    ).all()
    return [
        {
            "id": str(b.id),
            "bom_code": b.bom_code,
            "finished_item_id": str(b.finished_item_id),
            "output_quantity": str(b.output_quantity),
            "component_count": len(b.components),
        }
        for b in rows
    ]


@router.post("/boms", status_code=status.HTTP_201_CREATED)
def create_bom(
    payload: BOMCreate,
    tenant: TenantContext = Depends(require_permissions("manufacturing:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    bom = ManufacturingService(db).create_bom(tenant, payload)
    return {"id": str(bom.id), "bom_code": bom.bom_code, "component_count": len(bom.components)}


@router.get("/boms/{bom_id}/mrp")
def run_mrp(
    bom_id: uuid.UUID,
    target_quantity: Decimal = Query(..., gt=0),
    tenant: TenantContext = Depends(require_permissions("manufacturing:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return ManufacturingService(db).run_mrp_explosion(tenant, bom_id, target_quantity)


@router.get("/work-orders", response_model=list[WorkOrderResponse])
def list_work_orders(
    tenant: TenantContext = Depends(require_permissions("manufacturing:read")),
    db: Session = Depends(get_db),
) -> list[WorkOrderResponse]:
    rows = db.scalars(
        select(WorkOrder)
        .where(WorkOrder.organization_id == tenant.organization_id, WorkOrder.is_deleted.is_(False))
        .order_by(WorkOrder.scheduled_start.desc())
    ).all()
    return [WorkOrderResponse.model_validate(r) for r in rows]


@router.post("/work-orders", response_model=WorkOrderResponse, status_code=status.HTTP_201_CREATED)
def create_work_order(
    payload: WorkOrderCreate,
    tenant: TenantContext = Depends(require_permissions("manufacturing:write")),
    db: Session = Depends(get_db),
) -> WorkOrderResponse:
    return WorkOrderResponse.model_validate(ManufacturingService(db).create_work_order(tenant, payload))


@router.post("/work-orders/{wo_id}/release", response_model=WorkOrderResponse)
def release_work_order(
    wo_id: uuid.UUID,
    issue_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("manufacturing:write")),
    db: Session = Depends(get_db),
) -> WorkOrderResponse:
    return WorkOrderResponse.model_validate(ManufacturingService(db).release_work_order(tenant, wo_id, issue_date))


@router.post("/work-orders/{wo_id}/complete", response_model=WorkOrderResponse)
def complete_work_order(
    wo_id: uuid.UUID,
    produced_quantity: Decimal = Query(..., gt=0),
    scrap_quantity: Decimal = Query(default=Decimal("0.000"), ge=0),
    completion_date: date = Query(...),
    tenant: TenantContext = Depends(require_permissions("manufacturing:write")),
    db: Session = Depends(get_db),
) -> WorkOrderResponse:
    return WorkOrderResponse.model_validate(
        ManufacturingService(db).complete_work_order(
            tenant, wo_id, produced_quantity, scrap_quantity, completion_date
        )
    )


@router.post("/quality-inspections", status_code=status.HTTP_201_CREATED)
def record_qc(
    payload: QualityInspectionCreate,
    tenant: TenantContext = Depends(require_permissions("manufacturing:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    qc = ManufacturingService(db).record_quality_inspection(tenant, payload)
    return {"id": str(qc.id), "inspection_number": qc.inspection_number, "result": qc.result}


@router.get("/quality-inspections")
def list_qc(
    tenant: TenantContext = Depends(require_permissions("manufacturing:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(QualityInspection).where(
            QualityInspection.organization_id == tenant.organization_id, QualityInspection.is_deleted.is_(False)
        )
    ).all()
    return [
        {"id": str(r.id), "inspection_number": r.inspection_number, "result": r.result, "defects_found": r.defects_found}
        for r in rows
    ]
