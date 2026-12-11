"""Local Natural-Language AI Business Intelligence Assistant (zero external paid APIs)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.modules.ai.models import AIInsightLog
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.models import FinancialInvoice
from app.modules.hrm.models import Employee, LeaveRequest, PayrollRun
from app.modules.inventory.models import InventoryItem, StockLevel
from app.modules.inventory.service import InventoryService
from app.modules.procurement.models import PurchaseOrder, Vendor
from app.modules.sales_crm.models import Opportunity, SalesOrder

INTENT_EXEMPLARS: dict[str, list[str]] = {
    "FINANCE_PERFORMANCE": [
        "what is our revenue profit loss cash flow margin financial health",
        "show accounts receivable payable invoices overdue cash position",
        "how much money did we make or spend this month",
    ],
    "SALES_PIPELINE": [
        "show sales orders top customers pipeline opportunities conversion revenue",
        "how is sales performance trending bookings deals",
        "which customers generate the most orders",
    ],
    "INVENTORY_HEALTH": [
        "what items are low stock reorder shortages warehouse utilization inventory value",
        "show stock levels overstock slow moving products",
        "which skus need replenishment",
    ],
    "HR_WORKFORCE": [
        "how many employees headcount payroll cost leave requests attendance",
        "show workforce summary hr turnover overtime performance",
        "what is our monthly payroll expense",
    ],
    "PROCUREMENT_VENDORS": [
        "show vendor spend purchase orders supplier delays procurement performance",
        "which suppliers are risky or top vendors",
        "how much are we purchasing from vendors",
    ],
    "EXECUTIVE_OVERVIEW": [
        "give me an overall business summary executive briefing company health",
        "summarize key trends across finance sales hr and inventory",
        "what are the biggest risks and opportunities right now",
    ],
}


class LocalBIIntelligenceAssistant:
    """Routes natural-language queries via TF-IDF intent matching over authorized tenant ORM data."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self._corpus_labels: list[str] = []
        corpus_texts: list[str] = []
        for intent, phrases in INTENT_EXEMPLARS.items():
            for p in phrases:
                self._corpus_labels.append(intent)
                corpus_texts.append(p)
        self._vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        self._matrix = self._vectorizer.fit_transform(corpus_texts)

    def classify_intent(self, query: str) -> tuple[str, float]:
        q_vec = self._vectorizer.transform([query.lower()])
        sims = cosine_similarity(q_vec, self._matrix).flatten()
        best_idx = int(np.argmax(sims))
        best_score = float(sims[best_idx])
        if best_score < 0.08:
            return "EXECUTIVE_OVERVIEW", best_score
        return self._corpus_labels[best_idx], round(best_score, 4)

    def _can_read(self, tenant: TenantContext, perm: str) -> bool:
        return tenant.is_super_admin or perm in tenant.permissions

    def answer_query(
        self,
        tenant: TenantContext,
        *,
        company_id: uuid.UUID,
        query: str,
        as_of_date: date | None = None,
    ) -> dict[str, Any]:
        intent, confidence = self.classify_intent(query)
        ref_date = as_of_date or date.today()
        start_90 = ref_date - timedelta(days=90)

        sections: list[str] = []
        supporting_data: dict[str, Any] = {}
        charts: list[dict[str, Any]] = []
        recommendations: list[str] = []

        if intent in {"FINANCE_PERFORMANCE", "EXECUTIVE_OVERVIEW"}:
            if self._can_read(tenant, "finance.coa:read"):
                pnl = GeneralLedgerService(self.db).profit_and_loss(tenant, company_id, start_90, ref_date)
                open_ar = self.db.scalar(
                    select(func.coalesce(func.sum(FinancialInvoice.total_amount - FinancialInvoice.paid_amount), 0)).where(
                        FinancialInvoice.organization_id == tenant.organization_id,
                        FinancialInvoice.company_id == company_id,
                        FinancialInvoice.invoice_type == "RECEIVABLE",
                        FinancialInvoice.status.in_(["OPEN", "PARTIALLY_PAID"]),
                    )
                ) or Decimal("0.00")
                open_ap = self.db.scalar(
                    select(func.coalesce(func.sum(FinancialInvoice.total_amount - FinancialInvoice.paid_amount), 0)).where(
                        FinancialInvoice.organization_id == tenant.organization_id,
                        FinancialInvoice.company_id == company_id,
                        FinancialInvoice.invoice_type == "PAYABLE",
                        FinancialInvoice.status.in_(["OPEN", "PARTIALLY_PAID"]),
                    )
                ) or Decimal("0.00")
                supporting_data["finance"] = {
                    "90d_revenue": pnl["total_revenue"],
                    "90d_gross_profit": pnl["gross_profit"],
                    "90d_net_income": pnl["net_income"],
                    "open_receivables": str(Decimal(str(open_ar)).quantize(Decimal("0.01"))),
                    "open_payables": str(Decimal(str(open_ap)).quantize(Decimal("0.01"))),
                }
                sections.append(
                    f"Finance (90d): Revenue is {pnl['total_revenue']}, Gross Profit is {pnl['gross_profit']}, "
                    f"Net Income is {pnl['net_income']}. Open AR stands at {supporting_data['finance']['open_receivables']} "
                    f"vs Open AP of {supporting_data['finance']['open_payables']}."
                )
                charts.append(
                    {
                        "title": "Financial Summary (90 Days)",
                        "type": "bar",
                        "series": [
                            {"label": "Revenue", "value": float(pnl["total_revenue"])},
                            {"label": "COGS", "value": float(pnl["total_cogs"])},
                            {"label": "OpEx", "value": float(pnl["operating_expenses"])},
                            {"label": "Net Income", "value": float(pnl["net_income"])},
                        ],
                    }
                )
                if Decimal(str(open_ar)) > Decimal(str(open_ap)) * Decimal("1.5"):
                    recommendations.append("Accelerate AR collections on open customer invoices to strengthen cash conversion.")
            else:
                sections.append("Finance metrics omitted: user lacks 'finance.coa:read' authorization.")

        if intent in {"SALES_PIPELINE", "EXECUTIVE_OVERVIEW"}:
            if self._can_read(tenant, "sales.crm:read"):
                so_count = self.db.scalar(
                    select(func.count(SalesOrder.id)).where(
                        SalesOrder.organization_id == tenant.organization_id, SalesOrder.is_deleted.is_(False)
                    )
                ) or 0
                so_total = self.db.scalar(
                    select(func.coalesce(func.sum(SalesOrder.total_amount), 0)).where(
                        SalesOrder.organization_id == tenant.organization_id, SalesOrder.is_deleted.is_(False)
                    )
                ) or Decimal("0.00")
                opp_rows = list(
                    self.db.scalars(
                        select(Opportunity).where(
                            Opportunity.organization_id == tenant.organization_id, Opportunity.is_deleted.is_(False)
                        )
                    ).all()
                )
                weighted_pipe = sum(
                    (o.expected_value * Decimal(o.probability_percent) / Decimal("100") for o in opp_rows),
                    Decimal("0.00"),
                )
                supporting_data["sales"] = {
                    "sales_order_count": int(so_count),
                    "sales_order_value": str(Decimal(str(so_total)).quantize(Decimal("0.01"))),
                    "open_opportunities": len(opp_rows),
                    "weighted_pipeline": str(weighted_pipe.quantize(Decimal("0.01"))),
                }
                sections.append(
                    f"Sales & CRM: {so_count} recorded sales orders totaling {supporting_data['sales']['sales_order_value']}, "
                    f"with {len(opp_rows)} pipeline opportunities (weighted value {supporting_data['sales']['weighted_pipeline']})."
                )
            else:
                sections.append("Sales metrics omitted: user lacks 'sales.crm:read' authorization.")

        if intent in {"INVENTORY_HEALTH", "EXECUTIVE_OVERVIEW"}:
            if self._can_read(tenant, "inventory:read"):
                inv_svc = InventoryService(self.db)
                val_summary = inv_svc.get_valuation_summary(tenant)
                reorder_alerts = inv_svc.get_reorder_alerts(tenant)
                supporting_data["inventory"] = {
                    "total_inventory_value": val_summary["total_inventory_value"],
                    "warehouse_count": len(val_summary["warehouses"]),
                    "low_stock_alert_count": len(reorder_alerts),
                    "low_stock_skus": [a["sku"] for a in reorder_alerts[:5]],
                }
                sections.append(
                    f"Inventory: Total valuation is {val_summary['total_inventory_value']} across "
                    f"{len(val_summary['warehouses'])} warehouse(s). {len(reorder_alerts)} SKU(s) are at or below reorder threshold."
                )
                if reorder_alerts:
                    recommendations.append(
                        f"Replenish {len(reorder_alerts)} low-stock SKU(s) ({', '.join(a['sku'] for a in reorder_alerts[:3])})."
                    )
            else:
                sections.append("Inventory metrics omitted: user lacks 'inventory:read' authorization.")

        if intent in {"HR_WORKFORCE", "EXECUTIVE_OVERVIEW"}:
            if self._can_read(tenant, "hrm.employee:read"):
                headcount = self.db.scalar(
                    select(func.count(Employee.id)).where(
                        Employee.organization_id == tenant.organization_id,
                        Employee.status != "TERMINATED",
                        Employee.is_deleted.is_(False),
                    )
                ) or 0
                pending_leaves = self.db.scalar(
                    select(func.count(LeaveRequest.id)).where(
                        LeaveRequest.organization_id == tenant.organization_id, LeaveRequest.status == "PENDING"
                    )
                ) or 0
                payroll_total = self.db.scalar(
                    select(func.coalesce(func.sum(PayrollRun.total_gross), 0)).where(
                        PayrollRun.organization_id == tenant.organization_id, PayrollRun.is_deleted.is_(False)
                    )
                ) or Decimal("0.00")
                supporting_data["hrm"] = {
                    "active_headcount": int(headcount),
                    "pending_leave_requests": int(pending_leaves),
                    "cumulative_gross_payroll": str(Decimal(str(payroll_total)).quantize(Decimal("0.01"))),
                }
                sections.append(
                    f"Workforce: {headcount} active/onboarding employee(s), {pending_leaves} pending leave request(s), "
                    f"and cumulative gross payroll of {supporting_data['hrm']['cumulative_gross_payroll']}."
                )
            else:
                sections.append("HR metrics omitted: user lacks 'hrm.employee:read' authorization.")

        if intent in {"PROCUREMENT_VENDORS", "EXECUTIVE_OVERVIEW"}:
            if self._can_read(tenant, "procurement.pr:create"):
                vendor_count = self.db.scalar(
                    select(func.count(Vendor.id)).where(
                        Vendor.organization_id == tenant.organization_id, Vendor.is_deleted.is_(False)
                    )
                ) or 0
                po_spend = self.db.scalar(
                    select(func.coalesce(func.sum(PurchaseOrder.total_amount), 0)).where(
                        PurchaseOrder.organization_id == tenant.organization_id, PurchaseOrder.is_deleted.is_(False)
                    )
                ) or Decimal("0.00")
                supporting_data["procurement"] = {
                    "vendor_count": int(vendor_count),
                    "total_po_spend": str(Decimal(str(po_spend)).quantize(Decimal("0.01"))),
                }
                sections.append(
                    f"Procurement: {vendor_count} approved vendor(s) with total PO volume of {supporting_data['procurement']['total_po_spend']}."
                )

        summary = " ".join(sections) if sections else "No authorized metrics available for your current role."
        log_row = AIInsightLog(
            organization_id=tenant.organization_id,
            company_id=company_id,
            user_id=tenant.user_id,
            query_text=query,
            detected_intent=intent,
            answer_summary=summary,
            supporting_data_json=supporting_data,
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(log_row)
        self.db.flush()

        return {
            "query": query,
            "detected_intent": intent,
            "intent_confidence": confidence,
            "summary": summary,
            "supporting_data": supporting_data,
            "charts": charts,
            "recommendations": recommendations,
        }
