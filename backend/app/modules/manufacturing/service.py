"""Manufacturing & Production engine: BOM explosion, MRP planning, WIP/FG GL accounting, and QC."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.schemas import JournalEntryCreate, JournalLineInput
from app.modules.inventory.models import InventoryItem, StockLevel
from app.modules.inventory.schemas import StockAdjustmentRequest
from app.modules.inventory.service import InventoryService
from app.modules.manufacturing.models import (
    BOMComponent,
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
)
from app.modules.procurement.models import PurchaseOrder, PurchaseOrderLine


class ManufacturingService:
    """Manages Bills of Materials, MRP net-requirement explosion, Work Orders, WIP/FG GL, and QC."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_work_center(
        self, tenant: TenantContext, payload: WorkCenterCreate, *, is_sample_data: bool = False
    ) -> WorkCenter:
        code = payload.code.strip().upper()
        dup = self.db.scalar(
            select(WorkCenter).where(
                WorkCenter.organization_id == tenant.organization_id,
                WorkCenter.code == code,
                WorkCenter.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"WorkCenter '{code}' already exists.")
        wc = WorkCenter(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            code=code,
            name=payload.name.strip(),
            hourly_overhead_rate=payload.hourly_overhead_rate,
            daily_capacity_hours=payload.daily_capacity_hours,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(wc)
        self.db.flush()
        return wc

    def create_bom(
        self, tenant: TenantContext, payload: BOMCreate, *, is_sample_data: bool = False
    ) -> BillOfMaterials:
        code = payload.bom_code.strip().upper()
        dup = self.db.scalar(
            select(BillOfMaterials).where(
                BillOfMaterials.organization_id == tenant.organization_id,
                BillOfMaterials.bom_code == code,
                BillOfMaterials.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"BOM '{code}' already exists.")
        bom = BillOfMaterials(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            bom_code=code,
            finished_item_id=payload.finished_item_id,
            output_quantity=payload.output_quantity,
            work_center_id=payload.work_center_id,
            routing_hours_per_batch=payload.routing_hours_per_batch,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(bom)
        self.db.flush()
        for comp in payload.components:
            self.db.add(
                BOMComponent(
                    organization_id=tenant.organization_id,
                    company_id=tenant.company_id,
                    bom_id=bom.id,
                    component_item_id=comp.component_item_id,
                    quantity_required=comp.quantity_required,
                    scrap_factor_percent=comp.scrap_factor_percent,
                    is_sample_data=is_sample_data,
                    created_by=tenant.user_id,
                    updated_by=tenant.user_id,
                )
            )
        self.db.flush()
        return self.db.scalar(
            select(BillOfMaterials).options(selectinload(BillOfMaterials.components)).where(BillOfMaterials.id == bom.id)
        )

    def run_mrp_explosion(
        self, tenant: TenantContext, bom_id: uuid.UUID, target_quantity: Decimal
    ) -> dict[str, Any]:
        """Compute gross/net material requirements considering scrap, on-hand stock, and open POs."""
        bom = self.db.scalar(
            select(BillOfMaterials).options(selectinload(BillOfMaterials.components)).where(BillOfMaterials.id == bom_id)
        )
        if bom is None or bom.is_deleted:
            raise ResourceNotFoundError("BOM not found.")
        tenant.assert_same_organization(bom.organization_id)

        batch_factor = target_quantity / bom.output_quantity
        requirements = []
        for comp in bom.components:
            item = self.db.get(InventoryItem, comp.component_item_id)
            gross_qty = (
                comp.quantity_required * batch_factor * (Decimal("1.00") + comp.scrap_factor_percent / Decimal("100"))
            ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)

            on_hand = self.db.scalar(
                select(func.coalesce(func.sum(StockLevel.quantity_on_hand - StockLevel.quantity_reserved), 0)).where(
                    StockLevel.organization_id == tenant.organization_id,
                    StockLevel.item_id == comp.component_item_id,
                )
            ) or Decimal("0.000")

            open_po_qty = self.db.scalar(
                select(func.coalesce(func.sum(PurchaseOrderLine.ordered_quantity - PurchaseOrderLine.received_quantity), 0))
                .join(PurchaseOrder, PurchaseOrder.id == PurchaseOrderLine.purchase_order_id)
                .where(
                    PurchaseOrder.organization_id == tenant.organization_id,
                    PurchaseOrder.status.in_(["APPROVED", "PARTIALLY_RECEIVED"]),
                    PurchaseOrderLine.item_id == comp.component_item_id,
                )
            ) or Decimal("0.000")

            net_shortage = max(Decimal("0.000"), gross_qty - Decimal(str(on_hand)) - Decimal(str(open_po_qty)))
            requirements.append(
                {
                    "component_item_id": str(comp.component_item_id),
                    "sku": item.sku if item else "",
                    "name": item.name if item else "",
                    "gross_required": str(gross_qty),
                    "available_stock": str(Decimal(str(on_hand))),
                    "open_po_supply": str(Decimal(str(open_po_qty))),
                    "net_shortage": str(net_shortage),
                }
            )
        return {
            "bom_code": bom.bom_code,
            "target_quantity": str(target_quantity),
            "estimated_routing_hours": str((bom.routing_hours_per_batch * batch_factor).quantize(Decimal("0.01"))),
            "materials": requirements,
        }

    def create_work_order(
        self, tenant: TenantContext, payload: WorkOrderCreate, *, is_sample_data: bool = False
    ) -> WorkOrder:
        bom = self.db.get(BillOfMaterials, payload.bom_id)
        if bom is None or bom.is_deleted:
            raise ResourceNotFoundError("BOM not found.")
        tenant.assert_same_organization(bom.organization_id)
        wo = WorkOrder(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            wo_number=payload.wo_number.strip().upper(),
            bom_id=bom.id,
            finished_item_id=bom.finished_item_id,
            warehouse_id=payload.warehouse_id,
            work_center_id=bom.work_center_id,
            planned_quantity=payload.planned_quantity,
            scheduled_start=payload.scheduled_start,
            scheduled_end=payload.scheduled_end,
            status="PLANNED",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(wo)
        self.db.flush()
        return wo

    def release_work_order(
        self, tenant: TenantContext, wo_id: uuid.UUID, issue_date: date
    ) -> WorkOrder:
        """Issue BOM raw materials from warehouse to WIP inventory and post WIP GL journal."""
        wo = self.db.get(WorkOrder, wo_id)
        if wo is None or wo.is_deleted:
            raise ResourceNotFoundError("Work order not found.")
        tenant.assert_same_organization(wo.organization_id)
        if wo.status != "PLANNED":
            raise BusinessRuleViolationError("Work order must be in PLANNED status to release.")

        bom = self.db.scalar(
            select(BillOfMaterials).options(selectinload(BillOfMaterials.components)).where(BillOfMaterials.id == wo.bom_id)
        )
        batch_factor = wo.planned_quantity / bom.output_quantity
        inv_svc = InventoryService(self.db)
        total_mat_cost = Decimal("0.00")

        for comp in bom.components:
            qty_needed = (
                comp.quantity_required * batch_factor * (Decimal("1.00") + comp.scrap_factor_percent / Decimal("100"))
            ).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
            mv = inv_svc.adjust_stock(
                tenant,
                StockAdjustmentRequest(
                    item_id=comp.component_item_id,
                    warehouse_id=wo.warehouse_id,
                    quantity_delta=-qty_needed,
                    movement_type="ISSUE",
                    source_module="MANUFACTURING_ISSUE",
                    reference_number=wo.wo_number,
                ),
                is_sample_data=wo.is_sample_data,
            )
            total_mat_cost += mv.total_cost

        overhead = Decimal("0.00")
        if bom.work_center_id:
            wc = self.db.get(WorkCenter, bom.work_center_id)
            if wc:
                overhead = (wc.hourly_overhead_rate * bom.routing_hours_per_batch * batch_factor).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )

        if total_mat_cost > 0:
            gl = GeneralLedgerService(self.db)
            wip_acct = gl.get_account_by_code(tenant, wo.company_id, "1250")
            inv_acct = gl.get_account_by_code(tenant, wo.company_id, "1200")
            je = gl.create_journal_entry(
                tenant,
                JournalEntryCreate(
                    company_id=wo.company_id,
                    entry_number=f"WIP-{wo.wo_number}",
                    posting_date=issue_date,
                    source_module="MANUFACTURING",
                    source_document_id=wo.id,
                    reference=wo.wo_number,
                    description=f"Raw material issue to WIP for {wo.wo_number}",
                    auto_post=True,
                    lines=[
                        JournalLineInput(account_id=wip_acct.id, description=f"WIP Issue {wo.wo_number}", debit=total_mat_cost),
                        JournalLineInput(account_id=inv_acct.id, description=f"Raw Material Issue {wo.wo_number}", credit=total_mat_cost),
                    ],
                ),
                is_sample_data=wo.is_sample_data,
            )
            wo.wip_journal_entry_id = je.id

        wo.actual_material_cost = total_mat_cost
        wo.actual_overhead_cost = overhead
        wo.status = "IN_PROGRESS"
        self.db.flush()
        return wo

    def record_quality_inspection(
        self, tenant: TenantContext, payload: QualityInspectionCreate
    ) -> QualityInspection:
        wo = self.db.get(WorkOrder, payload.work_order_id)
        if wo is None or wo.is_deleted:
            raise ResourceNotFoundError("Work order not found.")
        tenant.assert_same_organization(wo.organization_id)
        result = "FAILED" if payload.defects_found > 0 else "PASSED"
        qc = QualityInspection(
            organization_id=tenant.organization_id,
            company_id=wo.company_id,
            work_order_id=wo.id,
            inspection_number=payload.inspection_number.strip().upper(),
            inspected_date=payload.inspected_date,
            sample_size=payload.sample_size,
            defects_found=payload.defects_found,
            result=result,
            metrics_json=payload.metrics,
            notes=payload.notes,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(qc)
        self.db.flush()
        return qc

    def complete_work_order(
        self,
        tenant: TenantContext,
        wo_id: uuid.UUID,
        produced_quantity: Decimal,
        scrap_quantity: Decimal,
        completion_date: date,
    ) -> WorkOrder:
        """Receive finished goods into warehouse at rolled-up unit cost and clear WIP GL."""
        wo = self.db.get(WorkOrder, wo_id)
        if wo is None or wo.is_deleted:
            raise ResourceNotFoundError("Work order not found.")
        tenant.assert_same_organization(wo.organization_id)
        if wo.status != "IN_PROGRESS":
            raise BusinessRuleViolationError("Work order must be IN_PROGRESS before completion.")
        if produced_quantity <= 0:
            raise BusinessRuleViolationError("Produced quantity must be positive.")

        total_prod_cost = wo.actual_material_cost
        unit_cost = (total_prod_cost / produced_quantity).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

        InventoryService(self.db).adjust_stock(
            tenant,
            StockAdjustmentRequest(
                item_id=wo.finished_item_id,
                warehouse_id=wo.warehouse_id,
                quantity_delta=produced_quantity,
                unit_cost=unit_cost,
                movement_type="RECEIPT",
                source_module="MANUFACTURING_FG",
                reference_number=wo.wo_number,
            ),
            is_sample_data=wo.is_sample_data,
        )

        if total_prod_cost > 0:
            gl = GeneralLedgerService(self.db)
            inv_acct = gl.get_account_by_code(tenant, wo.company_id, "1200")
            wip_acct = gl.get_account_by_code(tenant, wo.company_id, "1250")
            je = gl.create_journal_entry(
                tenant,
                JournalEntryCreate(
                    company_id=wo.company_id,
                    entry_number=f"FG-{wo.wo_number}",
                    posting_date=completion_date,
                    source_module="MANUFACTURING",
                    source_document_id=wo.id,
                    reference=wo.wo_number,
                    description=f"Finished goods completion for {wo.wo_number}",
                    auto_post=True,
                    lines=[
                        JournalLineInput(account_id=inv_acct.id, description=f"FG Receipt {wo.wo_number}", debit=total_prod_cost),
                        JournalLineInput(account_id=wip_acct.id, description=f"WIP Completion {wo.wo_number}", credit=total_prod_cost),
                    ],
                ),
                is_sample_data=wo.is_sample_data,
            )
            wo.fg_journal_entry_id = je.id

        wo.produced_quantity = produced_quantity
        wo.scrap_quantity = scrap_quantity
        wo.status = "COMPLETED"
        self.db.flush()
        return wo
