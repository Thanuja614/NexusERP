"""Predictive Financial Analytics, Employee Performance Intelligence, and Vendor Risk Analysis."""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.modules.finance.ap_ar_service import FinanceOperationsService
from app.modules.finance.models import (
    Account,
    ExpenseClaim,
    FinancialInvoice,
    JournalEntry,
    JournalEntryLine,
)
from app.modules.hrm.models import (
    AttendanceRecord,
    Employee,
    JobRequisition,
    PerformanceReview,
    TrainingProgram,
)
from app.modules.organization.models import Department
from app.modules.procurement.models import GoodsReceiptNote, PurchaseOrder, Vendor


class DomainIntelligenceService:
    """Predictive finance, transparent HR intelligence (with fairness guardrails), and vendor risk."""

    def __init__(self, db: Session) -> None:
        self.db = db

    # --- 3. Predictive Financial Analytics ---
    def predictive_financial_analytics(
        self, tenant: TenantContext, company_id: uuid.UUID, horizon_months: int = 3
    ) -> dict[str, Any]:
        """Project cash flow trends, detect unusual expenses, and flag budget overrun risks."""
        bank_accounts = list(
            self.db.scalars(
                select(Account.id).where(
                    Account.organization_id == tenant.organization_id,
                    Account.company_id == company_id,
                    Account.sub_type == "BANK",
                )
            ).all()
        )
        cash_rows = self.db.execute(
            select(
                JournalEntry.posting_date,
                (JournalEntryLine.debit - JournalEntryLine.credit).label("cash_delta"),
            )
            .join(JournalEntryLine, JournalEntryLine.journal_entry_id == JournalEntry.id)
            .where(
                JournalEntry.organization_id == tenant.organization_id,
                JournalEntry.company_id == company_id,
                JournalEntryLine.account_id.in_(bank_accounts) if bank_accounts else False,
                JournalEntry.status == "POSTED",
            )
        ).all()

        monthly_cash: list[dict[str, Any]] = []
        projected_cash: list[dict[str, Any]] = []
        if cash_rows:
            df = pd.DataFrame([{"dt": r.posting_date, "delta": float(r.cash_delta)} for r in cash_rows])
            df["month"] = pd.to_datetime(df["dt"]).dt.to_period("M").astype(str)
            grp = df.groupby("month")["delta"].sum().sort_index()
            monthly_cash = [{"month": m, "net_cash": round(float(v), 2)} for m, v in grp.items()]

            vals = grp.values.astype(float)
            if len(vals) >= 2:
                X = np.arange(len(vals)).reshape(-1, 1)
                reg = LinearRegression().fit(X, vals)
                future_x = np.arange(len(vals), len(vals) + horizon_months).reshape(-1, 1)
                preds = reg.predict(future_x)
                projected_cash = [
                    {"month_offset": i + 1, "projected_net_cash": round(float(p), 2)}
                    for i, p in enumerate(preds)
                ]
            else:
                avg_val = float(np.mean(vals))
                projected_cash = [
                    {"month_offset": i + 1, "projected_net_cash": round(avg_val, 2)}
                    for i in range(horizon_months)
                ]

        # Open AR vs AP short-term liquidity pressure
        open_ar = float(
            self.db.scalar(
                select(func.coalesce(func.sum(FinancialInvoice.total_amount - FinancialInvoice.paid_amount), 0)).where(
                    FinancialInvoice.organization_id == tenant.organization_id,
                    FinancialInvoice.company_id == company_id,
                    FinancialInvoice.invoice_type == "RECEIVABLE",
                    FinancialInvoice.status.in_(["OPEN", "PARTIALLY_PAID"]),
                )
            )
            or 0
        )
        open_ap = float(
            self.db.scalar(
                select(func.coalesce(func.sum(FinancialInvoice.total_amount - FinancialInvoice.paid_amount), 0)).where(
                    FinancialInvoice.organization_id == tenant.organization_id,
                    FinancialInvoice.company_id == company_id,
                    FinancialInvoice.invoice_type == "PAYABLE",
                    FinancialInvoice.status.in_(["OPEN", "PARTIALLY_PAID"]),
                )
            )
            or 0
        )

        # Unusual expense flagging via Z-score / IQR on expense claims
        claims = list(
            self.db.scalars(
                select(ExpenseClaim).where(
                    ExpenseClaim.organization_id == tenant.organization_id,
                    ExpenseClaim.company_id == company_id,
                    ExpenseClaim.is_deleted.is_(False),
                )
            ).all()
        )
        unusual_expenses = []
        if len(claims) >= 4:
            amounts = np.array([float(c.amount) for c in claims])
            med = float(np.median(amounts))
            mad = float(np.median(np.abs(amounts - med))) or float(np.std(amounts)) or 1.0
            for c, amt in zip(claims, amounts, strict=True):
                robust_z = abs(amt - med) / (1.4826 * mad) if mad > 0 else 0.0
                if robust_z >= 2.5:
                    unusual_expenses.append(
                        {
                            "claim_number": c.claim_number,
                            "category": c.category,
                            "amount": amt,
                            "robust_z_score": round(robust_z, 2),
                            "median_baseline": round(med, 2),
                        }
                    )

        budgets = FinanceOperationsService(self.db).budget_variance_report(
            tenant, company_id, f"FY{date.today().year}"
        )
        overrun_risks = [
            b for b in budgets if b["is_over_budget"] or float(b["utilization_percent"]) >= 85.0
        ]

        risks: list[str] = []
        if open_ap > open_ar * 1.25 and open_ap > 0:
            risks.append("Short-term AP obligations exceed open AR inflows by >25%; review treasury liquidity.")
        if overrun_risks:
            risks.append(f"{len(overrun_risks)} budget line(s) exceed 85% utilization or are over budget.")
        if unusual_expenses:
            risks.append(f"Detected {len(unusual_expenses)} statistically unusual expense claim(s).")

        return {
            "company_id": str(company_id),
            "historical_monthly_cash": monthly_cash,
            "projected_cash_flow": projected_cash,
            "open_receivables": round(open_ar, 2),
            "open_payables": round(open_ap, 2),
            "unusual_expenses": unusual_expenses,
            "budget_overrun_risks": overrun_risks,
            "financial_recommendations": risks or ["Cash flow and budget variance metrics remain within normal bounds."],
        }

    # --- 5. Employee Performance Intelligence ---
    def employee_performance_intelligence(self, tenant: TenantContext) -> dict[str, Any]:
        """Analyze KPI indicators, workload distribution, and skill gaps with strict fairness guardrails."""
        employees = list(
            self.db.scalars(
                select(Employee).where(
                    Employee.organization_id == tenant.organization_id,
                    Employee.status != "TERMINATED",
                    Employee.is_deleted.is_(False),
                )
            ).all()
        )
        req_skills_rows = list(
            self.db.scalars(
                select(JobRequisition.required_skills_json).where(
                    JobRequisition.organization_id == tenant.organization_id,
                    JobRequisition.is_deleted.is_(False),
                )
            ).all()
        )
        target_skill_pool = {str(s).strip().lower() for row in req_skills_rows for s in (row or [])}
        trainings = list(
            self.db.scalars(
                select(TrainingProgram).where(TrainingProgram.organization_id == tenant.organization_id)
            ).all()
        )

        since_30 = date.today() - timedelta(days=30)
        dept_names = {
            d.id: d.name
            for d in self.db.scalars(
                select(Department).where(Department.organization_id == tenant.organization_id)
            ).all()
        }

        dept_stats: dict[str, dict[str, Any]] = {}
        skill_gaps: list[dict[str, Any]] = []
        workload_alerts: list[dict[str, Any]] = []

        for emp in employees:
            dept_label = dept_names.get(emp.department_id, "Unassigned")
            bucket = dept_stats.setdefault(
                dept_label, {"headcount": 0, "overtime_hours": 0.0, "ratings": []}
            )
            bucket["headcount"] += 1

            ot_30 = float(
                self.db.scalar(
                    select(func.coalesce(func.sum(AttendanceRecord.overtime_hours), 0)).where(
                        AttendanceRecord.employee_id == emp.id,
                        AttendanceRecord.work_date >= since_30,
                    )
                )
                or 0
            )
            bucket["overtime_hours"] += ot_30
            if ot_30 >= 20.0:
                workload_alerts.append(
                    {
                        "employee_code": emp.employee_code,
                        "name": f"{emp.first_name} {emp.last_name}",
                        "30d_overtime_hours": round(ot_30, 1),
                        "recommendation": "Review workload allocation and rebalance sprint/shift capacity.",
                    }
                )

            latest_rev = self.db.scalar(
                select(PerformanceReview)
                .where(PerformanceReview.employee_id == emp.id)
                .order_by(PerformanceReview.review_date.desc())
            )
            if latest_rev is not None:
                bucket["ratings"].append(float(latest_rev.overall_rating))

            emp_skills = {str(s).strip().lower() for s in (emp.skills_json or [])}
            missing = sorted(target_skill_pool - emp_skills)
            if missing:
                matched_programs = [
                    t.title for t in trainings if t.target_skill.strip().lower() in missing
                ]
                skill_gaps.append(
                    {
                        "employee_code": emp.employee_code,
                        "missing_skills": missing[:5],
                        "recommended_training": matched_programs[:3],
                    }
                )

        departments_summary = [
            {
                "department": name,
                "headcount": d["headcount"],
                "total_30d_overtime_hours": round(d["overtime_hours"], 2),
                "average_kpi_rating": round(float(np.mean(d["ratings"])), 2) if d["ratings"] else None,
            }
            for name, d in dept_stats.items()
        ]

        return {
            "fairness_guardrail_notice": (
                "Advisory analytics only: based strictly on measurable attendance, workload, and KPI records. "
                "Automated hiring, termination, or compensation penalties are prohibited by policy."
            ),
            "total_employees_analyzed": len(employees),
            "departments": departments_summary,
            "workload_balance_alerts": workload_alerts,
            "skill_gap_recommendations": skill_gaps,
        }

    # --- 6. Intelligent Vendor Risk Analysis ---
    def vendor_risk_analysis(self, tenant: TenantContext) -> dict[str, Any]:
        """Score suppliers transparently on on-time delivery, QC pass rate, and lead-time reliability."""
        vendors = list(
            self.db.scalars(
                select(Vendor).where(
                    Vendor.organization_id == tenant.organization_id, Vendor.is_deleted.is_(False)
                )
            ).all()
        )
        scored_vendors = []
        for v in vendors:
            pos = list(
                self.db.scalars(
                    select(PurchaseOrder).where(
                        PurchaseOrder.organization_id == tenant.organization_id,
                        PurchaseOrder.vendor_id == v.id,
                        PurchaseOrder.is_deleted.is_(False),
                    )
                ).all()
            )
            po_ids = [p.id for p in pos]
            grns = (
                list(
                    self.db.scalars(
                        select(GoodsReceiptNote).where(GoodsReceiptNote.purchase_order_id.in_(po_ids))
                    ).all()
                )
                if po_ids
                else []
            )
            po_map = {p.id: p for p in pos}
            on_time_count = 0
            qc_pass_count = 0
            for g in grns:
                po = po_map.get(g.purchase_order_id)
                if po and g.receipt_date <= po.expected_delivery_date:
                    on_time_count += 1
                if g.qc_status == "PASSED":
                    qc_pass_count += 1

            otd_rate = (on_time_count / len(grns) * 100.0) if grns else float(v.reliability_score)
            qc_rate = (qc_pass_count / len(grns) * 100.0) if grns else 100.0
            composite_score = round((0.45 * otd_rate) + (0.35 * qc_rate) + (0.20 * float(v.reliability_score)), 2)
            risk_tier = "LOW" if composite_score >= 85 else ("MEDIUM" if composite_score >= 65 else "HIGH")

            scored_vendors.append(
                {
                    "vendor_id": str(v.id),
                    "vendor_code": v.vendor_code,
                    "name": v.name,
                    "po_count": len(pos),
                    "grn_count": len(grns),
                    "on_time_delivery_percent": round(otd_rate, 2),
                    "quality_pass_percent": round(qc_rate, 2),
                    "composite_reliability_score": composite_score,
                    "risk_tier": risk_tier,
                }
            )

        scored_vendors.sort(key=lambda x: x["composite_reliability_score"], reverse=True)
        return {
            "scoring_weights": {"on_time_delivery": 0.45, "quality_pass_rate": 0.35, "historical_score": 0.20},
            "vendors": scored_vendors,
            "high_risk_vendors": [x for x in scored_vendors if x["risk_tier"] == "HIGH"],
        }
