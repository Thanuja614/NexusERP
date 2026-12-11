"""Business Anomaly Detection (IsolationForest + MAD) and Executive Decision Intelligence."""

from __future__ import annotations

import base64
import io
import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.ensemble import IsolationForest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.modules.ai.models import AIAnomalyAlert
from app.modules.finance.ledger_service import GeneralLedgerService
from app.modules.finance.models import JournalEntry, JournalEntryLine
from app.modules.hrm.models import Employee
from app.modules.inventory.models import StockMovement, Warehouse
from app.modules.organization.models import Branch
from app.modules.procurement.models import PurchaseOrder
from app.modules.sales_crm.models import SalesOrder


def _robust_outliers(values: list[float], threshold: float = 3.0) -> list[tuple[int, float, float]]:
    """Return (index, value, z_score) for statistical anomalies using MAD + IsolationForest."""
    if len(values) < 4:
        return []
    arr = np.array(values, dtype=float)
    med = float(np.median(arr))
    mad = float(np.median(np.abs(arr - med)))
    scale = 1.4826 * mad if mad > 0 else float(np.std(arr))
    if scale <= 1e-9:
        return []

    iso = IsolationForest(contamination=0.15, random_state=42)
    preds = iso.fit_predict(arr.reshape(-1, 1))
    scores = -iso.score_samples(arr.reshape(-1, 1))

    outliers = []
    for idx, val in enumerate(values):
        z = abs(val - med) / scale
        if z >= threshold or (preds[idx] == -1 and z >= 2.0):
            outliers.append((idx, float(val), round(max(z, float(scores[idx])), 2)))
    return outliers


