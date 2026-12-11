"""Inventory & Warehouse REST API endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.iam.dependencies import require_permissions
from app.modules.inventory.models import (
    InventoryItem,
    ProductCategory,
    StockLevel,
    StockMovement,
    StockTransfer,
    Warehouse,
)
from app.modules.inventory.schemas import (
    CategoryCreate,
    InventoryItemCreate,
    InventoryItemResponse,
    ReconciliationCreate,
    StockAdjustmentRequest,
    StockMovementResponse,
    StockTransferCreate,
    WarehouseCreate,
    WarehouseResponse,
)
from app.modules.inventory.abc_xyz_service import InventoryABCXYZService
from app.modules.inventory.service import InventoryService

router = APIRouter(prefix="/inventory", tags=["Inventory & Warehouse"])


@router.get("/warehouses", response_model=list[WarehouseResponse])
def list_warehouses(
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[WarehouseResponse]:
    rows = db.scalars(
        select(Warehouse)
        .where(Warehouse.organization_id == tenant.organization_id, Warehouse.is_deleted.is_(False))
        .order_by(Warehouse.code)
    ).all()
    return [WarehouseResponse.model_validate(r) for r in rows]


@router.post("/warehouses", response_model=WarehouseResponse, status_code=status.HTTP_201_CREATED)
def create_warehouse(
    payload: WarehouseCreate,
    tenant: TenantContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> WarehouseResponse:
    return WarehouseResponse.model_validate(InventoryService(db).create_warehouse(tenant, payload))


@router.post("/categories", status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    tenant: TenantContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    cat = InventoryService(db).create_category(tenant, payload)
    return {"id": str(cat.id), "code": cat.code, "name": cat.name, "valuation_method": cat.valuation_method}


@router.get("/categories")
def list_categories(
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ProductCategory).where(
            ProductCategory.organization_id == tenant.organization_id,
            ProductCategory.is_deleted.is_(False),
        )
    ).all()
    return [{"id": str(r.id), "code": r.code, "name": r.name, "valuation_method": r.valuation_method} for r in rows]


@router.get("/items", response_model=list[InventoryItemResponse])
def list_items(
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[InventoryItemResponse]:
    rows = db.scalars(
        select(InventoryItem)
        .where(InventoryItem.organization_id == tenant.organization_id, InventoryItem.is_deleted.is_(False))
        .order_by(InventoryItem.sku)
    ).all()
    return [InventoryItemResponse.model_validate(r) for r in rows]


@router.post("/items", response_model=InventoryItemResponse, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: InventoryItemCreate,
    tenant: TenantContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> InventoryItemResponse:
    return InventoryItemResponse.model_validate(InventoryService(db).create_item(tenant, payload))


@router.get("/stock-levels")
def list_stock_levels(
    warehouse_id: uuid.UUID | None = None,
    item_id: uuid.UUID | None = None,
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    stmt = select(StockLevel).where(StockLevel.organization_id == tenant.organization_id)
    if warehouse_id:
        stmt = stmt.where(StockLevel.warehouse_id == warehouse_id)
    if item_id:
        stmt = stmt.where(StockLevel.item_id == item_id)
    rows = db.scalars(stmt).all()
    return [
        {
            "id": str(r.id),
            "item_id": str(r.item_id),
            "warehouse_id": str(r.warehouse_id),
            "batch_id": str(r.batch_id) if r.batch_id else None,
            "quantity_on_hand": str(r.quantity_on_hand),
            "quantity_reserved": str(r.quantity_reserved),
            "available": str(r.quantity_on_hand - r.quantity_reserved),
            "weighted_avg_cost": str(r.weighted_avg_cost),
        }
        for r in rows
    ]


@router.post("/adjustments", response_model=StockMovementResponse, status_code=status.HTTP_201_CREATED)
def adjust_stock(
    payload: StockAdjustmentRequest,
    tenant: TenantContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> StockMovementResponse:
    return StockMovementResponse.model_validate(InventoryService(db).adjust_stock(tenant, payload))


@router.get("/movements", response_model=list[StockMovementResponse])
def list_movements(
    item_id: uuid.UUID | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[StockMovementResponse]:
    stmt = select(StockMovement).where(StockMovement.organization_id == tenant.organization_id)
    if item_id:
        stmt = stmt.where(StockMovement.item_id == item_id)
    rows = db.scalars(stmt.order_by(StockMovement.movement_at.desc()).limit(limit)).all()
    return [StockMovementResponse.model_validate(r) for r in rows]


@router.post("/transfers", status_code=status.HTTP_201_CREATED)
def create_transfer(
    payload: StockTransferCreate,
    tenant: TenantContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tr = InventoryService(db).create_transfer(tenant, payload)
    return {"id": str(tr.id), "transfer_number": tr.transfer_number, "status": tr.status}


@router.post("/transfers/{transfer_id}/receive")
def receive_transfer(
    transfer_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("inventory:write")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    tr = InventoryService(db).receive_transfer(tenant, transfer_id)
    return {"id": str(tr.id), "transfer_number": tr.transfer_number, "status": tr.status}


@router.get("/transfers")
def list_transfers(
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(StockTransfer).where(StockTransfer.organization_id == tenant.organization_id)
    ).all()
    return [
        {
            "id": str(r.id),
            "transfer_number": r.transfer_number,
            "from_warehouse_id": str(r.from_warehouse_id),
            "to_warehouse_id": str(r.to_warehouse_id),
            "status": r.status,
        }
        for r in rows
    ]


@router.post("/reconciliations", status_code=status.HTTP_201_CREATED)
def reconcile_inventory(
    payload: ReconciliationCreate,
    tenant: TenantContext = Depends(require_permissions("inventory:reconcile")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rec = InventoryService(db).reconcile_inventory(tenant, payload)
    return {
        "id": str(rec.id),
        "reconciliation_number": rec.reconciliation_number,
        "status": rec.status,
        "journal_entry_id": str(rec.journal_entry_id) if rec.journal_entry_id else None,
        "lines": rec.lines_json,
    }


@router.get("/alerts/reorder")
def get_reorder_alerts(
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return InventoryService(db).get_reorder_alerts(tenant)


@router.get("/alerts/expiring-batches")
def get_expiring_batches(
    within_days: int = Query(default=30, ge=1, le=365),
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return InventoryService(db).get_expiring_batches(tenant, within_days=within_days)


@router.get("/reports/valuation")
def get_valuation_summary(
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return InventoryService(db).get_valuation_summary(tenant)


@router.get("/analytics/abc-xyz")
def get_abc_xyz_classification(
    lookback_days: int = Query(default=90, ge=7, le=365),
    tenant: TenantContext = Depends(require_permissions("inventory:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return InventoryABCXYZService(db).classify_abc_xyz(tenant, lookback_days=lookback_days)
