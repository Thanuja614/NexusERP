"""Procurement & Vendor Management REST API endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.tenancy import TenantContext
from app.db.session import get_db
from app.modules.iam.dependencies import require_permissions
from app.modules.procurement.models import (
    GoodsReceiptNote,
    PurchaseOrder,
    PurchaseRequisition,
    Vendor,
)
from app.modules.procurement.schemas import (
    GoodsReceiptCreate,
    PurchaseOrderCreate,
    PurchaseOrderResponse,
    PurchaseRequisitionCreate,
    RFQCreate,
    VendorContractCreate,
    VendorCreate,
    VendorQuotationCreate,
    VendorResponse,
)
from app.modules.procurement.service import ProcurementService

router = APIRouter(prefix="/procurement", tags=["Procurement & Vendor Management"])


@router.get("/vendors", response_model=list[VendorResponse])
def list_vendors(
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> list[VendorResponse]:
    rows = db.scalars(
        select(Vendor)
        .where(Vendor.organization_id == tenant.organization_id, Vendor.is_deleted.is_(False))
        .order_by(Vendor.vendor_code)
    ).all()
    return [VendorResponse.model_validate(r) for r in rows]


@router.post("/vendors", response_model=VendorResponse, status_code=status.HTTP_201_CREATED)
def create_vendor(
    payload: VendorCreate,
    tenant: TenantContext = Depends(require_permissions("procurement.po:manage")),
    db: Session = Depends(get_db),
) -> VendorResponse:
    return VendorResponse.model_validate(ProcurementService(db).create_vendor(tenant, payload))


@router.post("/contracts", status_code=status.HTTP_201_CREATED)
def create_contract(
    payload: VendorContractCreate,
    tenant: TenantContext = Depends(require_permissions("procurement.po:approve")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    c = ProcurementService(db).create_contract(tenant, payload)
    return {"id": str(c.id), "contract_number": c.contract_number, "status": c.status}


@router.post("/requisitions", status_code=status.HTTP_201_CREATED)
def create_requisition(
    payload: PurchaseRequisitionCreate,
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    pr = ProcurementService(db).create_requisition(tenant, payload)
    return {"id": str(pr.id), "req_number": pr.req_number, "status": pr.status, "source": pr.source}


@router.post("/requisitions/auto-reorder")
def auto_reorder_requisition(
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    pr = ProcurementService(db).generate_reorder_requisition(tenant)
    if pr is None:
        return {"generated": False, "message": "No items below reorder level."}
    return {"generated": True, "id": str(pr.id), "req_number": pr.req_number, "lines": pr.lines_json}


@router.get("/requisitions")
def list_requisitions(
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(PurchaseRequisition)
        .where(PurchaseRequisition.organization_id == tenant.organization_id, PurchaseRequisition.is_deleted.is_(False))
        .order_by(PurchaseRequisition.created_at.desc())
    ).all()
    return [
        {
            "id": str(r.id),
            "req_number": r.req_number,
            "source": r.source,
            "status": r.status,
            "required_by_date": str(r.required_by_date),
            "lines": r.lines_json,
        }
        for r in rows
    ]


@router.post("/rfqs", status_code=status.HTTP_201_CREATED)
def create_rfq(
    payload: RFQCreate,
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    rfq = ProcurementService(db).create_rfq(tenant, payload)
    return {"id": str(rfq.id), "rfq_number": rfq.rfq_number, "status": rfq.status}


@router.post("/rfqs/quotations", status_code=status.HTTP_201_CREATED)
def submit_vendor_quotation(
    payload: VendorQuotationCreate,
    tenant: TenantContext = Depends(require_permissions("procurement.po:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    vq = ProcurementService(db).submit_vendor_quotation(tenant, payload)
    return {"id": str(vq.id), "quote_number": vq.quote_number, "quoted_total": str(vq.quoted_total)}


@router.get("/rfqs/{rfq_id}/evaluate")
def evaluate_rfq(
    rfq_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return ProcurementService(db).evaluate_rfq_quotes(tenant, rfq_id)


@router.get("/purchase-orders", response_model=list[PurchaseOrderResponse])
def list_purchase_orders(
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> list[PurchaseOrderResponse]:
    rows = db.scalars(
        select(PurchaseOrder)
        .options(selectinload(PurchaseOrder.lines))
        .where(PurchaseOrder.organization_id == tenant.organization_id, PurchaseOrder.is_deleted.is_(False))
        .order_by(PurchaseOrder.order_date.desc())
    ).all()
    return [PurchaseOrderResponse.model_validate(r) for r in rows]


@router.post("/purchase-orders", response_model=PurchaseOrderResponse, status_code=status.HTTP_201_CREATED)
def create_purchase_order(
    payload: PurchaseOrderCreate,
    tenant: TenantContext = Depends(require_permissions("procurement.po:manage")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return PurchaseOrderResponse.model_validate(ProcurementService(db).create_purchase_order(tenant, payload))


@router.post("/purchase-orders/{po_id}/approve", response_model=PurchaseOrderResponse)
def approve_purchase_order(
    po_id: uuid.UUID,
    tenant: TenantContext = Depends(require_permissions("procurement.po:approve")),
    db: Session = Depends(get_db),
) -> PurchaseOrderResponse:
    return PurchaseOrderResponse.model_validate(ProcurementService(db).approve_purchase_order(tenant, po_id))


@router.post("/goods-receipts", status_code=status.HTTP_201_CREATED)
def record_goods_receipt(
    payload: GoodsReceiptCreate,
    tenant: TenantContext = Depends(require_permissions("procurement.po:manage")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    grn = ProcurementService(db).record_goods_receipt(tenant, payload)
    return {
        "id": str(grn.id),
        "grn_number": grn.grn_number,
        "qc_status": grn.qc_status,
        "journal_entry_id": str(grn.journal_entry_id) if grn.journal_entry_id else None,
        "ap_invoice_id": str(grn.ap_invoice_id) if grn.ap_invoice_id else None,
    }


@router.get("/goods-receipts")
def list_goods_receipts(
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(GoodsReceiptNote)
        .where(GoodsReceiptNote.organization_id == tenant.organization_id, GoodsReceiptNote.is_deleted.is_(False))
        .order_by(GoodsReceiptNote.receipt_date.desc())
    ).all()
    return [
        {
            "id": str(r.id),
            "grn_number": r.grn_number,
            "purchase_order_id": str(r.purchase_order_id),
            "receipt_date": str(r.receipt_date),
            "qc_status": r.qc_status,
        }
        for r in rows
    ]


@router.get("/analytics")
def get_procurement_analytics(
    tenant: TenantContext = Depends(require_permissions("procurement.pr:create")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return ProcurementService(db).procurement_analytics(tenant)
