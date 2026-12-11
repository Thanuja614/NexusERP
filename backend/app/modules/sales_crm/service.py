"""Sales & CRM domain service: O2C pipeline, credit limit checks, stock reservations, COGS & AR GL posting."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import BusinessRuleViolationError, ConflictError, ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.modules.finance.ap_ar_service import FinanceOperationsService
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.models import FinancialInvoice
from app.modules.finance.schemas import FinancialInvoiceCreate, JournalEntryCreate, JournalLineInput
from app.modules.inventory.schemas import StockAdjustmentRequest
from app.modules.inventory.service import InventoryService
from app.modules.products.models import ProductMaster
from app.modules.sales_crm.models import (
    Customer,
    CustomerCommunication,
    Opportunity,
    SalesLead,
    SalesOrder,
    SalesOrderLine,
    SalesQuotation,
    SalesTarget,
)
from app.modules.sales_crm.schemas import (
    CommunicationCreate,
    CustomerCreate,
    LeadCreate,
    OpportunityCreate,
    QuotationCreate,
    SalesOrderCreate,
    SalesOrderLineInput,
    SalesTargetCreate,
)


class SalesCRMService:
    """Manages end-to-end Lead -> Opportunity -> Quote -> Sales Order -> Delivery -> AR & COGS GL."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_customer(
        self, tenant: TenantContext, payload: CustomerCreate, *, is_sample_data: bool = False
    ) -> Customer:
        code = payload.customer_code.strip().upper()
        dup = self.db.scalar(
            select(Customer).where(
                Customer.organization_id == tenant.organization_id,
                Customer.customer_code == code,
                Customer.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Customer '{code}' already exists.")
        cust = Customer(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            customer_code=code,
            name=payload.name.strip(),
            segment=payload.segment.upper(),
            email=payload.email,
            phone=payload.phone,
            currency=payload.currency.upper(),
            credit_limit=payload.credit_limit,
            payment_terms_days=payload.payment_terms_days,
            account_owner_user_id=tenant.user_id,
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(cust)
        self.db.flush()
        return cust

    def create_lead(
        self, tenant: TenantContext, payload: LeadCreate, *, is_sample_data: bool = False
    ) -> SalesLead:
        lead = SalesLead(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            lead_number=payload.lead_number.strip().upper(),
            company_name=payload.company_name.strip(),
            contact_name=payload.contact_name.strip(),
            email=payload.email,
            source=payload.source.upper(),
            estimated_value=payload.estimated_value,
            score=payload.score,
            status="NEW",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(lead)
        self.db.flush()
        return lead

    def convert_lead_to_customer_and_opportunity(
        self,
        tenant: TenantContext,
        lead_id: uuid.UUID,
        *,
        customer_code: str,
        expected_close_date: date,
    ) -> dict[str, Any]:
        lead = self.db.get(SalesLead, lead_id)
        if lead is None or lead.is_deleted:
            raise ResourceNotFoundError("Lead not found.")
        tenant.assert_same_organization(lead.organization_id)
        if lead.converted_customer_id is not None:
            raise ConflictError("Lead has already been converted.")

        customer = self.create_customer(
            tenant,
            CustomerCreate(
                customer_code=customer_code,
                name=lead.company_name,
                email=lead.email,
            ),
            is_sample_data=lead.is_sample_data,
        )
        opp = self.create_opportunity(
            tenant,
            OpportunityCreate(
                opportunity_number=f"OPP-{lead.lead_number}",
                customer_id=customer.id,
                title=f"{lead.company_name} Initial Deal",
                stage="PROPOSAL",
                probability_percent=50,
                expected_value=max(Decimal("1.00"), lead.estimated_value),
                expected_close_date=expected_close_date,
            ),
        )
        lead.status = "CONVERTED"
        lead.converted_customer_id = customer.id
        self.db.flush()
        return {"customer": customer, "opportunity": opp}

    def create_opportunity(self, tenant: TenantContext, payload: OpportunityCreate) -> Opportunity:
        cust = self.db.get(Customer, payload.customer_id)
        if cust is None or cust.is_deleted:
            raise ResourceNotFoundError("Customer not found.")
        tenant.assert_same_organization(cust.organization_id)
        opp = Opportunity(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            opportunity_number=payload.opportunity_number.strip().upper(),
            customer_id=cust.id,
            title=payload.title.strip(),
            stage=payload.stage.upper(),
            probability_percent=payload.probability_percent,
            expected_value=payload.expected_value,
            expected_close_date=payload.expected_close_date,
            owner_user_id=tenant.user_id,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(opp)
        self.db.flush()
        return opp

    def advance_opportunity_stage(
        self, tenant: TenantContext, opp_id: uuid.UUID, stage: str, probability_percent: int
    ) -> Opportunity:
        opp = self.db.get(Opportunity, opp_id)
        if opp is None or opp.is_deleted:
            raise ResourceNotFoundError("Opportunity not found.")
        tenant.assert_same_organization(opp.organization_id)
        opp.stage = stage.upper()
        opp.probability_percent = probability_percent
        opp.updated_by = tenant.user_id
        self.db.flush()
        return opp

    def create_quotation(self, tenant: TenantContext, payload: QuotationCreate) -> SalesQuotation:
        cust = self.db.get(Customer, payload.customer_id)
        if cust is None or cust.is_deleted:
            raise ResourceNotFoundError("Customer not found.")
        tenant.assert_same_organization(cust.organization_id)

        subtotal = Decimal("0.00")
        for line in payload.lines:
            qty = Decimal(str(line.get("quantity", 1)))
            price = Decimal(str(line.get("unit_price", 0)))
            disc = Decimal(str(line.get("discount_amount", 0)))
            subtotal += max(Decimal("0.00"), (qty * price) - disc)

        tax_amount = (subtotal * payload.tax_rate_percent / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        quote = SalesQuotation(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            quote_number=payload.quote_number.strip().upper(),
            customer_id=cust.id,
            opportunity_id=payload.opportunity_id,
            quote_date=payload.quote_date,
            valid_until=payload.valid_until,
            currency=payload.currency.upper(),
            subtotal=subtotal.quantize(Decimal("0.01")),
            tax_amount=tax_amount,
            total_amount=subtotal.quantize(Decimal("0.01")) + tax_amount,
            status="SENT",
            lines_json=payload.lines,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(quote)
        self.db.flush()
        return quote

    def create_sales_order(
        self, tenant: TenantContext, payload: SalesOrderCreate, *, is_sample_data: bool = False
    ) -> SalesOrder:
        """Create a SalesOrder, validate customer credit limit, and reserve warehouse inventory."""
        order_num = payload.order_number.strip().upper()
        dup = self.db.scalar(
            select(SalesOrder).where(
                SalesOrder.organization_id == tenant.organization_id,
                SalesOrder.order_number == order_num,
                SalesOrder.is_deleted.is_(False),
            )
        )
        if dup is not None:
            raise ConflictError(f"Sales order '{order_num}' already exists.")

        cust = self.db.get(Customer, payload.customer_id)
        if cust is None or cust.is_deleted or not cust.is_active:
            raise BusinessRuleViolationError("Customer not found or inactive.")
        tenant.assert_same_organization(cust.organization_id)

        inv_svc = InventoryService(self.db)
        subtotal = Decimal("0.00")
        order_lines: list[SalesOrderLine] = []

        for line in payload.lines:
            inv_item_id = line.inventory_item_id
            if inv_item_id is None and line.product_id is not None:
                prod = self.db.get(ProductMaster, line.product_id)
                if prod is not None:
                    inv_item_id = prod.inventory_item_id

            if inv_item_id is not None:
                inv_svc.reserve_stock(tenant, inv_item_id, payload.warehouse_id, line.quantity)

            lt = max(Decimal("0.00"), (line.quantity * line.unit_price) - line.discount_amount).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            subtotal += lt
            order_lines.append(
                SalesOrderLine(
                    organization_id=tenant.organization_id,
                    company_id=payload.company_id,
                    product_id=line.product_id,
                    inventory_item_id=inv_item_id,
                    description=line.description,
                    quantity=line.quantity,
                    delivered_quantity=Decimal("0.000"),
                    unit_price=line.unit_price,
                    discount_amount=line.discount_amount,
                    line_total=lt,
                    is_sample_data=is_sample_data,
                    created_by=tenant.user_id,
                    updated_by=tenant.user_id,
                )
            )

        tax_amount = (subtotal * payload.tax_rate_percent / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        total_amount = subtotal + tax_amount

        # Credit limit check against open AR invoices
        open_ar = self.db.scalar(
            select(func.coalesce(func.sum(FinancialInvoice.total_amount - FinancialInvoice.paid_amount), 0)).where(
                FinancialInvoice.organization_id == tenant.organization_id,
                FinancialInvoice.invoice_type == "RECEIVABLE",
                FinancialInvoice.counterparty_id == cust.id,
                FinancialInvoice.status.in_(["OPEN", "PARTIALLY_PAID"]),
            )
        ) or Decimal("0.00")
        if Decimal(str(open_ar)) + total_amount > cust.credit_limit:
            raise BusinessRuleViolationError(
                f"Customer '{cust.name}' credit limit ({cust.credit_limit}) exceeded by order ({total_amount}) + open AR ({open_ar})."
            )

        so = SalesOrder(
            organization_id=tenant.organization_id,
            company_id=payload.company_id,
            order_number=order_num,
            customer_id=cust.id,
            warehouse_id=payload.warehouse_id,
            quotation_id=payload.quotation_id,
            order_date=payload.order_date,
            requested_delivery_date=payload.requested_delivery_date,
            currency=payload.currency.upper(),
            subtotal=subtotal,
            tax_amount=tax_amount,
            total_amount=total_amount,
            status="CONFIRMED",
            is_sample_data=is_sample_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(so)
        self.db.flush()
        for ol in order_lines:
            ol.sales_order_id = so.id
            self.db.add(ol)
        self.db.flush()
        return self.get_sales_order(tenant, so.id)

    def get_sales_order(self, tenant: TenantContext, order_id: uuid.UUID) -> SalesOrder:
        so = self.db.scalar(
            select(SalesOrder)
            .options(selectinload(SalesOrder.lines))
            .where(SalesOrder.id == order_id, SalesOrder.is_deleted.is_(False))
        )
        if so is None:
            raise ResourceNotFoundError("Sales order not found.")
        tenant.assert_same_organization(so.organization_id)
        return so

    def fulfill_and_invoice_order(
        self, tenant: TenantContext, order_id: uuid.UUID, dispatch_date: date
    ) -> SalesOrder:
        """Dispatch goods, deduct reserved inventory, post COGS GL journal, and issue AR Customer Invoice."""
        so = self.get_sales_order(tenant, order_id)
        if so.status in {"DELIVERED_INVOICED", "CANCELLED"}:
            raise BusinessRuleViolationError(f"Sales order is already '{so.status}'.")

        cust = self.db.get(Customer, so.customer_id)
        inv_svc = InventoryService(self.db)
        total_cogs = Decimal("0.00")

        for line in so.lines:
            pending_qty = line.quantity - line.delivered_quantity
            if pending_qty <= 0:
                continue
            if line.inventory_item_id is not None:
                mv = inv_svc.adjust_stock(
                    tenant,
                    StockAdjustmentRequest(
                        item_id=line.inventory_item_id,
                        warehouse_id=so.warehouse_id,
                        quantity_delta=-pending_qty,
                        movement_type="ISSUE",
                        source_module="SALES_DELIVERY",
                        reference_number=so.order_number,
                    ),
                    is_sample_data=so.is_sample_data,
                )
                total_cogs += mv.total_cost
            line.delivered_quantity += pending_qty

        gl = GeneralLedgerService(self.db)
        if total_cogs > 0:
            cogs_acct = gl.get_account_by_code(tenant, so.company_id, "5000")
            inv_acct = gl.get_account_by_code(tenant, so.company_id, "1200")
            cogs_je = gl.create_journal_entry(
                tenant,
                JournalEntryCreate(
                    company_id=so.company_id,
                    entry_number=f"COGS-{so.order_number}",
                    posting_date=dispatch_date,
                    source_module="SALES_COGS",
                    source_document_id=so.id,
                    reference=so.order_number,
                    description=f"COGS recognition for Sales Order {so.order_number}",
                    currency=so.currency,
                    auto_post=True,
                    lines=[
                        JournalLineInput(account_id=cogs_acct.id, description=f"COGS {so.order_number}", debit=total_cogs),
                        JournalLineInput(account_id=inv_acct.id, description=f"Inventory Dispatch {so.order_number}", credit=total_cogs),
                    ],
                ),
                is_sample_data=so.is_sample_data,
            )
            so.cogs_journal_entry_id = cogs_je.id

        ar_inv = FinanceOperationsService(self.db).create_invoice(
            tenant,
            FinancialInvoiceCreate(
                company_id=so.company_id,
                invoice_type="RECEIVABLE",
                invoice_number=f"SINV-{so.order_number}",
                counterparty_type="CUSTOMER",
                counterparty_id=so.customer_id,
                counterparty_name=cust.name if cust else "Customer",
                source_order_id=so.id,
                issue_date=dispatch_date,
                due_date=dispatch_date + timedelta(days=cust.payment_terms_days if cust else 30),
                currency=so.currency,
                subtotal=so.subtotal,
                tax_amount=so.tax_amount,
                offset_account_code="4000",
                post_immediately=True,
            ),
            is_sample_data=so.is_sample_data,
        )
        so.ar_invoice_id = ar_inv.id
        so.status = "DELIVERED_INVOICED"
        self.db.flush()
        return self.get_sales_order(tenant, so.id)

    def log_communication(
        self, tenant: TenantContext, payload: CommunicationCreate
    ) -> CustomerCommunication:
        cust = self.db.get(Customer, payload.customer_id)
        if cust is None:
            raise ResourceNotFoundError("Customer not found.")
        tenant.assert_same_organization(cust.organization_id)
        comm = CustomerCommunication(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            customer_id=cust.id,
            channel=payload.channel.upper(),
            subject=payload.subject,
            notes=payload.notes,
            sentiment_rating=payload.sentiment_rating,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(comm)
        self.db.flush()
        return comm

    def upsert_sales_target(self, tenant: TenantContext, payload: SalesTargetCreate) -> SalesTarget:
        tgt = SalesTarget(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            target_period=payload.target_period,
            owner_user_id=payload.owner_user_id,
            target_amount=payload.target_amount,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(tgt)
        self.db.flush()
        return tgt

    def sales_analytics(self, tenant: TenantContext) -> dict[str, Any]:
        opps = list(
            self.db.scalars(
                select(Opportunity).where(
                    Opportunity.organization_id == tenant.organization_id, Opportunity.is_deleted.is_(False)
                )
            ).all()
        )
        weighted_pipeline = sum(
            (o.expected_value * Decimal(o.probability_percent) / Decimal("100") for o in opps if o.stage not in {"CLOSED_LOST"}),
            Decimal("0.00"),
        )
        orders_total = self.db.scalar(
            select(func.coalesce(func.sum(SalesOrder.total_amount), 0)).where(
                SalesOrder.organization_id == tenant.organization_id,
                SalesOrder.status != "CANCELLED",
                SalesOrder.is_deleted.is_(False),
            )
        ) or Decimal("0.00")
        return {
            "open_opportunities": len([o for o in opps if not o.stage.startswith("CLOSED")]),
            "weighted_pipeline_value": str(weighted_pipeline.quantize(Decimal("0.01"))),
            "total_sales_orders_value": str(Decimal(str(orders_total)).quantize(Decimal("0.01"))),
        }