class AnomalyAndExecutiveAIService:
    """Detects cross-module business anomalies and synthesizes executive branch briefings."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def scan_business_anomalies(
        self, tenant: TenantContext, company_id: uuid.UUID, *, persist_alerts: bool = True
    ) -> dict[str, Any]:
        """Scan GL journals, inventory movements, purchase orders, and sales orders for statistical anomalies."""
        findings: list[dict[str, Any]] = []

        # 1. Financial Journal totals
        je_rows = self.db.execute(
            select(
                JournalEntry.id,
                JournalEntry.entry_number,
                JournalEntry.posting_date,
                func.coalesce(func.sum(JournalEntryLine.debit), 0).label("total_debit"),
            )
            .join(JournalEntryLine, JournalEntryLine.journal_entry_id == JournalEntry.id)
            .where(
                JournalEntry.organization_id == tenant.organization_id,
                JournalEntry.company_id == company_id,
                JournalEntry.status == "POSTED",
            )
            .group_by(JournalEntry.id, JournalEntry.entry_number, JournalEntry.posting_date)
        ).all()
        for idx, val, score in _robust_outliers([float(r.total_debit) for r in je_rows]):
            r = je_rows[idx]
            findings.append(
                {
                    "domain": "FINANCE",
                    "severity": "HIGH" if score >= 4.0 else "MEDIUM",
                    "entity_type": "JournalEntry",
                    "entity_id": str(r.id),
                    "anomaly_score": score,
                    "title": f"Unusual GL Journal amount on {r.entry_number}",
                    "evidence": {"entry_number": r.entry_number, "amount": val, "posting_date": str(r.posting_date)},
                }
            )

        # 2. Inventory movement quantities
        mv_rows = list(
            self.db.scalars(
                select(StockMovement).where(StockMovement.organization_id == tenant.organization_id)
            ).all()
        )
        for idx, val, score in _robust_outliers([abs(float(m.quantity_delta)) for m in mv_rows]):
            m = mv_rows[idx]
            findings.append(
                {
                    "domain": "INVENTORY",
                    "severity": "HIGH" if score >= 4.0 else "MEDIUM",
                    "entity_type": "StockMovement",
                    "entity_id": str(m.id),
                    "anomaly_score": score,
                    "title": f"Abnormal stock movement magnitude ({m.movement_type})",
                    "evidence": {"quantity": val, "reference": m.reference_number, "source": m.source_module},
                }
            )

        # 3. Purchase Order spikes
        po_rows = list(
            self.db.scalars(
                select(PurchaseOrder).where(
                    PurchaseOrder.organization_id == tenant.organization_id,
                    PurchaseOrder.is_deleted.is_(False),
                )
            ).all()
        )
        for idx, val, score in _robust_outliers([float(p.total_amount) for p in po_rows]):
            p = po_rows[idx]
            findings.append(
                {
                    "domain": "PROCUREMENT",
                    "severity": "HIGH" if score >= 4.0 else "MEDIUM",
                    "entity_type": "PurchaseOrder",
                    "entity_id": str(p.id),
                    "anomaly_score": score,
                    "title": f"Suspicious Purchase Order spend spike on {p.po_number}",
                    "evidence": {"po_number": p.po_number, "total_amount": val},
                }
            )

        # 4. Sales Order fluctuations
        so_rows = list(
            self.db.scalars(
                select(SalesOrder).where(
                    SalesOrder.organization_id == tenant.organization_id,
                    SalesOrder.is_deleted.is_(False),
                )
            ).all()
        )
        for idx, val, score in _robust_outliers([float(s.total_amount) for s in so_rows]):
            s = so_rows[idx]
            findings.append(
                {
                    "domain": "SALES",
                    "severity": "MEDIUM",
                    "entity_type": "SalesOrder",
                    "entity_id": str(s.id),
                    "anomaly_score": score,
                    "title": f"Unusual Sales Order value fluctuation on {s.order_number}",
                    "evidence": {"order_number": s.order_number, "total_amount": val},
                }
            )

        if persist_alerts:
            for f in findings:
                self.db.add(
                    AIAnomalyAlert(
                        organization_id=tenant.organization_id,
                        company_id=company_id,
                        domain=f["domain"],
                        severity=f["severity"],
                        entity_type=f["entity_type"],
                        entity_id=f["entity_id"],
                        anomaly_score=Decimal(str(f["anomaly_score"])),
                        title=f["title"],
                        evidence_json=f["evidence"],
                        created_by=tenant.user_id,
                        updated_by=tenant.user_id,
                    )
                )
            self.db.flush()

        return {
            "total_anomalies_detected": len(findings),
            "findings": findings,
        }

    def executive_decision_intelligence(
        self, tenant: TenantContext, company_id: uuid.UUID, *, include_chart_png: bool = False
    ) -> dict[str, Any]:
        """Generate multi-branch performance benchmarks, efficiency ratios, and strategic recommendations."""
        today = date.today()
        start_90 = today - timedelta(days=90)
        pnl = GeneralLedgerService(self.db).profit_and_loss(tenant, company_id, start_90, today)
        rev = float(pnl["total_revenue"])
        net = float(pnl["net_income"])
        net_margin_pct = round((net / rev) * 100.0, 2) if rev > 0 else 0.0

        branches = list(
            self.db.scalars(
                select(Branch).where(
                    Branch.organization_id == tenant.organization_id,
                    Branch.company_id == company_id,
                    Branch.is_deleted.is_(False),
                )
            ).all()
        )
        branch_metrics = []
        for b in branches:
            headcount = self.db.scalar(
                select(func.count(Employee.id)).where(
                    Employee.organization_id == tenant.organization_id,
                    Employee.branch_id == b.id,
                    Employee.status != "TERMINATED",
                )
            ) or 0
            wh_count = self.db.scalar(
                select(func.count(Warehouse.id)).where(
                    Warehouse.organization_id == tenant.organization_id,
                    Warehouse.branch_id == b.id,
                )
            ) or 0
            branch_metrics.append(
                {
                    "branch_code": b.code,
                    "branch_name": b.name,
                    "branch_type": b.branch_type,
                    "headcount": int(headcount),
                    "warehouses": int(wh_count),
                }
            )

        anomalies = self.scan_business_anomalies(tenant, company_id, persist_alerts=False)
        recommendations = []
        if net_margin_pct < 10.0 and rev > 0:
            recommendations.append("Operating margin is below 10%; inspect COGS variance and vendor pricing contracts.")
        if anomalies["total_anomalies_detected"] > 0:
            recommendations.append(
                f"Investigate {anomalies['total_anomalies_detected']} flagged operational/financial anomalies."
            )
        if not recommendations:
            recommendations.append("Core financial margins and operational flows are healthy across active branches.")

        chart_base64 = None
        if include_chart_png:
            fig, ax = plt.subplots(figsize=(6, 3.2), dpi=110)
            labels = ["Revenue", "COGS", "OpEx", "Net Income"]
            vals = [
                float(pnl["total_revenue"]),
                float(pnl["total_cogs"]),
                float(pnl["operating_expenses"]),
                float(pnl["net_income"]),
            ]
            colors = ["#1d4ed8", "#64748b", "#f59e0b", "#059669" if net >= 0 else "#dc2626"]
            ax.bar(labels, vals, color=colors)
            ax.set_title("NexusERP Executive 90-Day Financial Snapshot")
            ax.grid(axis="y", linestyle="--", alpha=0.4)
            fig.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png")
            plt.close(fig)
            chart_base64 = base64.b64encode(buf.getvalue()).decode("ascii")

        return {
            "company_id": str(company_id),
            "executive_summary": (
                f"90-day Revenue: {pnl['total_revenue']}, Net Income: {pnl['net_income']} "
                f"(Net Margin: {net_margin_pct}%). Active Branches: {len(branches)}. "
                f"Anomalies Flagged: {anomalies['total_anomalies_detected']}."
            ),
            "financial_kpis": {
                "revenue_90d": pnl["total_revenue"],
                "gross_profit_90d": pnl["gross_profit"],
                "net_income_90d": pnl["net_income"],
                "net_margin_percent": net_margin_pct,
            },
            "branch_comparison": branch_metrics,
            "anomalies_count": anomalies["total_anomalies_detected"],
            "strategic_recommendations": recommendations,
            "chart_png_base64": chart_base64,
        }
