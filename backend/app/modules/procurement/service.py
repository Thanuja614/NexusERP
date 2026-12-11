"""Procurement & Vendor Management domain service with Inventory & Finance GL integration."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.finance.ap_ar_service import FinanceOperationsService
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.schemas import FinancialInvoiceCreate, JournalEntryCreate, JournalLineInput
from app.modules.inventory.schemas import StockAdjustmentRequest
from app.modules.inventory.service import InventoryService
from app.modules.procurement.models import (
    GoodsReceiptNote,
    PurchaseOrder,
    PurchaseOrderLine,
    PurchaseRequisition,
    RequestForQuotation,
    Vendor,
    VendorContract,
    VendorQuotation,
)
from app.modules.procurement.schemas import (
    GoodsReceiptCreate,
    PurchaseOrderCreate,
    PurchaseRequisitionCreate,
    RFQCreate,
    VendorContractCreate,
    VendorCreate,
    VendorQuotationCreate,
)


class ProcurementService:
    """Manages Procure-to-Pay workflow from reorder/PR through RFQ, PO, GRN, 3-way match, and scorecards."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_vendor(
        self, tenant: TenantContext, payload: VendorCreate, *, is_sample_data: bool = False
    ) -> Vendor:
        code = payload.vendor_code.strip().upper()
        dup = self.db.scalar(
            select(Vendor).where(
                Vendor.organization_id == tenant.organization_id,
                Vendor.vendor_code == code,
                Vendor.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Vendor '{code}' already exists.")
        vendor = Vendor(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            vendor_code=code,
            name=payload.name.strip(),
            tax_id=payload.tax_id,
            email=payload.email,
            phone=payload.phone,
            currency=payload.currency.upper(),
            payment_terms_days=payload.payment_terms_days,
            category=payload.category.upper(),
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(vendor)
        self.db.flush()
        return vendor

    def create_contract(self, tenant: TenantContext, payload: VendorContractCreate) -> VendorContract:
        vendor = self.db.get(Vendor, payload.vendor_id)
        if vendor is None or vendor.is_deleted:
            raise ResourceNotFoundError("Vendor not found.")
        tenant.assert_same_organization(vendor.organization_id)
        if payload.end_date <= payload.start_date:
            raise BusinessRuleViolationError("Contract end_date must follow start_date.")
        contract = VendorContract(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            vendor_id=vendor.id,
            contract_number=payload.contract_number.strip().upper(),
            title=payload.title.strip(),
            start_date=payload.start_date,
            end_date=payload.end_date,
            committed_spend=payload.committed_spend,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(contract)
        self.db.flush()
        return contract

    def create_requisition(
        self, tenant: TenantContext, payload: PurchaseRequisitionCreate, *, source: str = "MANUAL"
    ) -> PurchaseRequisition:
        req = PurchaseRequisition(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            req_number=payload.req_number.strip().upper(),
            department_id=payload.department_id,
            requested_by_user_id=tenant.user_id,
            required_by_date=payload.required_by_date,
            source=source,
            status="PENDING_APPROVAL",
            lines_json=payload.lines,
            notes=payload.notes,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(req)
        self.db.flush()
        return req

    def generate_reorder_requisition(self, tenant: TenantContext) -> PurchaseRequisition | None:
        """Scan low-stock items and automatically generate a consolidated Purchase Requisition."""
        alerts = InventoryService(self.db).get_reorder_alerts(tenant)
        if not alerts:
            return None
        lines = [
            {
                "item_id": a["item_id"],
                "sku": a["sku"],
                "name": a["name"],
                "quantity": a["recommended_order_qty"],
            }
            for a in alerts
        ]
        req_num = f"PR-AUTO-{uuid.uuid4().hex[:8].upper()}"
        return self.create_requisition(
            tenant,
            PurchaseRequisitionCreate(
                req_number=req_num,
                required_by_date=date.today() + timedelta(days=7),
                lines=lines,
                notes="Auto-generated from Inventory Reorder Level Engine.",
            ),
            source="AUTO_REORDER",
        )

    def create_rfq(self, tenant: TenantContext, payload: RFQCreate) -> RequestForQuotation:
        rfq = RequestForQuotation(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            rfq_number=payload.rfq_number.strip().upper(),
            requisition_id=payload.requisition_id,
            due_date=payload.due_date,
            items_json=payload.items,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(rfq)
        self.db.flush()
        return rfq

    def submit_vendor_quotation(
        self, tenant: TenantContext, payload: VendorQuotationCreate
    ) -> VendorQuotation:
        rfq = self.db.get(RequestForQuotation, payload.rfq_id)
        vendor = self.db.get(Vendor, payload.vendor_id)
        if rfq is None or vendor is None:
            raise ResourceNotFoundError("RFQ or vendor not found.")
        tenant.assert_same_organization(rfq.organization_id)
        tenant.assert_same_organization(vendor.organization_id)
        vq = VendorQuotation(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            rfq_id=rfq.id,
            vendor_id=vendor.id,
            quote_number=payload.quote_number.strip().upper(),
            quoted_total=payload.quoted_total,
            lead_time_days=payload.lead_time_days,
            lines_json=payload.lines,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(vq)
        self.db.flush()
        return vq

    def evaluate_rfq_quotes(self, tenant: TenantContext, rfq_id: uuid.UUID) -> list[dict[str, Any]]:
        """Rank vendor quotations by weighted total price, lead time, and vendor reliability."""
        rfq = self.db.get(RequestForQuotation, rfq_id)
        if rfq is None:
            raise ResourceNotFoundError("RFQ not found.")
        tenant.assert_same_organization(rfq.organization_id)
        quotes = list(
            self.db.scalars(
                select(VendorQuotation).where(VendorQuotation.rfq_id == rfq.id)
            ).all()
        )
        if not quotes:
            return []
        min_price = min(Decimal(q.quoted_total) for q in quotes)
        min_lead = min(q.lead_time_days for q in quotes)
        ranked = []
        for q in quotes:
            v = self.db.get(Vendor, q.vendor_id)
            price_score = float(min_price / Decimal(q.quoted_total)) * 60.0 if q.quoted_total > 0 else 0.0
            lead_score = (min_lead / q.lead_time_days) * 20.0 if q.lead_time_days > 0 else 0.0
            rel_score = (float(v.reliability_score) / 100.0) * 20.0 if v else 10.0
            total_score = round(price_score + lead_score + rel_score, 2)
            ranked.append(
                {
                    "quotation_id": str(q.id),
                    "vendor_id": str(q.vendor_id),
                    "vendor_name": v.name if v else "",
                    "quote_number": q.quote_number,
                    "quoted_total": str(q.quoted_total),
                    "lead_time_days": q.lead_time_days,
                    "composite_score": total_score,
                }
            )
        ranked.sort(key=lambda x: x["composite_score"], reverse=True)
        return ranked

    def create_purchase_order(
        self, tenant: TenantContext, payload: PurchaseOrderCreate, *, is_sample_data: bool = False
    ) -> PurchaseOrder:
        po_num = payload.po_number.strip().upper()
        dup = self.db.scalar(
            select(PurchaseOrder).where(
                PurchaseOrder.organization_id == tenant.organization_id,
                PurchaseOrder.po_number == po_num,
                PurchaseOrder.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Purchase order '{po_num}' already exists.")

        vendor = self.db.get(Vendor, payload.vendor_id)
        if vendor is None or vendor.is_deleted or not vendor.is_approved:
            raise BusinessRuleViolationError("Vendor not found or not approved for ordering.")
        tenant.assert_same_organization(vendor.organization_id)

        subtotal = Decimal("0.00")
        line_objs: list[PurchaseOrderLine] = []
        for line in payload.lines:
            lt = (line.ordered_quantity * line.unit_price).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            subtotal += lt
            line_objs.append(
                PurchaseOrderLine(
                    organization_id=tenant.organization_id,
                    company_id=payload.company_id,
                    item_id=line.item_id,
                    description=line.description,
                    ordered_quantity=line.ordered_quantity,
                    received_quantity=Decimal("0.000"),
                    unit_price=line.unit_price,
                    line_total=lt,
                    is_sample_data=is_sample_data,
                    created_by=tenant.user_id,
                    updated_by=tenant.user_id,
                )
            )

        tax_amount = (subtotal * payload.tax_rate_percent / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        po = PurchaseOrder(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            po_number=po_num,
            vendor_id=vendor.id,
            warehouse_id=payload.warehouse_id,
            requisition_id=payload.requisition_id,
            order_date=payload.order_date,
            expected_delivery_date=payload.expected_delivery_date,
            currency=payload.currency.upper(),
            subtotal=subtotal,
            tax_amount=tax_amount,
            total_amount=subtotal + tax_amount,
            status="PENDING_APPROVAL",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(po)
        self.db.flush()
        for lo in line_objs:
            lo.purchase_order_id = po.id
            self.db.add(lo)
        self.db.flush()
        return self.get_purchase_order(tenant, po.id)

    def get_purchase_order(self, tenant: TenantContext, po_id: uuid.UUID) -> PurchaseOrder:
        po = self.db.scalar(
            select(PurchaseOrder)
            .options(selectinload(PurchaseOrder.lines))
            .where(PurchaseOrder.id == po_id, PurchaseOrder.is_deleted.is_(False))
        )
        if po is None:
            raise ResourceNotFoundError("Purchase order not found.")
        tenant.assert_same_organization(po.organization_id)
        return po

    def approve_purchase_order(self, tenant: TenantContext, po_id: uuid.UUID) -> PurchaseOrder:
        po = self.get_purchase_order(tenant, po_id)
        if po.status != "PENDING_APPROVAL":
            raise BusinessRuleViolationError(f"Purchase order is in status '{po.status}', cannot approve.")
        po.status = "APPROVED"
        po.approved_by_user_id = tenant.user_id
        po.approved_at = utcnow()
        self.db.flush()
        return po

    def record_goods_receipt(
        self, tenant: TenantContext, payload: GoodsReceiptCreate
    ) -> GoodsReceiptNote:
        """Record GRN: update PO received qty, update Inventory stock/WAC, post Inventory/GRNI GL, and optionally create 3-way matched AP Bill."""
        po = self.get_purchase_order(tenant, payload.purchase_order_id)
        if po.status not in {"APPROVED", "PARTIALLY_RECEIVED"}:
            raise BusinessRuleViolationError("PO must be APPROVED before receiving goods.")

        dup = self.db.scalar(
            select(GoodsReceiptNote).where(
                GoodsReceiptNote.organization_id == tenant.organization_id,
                GoodsReceiptNote.grn_number == payload.grn_number.strip().upper(),
            )
        )
        if dup is not None:
            raise ConflictError(f"GRN '{payload.grn_number}' already exists.")

        inv_svc = InventoryService(self.db)
        po_line_map = {line_item.id: line_item for line_item in po.lines}
        received_value = Decimal("0.00")
        total_rejected = Decimal("0.000")
        grn_lines_payload = []

        for gline in payload.lines:
            po_line = po_line_map.get(gline.po_line_id)
            if po_line is None:
                raise ResourceNotFoundError(f"PO line '{gline.po_line_id}' does not belong to this PO.")
            remaining = po_line.ordered_quantity - po_line.received_quantity
            if gline.accepted_quantity > remaining:
                raise BusinessRuleViolationError(
                    f"Accepted qty ({gline.accepted_quantity}) exceeds remaining PO qty ({remaining})."
                )
            if gline.accepted_quantity > 0:
                inv_svc.adjust_stock(
                    tenant,
                    StockAdjustmentRequest(
                        item_id=po_line.item_id,
                        warehouse_id=po.warehouse_id,
                        quantity_delta=gline.accepted_quantity,
                        unit_cost=po_line.unit_price,
                        batch_number=gline.batch_number,
                        expiry_date=gline.expiry_date,
                        serial_codes=gline.serial_codes,
                        movement_type="RECEIPT",
                        source_module="PROCUREMENT_GRN",
                        reference_number=payload.grn_number,
                    ),
                    is_sample_data=po.is_sample_data,
                )
                po_line.received_quantity += gline.accepted_quantity
                line_val = (gline.accepted_quantity * po_line.unit_price).quantize(
                    Decimal("0.01"), rounding=ROUND_HALF_UP
                )
                received_value += line_val
            total_rejected += gline.rejected_quantity
            grn_lines_payload.append(
                {
                    "po_line_id": str(po_line.id),
                    "item_id": str(po_line.item_id),
                    "accepted_qty": str(gline.accepted_quantity),
                    "rejected_qty": str(gline.rejected_quantity),
                    "unit_price": str(po_line.unit_price),
                }
            )

        all_received = all(line_item.received_quantity >= line_item.ordered_quantity for line_item in po.lines)
        po.status = "RECEIVED" if all_received else "PARTIALLY_RECEIVED"
        qc_status = "PARTIAL_REJECT" if total_rejected > 0 else "PASSED"

        # Update vendor reliability score based on timeliness and QC
        vendor = self.db.get(Vendor, po.vendor_id)
        if vendor is not None:
            on_time = payload.receipt_date <= po.expected_delivery_date
            delta = Decimal("0.00")
            if not on_time:
                delta -= Decimal("3.00")
            if total_rejected > 0:
                delta -= Decimal("5.00")
            if on_time and total_rejected == 0:
                delta += Decimal("0.50")
            vendor.reliability_score = max(Decimal("0.00"), min(Decimal("100.00"), vendor.reliability_score + delta))

        gl = GeneralLedgerService(self.db)
        je_id = None
        ap_inv_id = None
        if received_value > 0:
            inv_acct = gl.get_account_by_code(tenant, payload.company_id, "1200")
            grni_acct = gl.get_account_by_code(tenant, payload.company_id, "2050")
            je = gl.create_journal_entry(
                tenant,
                JournalEntryCreate(
                    company_id=payload.company_id,
                    entry_number=f"GRN-{payload.grn_number.strip().upper()}",
                    posting_date=payload.receipt_date,
                    source_module="PROCUREMENT",
                    reference=po.po_number,
                    description=f"Goods Receipt {payload.grn_number} for PO {po.po_number}",
                    currency=po.currency,
                    auto_post=True,
                    lines=[
                        JournalLineInput(account_id=inv_acct.id, description=f"Inventory Receipt {payload.grn_number}", debit=received_value),
                        JournalLineInput(account_id=grni_acct.id, description=f"GRNI Clearing {payload.grn_number}", credit=received_value),
                    ],
                ),
                is_sample_data=po.is_sample_data,
            )
            je_id = je.id

            if payload.create_vendor_bill and vendor is not None:
                bill_num = payload.vendor_invoice_number or f"BILL-{payload.grn_number.strip().upper()}"
                tax_ratio = (po.tax_amount / po.subtotal) if po.subtotal > 0 else Decimal("0.00")
                bill_tax = (received_value * tax_ratio).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                ap_inv = FinanceOperationsService(self.db).create_invoice(
                    tenant,
                    FinancialInvoiceCreate(
                        company_id=payload.company_id,
                        invoice_type="PAYABLE",
                        invoice_number=bill_num,
                        counterparty_type="VENDOR",
                        counterparty_id=vendor.id,
                        counterparty_name=vendor.name,
                        source_order_id=po.id,
                        issue_date=payload.receipt_date,
                        due_date=payload.receipt_date + timedelta(days=vendor.payment_terms_days),
                        currency=po.currency,
                        subtotal=received_value,
                        tax_amount=bill_tax,
                        offset_account_code="2050",
                        post_immediately=True,
                    ),
                    is_sample_data=po.is_sample_data,
                )
                ap_inv_id = ap_inv.id

        grn = GoodsReceiptNote(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            grn_number=payload.grn_number.strip().upper(),
            purchase_order_id=po.id,
            warehouse_id=po.warehouse_id,
            receipt_date=payload.receipt_date,
            qc_status=qc_status,
            received_lines_json=grn_lines_payload,
            journal_entry_id=je_id,
            ap_invoice_id=ap_inv_id,
            is_sample_data=po.is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(grn)
        self.db.flush()
        return grn

    def procurement_analytics(self, tenant: TenantContext) -> dict[str, Any]:
        """Compute vendor spend ranking, reliability scorecards, and open PO volume."""
        rows = self.db.execute(
            select(
                Vendor.id,
                Vendor.vendor_code,
                Vendor.name,
                Vendor.reliability_score,
                func.count(PurchaseOrder.id).label("po_count"),
                func.coalesce(func.sum(PurchaseOrder.total_amount), 0).label("total_spend"),
            )
            .outerjoin(PurchaseOrder, PurchaseOrder.vendor_id == Vendor.id)
            .where(Vendor.organization_id == tenant.organization_id, Vendor.is_deleted.is_(False))
            .group_by(Vendor.id, Vendor.vendor_code, Vendor.name, Vendor.reliability_score)
            .order_by(func.coalesce(func.sum(PurchaseOrder.total_amount), 0).desc())
        ).all()
        return {
            "vendors": [
                {
                    "vendor_id": str(r.id),
                    "vendor_code": r.vendor_code,
                    "name": r.name,
                    "reliability_score": str(r.reliability_score),
                    "po_count": int(r.po_count),
                    "total_spend": str(Decimal(str(r.total_spend)).quantize(Decimal("0.01"))),
                }
                for r in rows
            ]
        }
