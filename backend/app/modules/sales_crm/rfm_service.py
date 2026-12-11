"""Customer RFM (Recency, Frequency, Monetary) segmentation analytics service."""

from __future__ import annotations

from collections import Counter
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.modules.sales_crm.models import Customer, SalesOrder


def _score_desc(value: float, sorted_values: list[float]) -> int:
    """Assign 1-5 quintile score where lower raw value (e.g. recency days) yields score 5."""
    if not sorted_values:
        return 3
    n = len(sorted_values)
    rank = sum(1 for v in sorted_values if v < value)
    pct = rank / max(1, n - 1) if n > 1 else 0.0
    return max(1, 5 - int(pct * 4))


def _score_asc(value: float, sorted_values: list[float]) -> int:
    """Assign 1-5 quintile score where higher raw value yields score 5."""
    if not sorted_values or value <= 0:
        return 1
    n = len(sorted_values)
    rank = sum(1 for v in sorted_values if v < value)
    pct = rank / max(1, n - 1) if n > 1 else 1.0
    return min(5, 1 + int(pct * 4))


def _classify_segment(r: int, f: int, m: int) -> str:
    if r >= 4 and f >= 4 and m >= 4:
        return "CHAMPIONS"
    if r >= 3 and f >= 3:
        return "LOYAL"
    if r <= 2 and (f >= 3 or m >= 3):
        return "AT_RISK"
    if r >= 4 and f <= 2:
        return "POTENTIAL"
    return "DORMANT"


class CustomerRFMService:
    """Computes quantitative Recency-Frequency-Monetary customer cohorts from SalesOrder history."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def compute_rfm_segmentation(
        self,
        tenant: TenantContext,
        *,
        as_of_date: date | None = None,
    ) -> dict[str, Any]:
        ref_date = as_of_date or date.today()
        customers = self.db.scalars(
            select(Customer).where(
                Customer.organization_id == tenant.organization_id,
                Customer.is_deleted.is_(False),
                Customer.is_active.is_(True),
            )
        ).all()

        agg_rows = self.db.execute(
            select(
                SalesOrder.customer_id,
                func.max(SalesOrder.order_date).label("last_order"),
                func.count(SalesOrder.id).label("freq"),
                func.coalesce(func.sum(SalesOrder.total_amount), 0).label("monetary"),
            )
            .where(
                SalesOrder.organization_id == tenant.organization_id,
                SalesOrder.is_deleted.is_(False),
                SalesOrder.status != "CANCELLED",
            )
            .group_by(SalesOrder.customer_id)
        ).all()
        stats_by_cust = {row.customer_id: row for row in agg_rows}

        raw_metrics: list[dict[str, Any]] = []
        for cust in customers:
            row = stats_by_cust.get(cust.id)
            if row and row.last_order is not None:
                recency_days = max(0, (ref_date - row.last_order).days)
                freq = int(row.freq or 0)
                monetary = float(Decimal(str(row.monetary or 0)))
            else:
                recency_days = 999
                freq = 0
                monetary = 0.0
            raw_metrics.append(
                {
                    "customer_id": str(cust.id),
                    "customer_code": cust.customer_code,
                    "name": cust.name,
                    "recency_days": recency_days,
                    "frequency": freq,
                    "monetary": round(monetary, 2),
                }
            )

        recencies = sorted(m["recency_days"] for m in raw_metrics if m["frequency"] > 0)
        freqs = sorted(float(m["frequency"]) for m in raw_metrics if m["frequency"] > 0)
        monetaries = sorted(m["monetary"] for m in raw_metrics if m["monetary"] > 0)

        segment_counts: Counter[str] = Counter()
        scored: list[dict[str, Any]] = []
        for item in raw_metrics:
            if item["frequency"] == 0:
                r_score, f_score, m_score, seg = 1, 1, 1, "DORMANT"
            else:
                r_score = _score_desc(float(item["recency_days"]), recencies)
                f_score = _score_asc(float(item["frequency"]), freqs)
                m_score = _score_asc(float(item["monetary"]), monetaries)
                seg = _classify_segment(r_score, f_score, m_score)
            segment_counts[seg] += 1
            scored.append(
                {
                    **item,
                    "r_score": r_score,
                    "f_score": f_score,
                    "m_score": m_score,
                    "rfm_composite": f"{r_score}{f_score}{m_score}",
                    "rfm_segment": seg,
                }
            )

        scored.sort(key=lambda x: (-x["monetary"], x["recency_days"]))
        return {
            "as_of_date": ref_date.isoformat(),
            "total_customers": len(scored),
            "segment_summary": dict(segment_counts),
            "customers": scored,
        }
