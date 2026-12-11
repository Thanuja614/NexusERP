"""Inventory ABC (value concentration) & XYZ (demand variability) matrix classification service."""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.tenancy import TenantContext
from app.db.mixins import utcnow
from app.modules.inventory.models import InventoryItem, StockLevel, StockMovement


class InventoryABCXYZService:
    """Computes Pareto ABC valuation tiers and XYZ demand volatility scores per active SKU."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def classify_abc_xyz(self, tenant: TenantContext, *, lookback_days: int = 90) -> dict[str, Any]:
        items = self.db.scalars(
            select(InventoryItem).where(
                InventoryItem.organization_id == tenant.organization_id,
                InventoryItem.is_deleted.is_(False),
                InventoryItem.is_active.is_(True),
            )
        ).all()

        levels = self.db.scalars(
            select(StockLevel).where(StockLevel.organization_id == tenant.organization_id)
        ).all()
        value_by_item: dict[Any, float] = defaultdict(float)
        qty_by_item: dict[Any, float] = defaultdict(float)
        for lv in levels:
            qty = float(Decimal(lv.quantity_on_hand))
            cost = float(Decimal(lv.weighted_avg_cost))
            qty_by_item[lv.item_id] += qty
            value_by_item[lv.item_id] += max(0.0, qty * cost)

        since = utcnow() - timedelta(days=lookback_days)
        movements = self.db.scalars(
            select(StockMovement).where(
                StockMovement.organization_id == tenant.organization_id,
                StockMovement.movement_at >= since,
                StockMovement.quantity_delta < 0,
            )
        ).all()
        issues_by_item: dict[Any, list[float]] = defaultdict(list)
        for mv in movements:
            issues_by_item[mv.item_id].append(abs(float(Decimal(mv.quantity_delta))))

        sku_rows: list[dict[str, Any]] = []
        for item in items:
            stock_val = value_by_item.get(item.id, 0.0)
            if stock_val == 0.0 and qty_by_item.get(item.id, 0.0) == 0.0:
                stock_val = float(Decimal(item.standard_cost)) * 0.0
            sku_rows.append(
                {
                    "item_id": str(item.id),
                    "_uuid": item.id,
                    "sku": item.sku,
                    "name": item.name,
                    "on_hand_quantity": round(qty_by_item.get(item.id, 0.0), 3),
                    "valuation": round(stock_val, 2),
                }
            )

        sku_rows.sort(key=lambda r: -r["valuation"])
        total_valuation = sum(r["valuation"] for r in sku_rows)

        cumulative = 0.0
        matrix_counts: Counter[str] = Counter()
        classified: list[dict[str, Any]] = []
        for row in sku_rows:
            val = row["valuation"]
            cumulative += val
            cum_pct = (cumulative / total_valuation) if total_valuation > 0 else 1.0
            if val == 0.0 and total_valuation > 0:
                abc = "C"
            elif cum_pct <= 0.80 or (len(classified) == 0 and total_valuation > 0):
                abc = "A"
            elif cum_pct <= 0.95:
                abc = "B"
            else:
                abc = "C"

            demands = issues_by_item.get(row.pop("_uuid"), [])
            if len(demands) >= 2:
                mean_d = sum(demands) / len(demands)
                variance = sum((x - mean_d) ** 2 for x in demands) / len(demands)
                cv = math.sqrt(variance) / mean_d if mean_d > 0 else 0.0
                xyz = "X" if cv <= 0.5 else ("Y" if cv <= 1.0 else "Z")
            elif len(demands) == 1:
                cv = 0.0
                xyz = "Y"
            else:
                cv = 0.0
                xyz = "Z"

            cell = f"{abc}{xyz}"
            matrix_counts[cell] += 1
            classified.append(
                {
                    **row,
                    "cumulative_value_pct": round(cum_pct * 100.0, 2),
                    "abc_class": abc,
                    "xyz_class": xyz,
                    "combined_class": cell,
                    "demand_events": len(demands),
                    "coefficient_of_variation": round(cv, 3),
                }
            )

        return {
            "lookback_days": lookback_days,
            "total_skus": len(classified),
            "total_valuation": round(total_valuation, 2),
            "matrix_summary": dict(matrix_counts),
            "items": classified,
        }
