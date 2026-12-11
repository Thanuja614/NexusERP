"""Intelligent Demand Forecasting and Smart Inventory Optimization powered by Pandas, NumPy & Scikit-learn."""

from __future__ import annotations

import math
import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import ResourceNotFoundError
from app.core.tenancy import TenantContext
from app.modules.ai.models import AIPredictionRecord
from app.modules.inventory.models import InventoryItem, StockLevel, StockMovement, Warehouse
from app.modules.sales_crm.models import SalesOrder, SalesOrderLine


def _build_time_features(indices: np.ndarray, period: float = 12.0) -> np.ndarray:
    """Create trend + seasonal harmonic features for time-series regression."""
    sin1 = np.sin(2.0 * np.pi * indices / period)
    cos1 = np.cos(2.0 * np.pi * indices / period)
    sin2 = np.sin(4.0 * np.pi * indices / period)
    cos2 = np.cos(4.0 * np.pi * indices / period)
    return np.column_stack([indices, sin1, cos1, sin2, cos2])


class DemandAndInventoryAIService:
    """Provides Scikit-learn demand forecasting, backtesting, and inventory optimization."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def forecast_item_demand(
        self,
        tenant: TenantContext,
        item_id: uuid.UUID,
        *,
        horizon_months: int = 3,
        synthetic_history: list[float] | None = None,
    ) -> dict[str, Any]:
        """Predict future product demand using Ridge regression with seasonal harmonics and evaluate accuracy."""
        item = self.db.get(InventoryItem, item_id)
        if item is None or item.is_deleted:
            raise ResourceNotFoundError("Inventory item not found.")
        tenant.assert_same_organization(item.organization_id)

        series_values: list[float] = []
        period_labels: list[str] = []

        if synthetic_history and len(synthetic_history) >= 4:
            series_values = [float(v) for v in synthetic_history]
            base_month = date.today().replace(day=1)
            for idx in range(len(series_values)):
                m_offset = len(series_values) - idx
                approx_date = base_month - timedelta(days=30 * m_offset)
                period_labels.append(approx_date.strftime("%Y-%m"))
        else:
            # Pull historical sales order quantities and outbound stock movements
            so_rows = self.db.execute(
                select(SalesOrder.order_date, SalesOrderLine.quantity)
                .join(SalesOrder, SalesOrder.id == SalesOrderLine.sales_order_id)
                .where(
                    SalesOrder.organization_id == tenant.organization_id,
                    SalesOrderLine.inventory_item_id == item.id,
                    SalesOrder.status != "CANCELLED",
                )
            ).all()
            mv_rows = self.db.execute(
                select(StockMovement.movement_at, StockMovement.quantity_delta)
                .where(
                    StockMovement.organization_id == tenant.organization_id,
                    StockMovement.item_id == item.id,
                    StockMovement.quantity_delta < 0,
                )
            ).all()

            records = [{"dt": r.order_date, "qty": float(r.quantity)} for r in so_rows]
            if not records:
                records = [{"dt": r.movement_at.date(), "qty": abs(float(r.quantity_delta))} for r in mv_rows]

            if records:
                df = pd.DataFrame(records)
                df["month"] = pd.to_datetime(df["dt"]).dt.to_period("M").astype(str)
                monthly = df.groupby("month")["qty"].sum().sort_index()
                period_labels = monthly.index.tolist()
                series_values = [float(v) for v in monthly.values]

        # Graceful statistical fallback if history has fewer than 4 periods
        if len(series_values) < 4:
            baseline = float(np.mean(series_values)) if series_values else float(item.reorder_quantity) * 0.5
            series_values = series_values or [baseline]
            forecasts = [
                {"period_index": i + 1, "predicted_demand": round(max(0.0, baseline), 2)}
                for i in range(horizon_months)
            ]
            metrics = {"mae": 0.0, "rmse": 0.0, "mape_percent": 0.0, "model": "MovingBaseline"}
        else:
            y = np.array(series_values, dtype=float)
            x_idx = np.arange(len(y), dtype=float)
            X = _build_time_features(x_idx)

            # Holdout backtest on trailing window (min 2 points)
            split = max(3, len(y) - max(2, len(y) // 4))
            if split < len(y):
                bt_model = Ridge(alpha=1.0)
                bt_model.fit(X[:split], y[:split])
                y_val_pred = np.maximum(0.0, bt_model.predict(X[split:]))
                y_val_true = y[split:]
                mae = float(mean_absolute_error(y_val_true, y_val_pred))
                rmse = float(math.sqrt(mean_squared_error(y_val_true, y_val_pred)))
                denom = np.where(y_val_true == 0, 1.0, y_val_true)
                mape = float(np.mean(np.abs((y_val_true - y_val_pred) / denom)) * 100.0)
                comparison = [
                    {
                        "period": period_labels[split + i] if split + i < len(period_labels) else f"T+{i+1}",
                        "actual": round(float(y_val_true[i]), 2),
                        "predicted": round(float(y_val_pred[i]), 2),
                    }
                    for i in range(len(y_val_true))
                ]
            else:
                mae, rmse, mape, comparison = 0.0, 0.0, 0.0, []

            full_model = Ridge(alpha=1.0)
            full_model.fit(X, y)
            future_idx = np.arange(len(y), len(y) + horizon_months, dtype=float)
            future_preds = np.maximum(0.0, full_model.predict(_build_time_features(future_idx)))
            forecasts = [
                {"period_index": i + 1, "predicted_demand": round(float(val), 2)}
                for i, val in enumerate(future_preds)
            ]
            metrics = {
                "mae": round(mae, 2),
                "rmse": round(rmse, 2),
                "mape_percent": round(mape, 2),
                "model": "RidgeHarmonicTrend",
                "backtest_comparison": comparison,
            }

        on_hand = self.db.scalar(
            select(func.coalesce(func.sum(StockLevel.quantity_on_hand - StockLevel.quantity_reserved), 0)).where(
                StockLevel.organization_id == tenant.organization_id,
                StockLevel.item_id == item.id,
            )
        ) or Decimal("0.000")
        total_forecast = sum(f["predicted_demand"] for f in forecasts)
        net_procurement_needed = max(0.0, round(total_forecast - float(on_hand), 2))

        pred_rec = AIPredictionRecord(
            organization_id=tenant.organization_id,
            company_id=tenant.company_id,
            domain="DEMAND_FORECAST",
            model_name=metrics["model"],
            target_entity_id=item.id,
            horizon_days=horizon_months * 30,
            predicted_payload={
                "forecasts": forecasts,
                "recommended_procurement_qty": net_procurement_needed,
            },
            metrics_json=metrics,
            confidence_score=Decimal(str(max(0.5, min(0.98, 1.0 - (metrics["mape_percent"] / 200.0))))).quantize(
                Decimal("0.0001")
            ),
            created_by=tenant.user_id,
            updated_by=tenant.user_id,
        )
        self.db.add(pred_rec)
        self.db.flush()

        return {
            "item_id": str(item.id),
            "sku": item.sku,
            "name": item.name,
            "current_available_stock": float(on_hand),
            "historical_points": len(series_values),
            "forecasts": forecasts,
            "total_predicted_demand": round(total_forecast, 2),
            "recommended_procurement_qty": net_procurement_needed,
            "metrics": metrics,
        }

    def smart_inventory_optimization(self, tenant: TenantContext) -> dict[str, Any]:
        """Classify SKUs (stockout risk, overstock, slow-moving), compute EOQ & safety stock, and warehouse utilization."""
        items = list(
            self.db.scalars(
                select(InventoryItem).where(
                    InventoryItem.organization_id == tenant.organization_id, InventoryItem.is_deleted.is_(False)
                )
            ).all()
        )
        since_90 = date.today() - timedelta(days=90)
        recommendations = []
        for item in items:
            stock_row = self.db.execute(
                select(
                    func.coalesce(func.sum(StockLevel.quantity_on_hand), 0),
                    func.coalesce(func.sum(StockLevel.quantity_reserved), 0),
                ).where(
                    StockLevel.organization_id == tenant.organization_id,
                    StockLevel.item_id == item.id,
                )
            ).one()
            on_hand = float(stock_row[0])
            reserved = float(stock_row[1])
            available = on_hand - reserved

            outbound_90 = self.db.scalar(
                select(func.coalesce(func.sum(func.abs(StockMovement.quantity_delta)), 0)).where(
                    StockMovement.organization_id == tenant.organization_id,
                    StockMovement.item_id == item.id,
                    StockMovement.quantity_delta < 0,
                    StockMovement.movement_at >= since_90,
                )
            ) or 0
            daily_velocity = float(outbound_90) / 90.0
            annual_demand = daily_velocity * 365.0
            unit_cost = max(1.0, float(item.standard_cost))
            # Classic Economic Order Quantity assuming $50 order cost and 20% annual holding rate
            eoq = round(math.sqrt((2.0 * max(1.0, annual_demand) * 50.0) / (unit_cost * 0.20)), 2)
            safety_stock = round(daily_velocity * 14.0, 2)
            days_of_supply = round(available / daily_velocity, 1) if daily_velocity > 0 else (999.0 if available > 0 else 0.0)

            flags: list[str] = []
            if available <= float(item.reorder_level) or days_of_supply < 10.0:
                flags.append("STOCKOUT_RISK")
            if daily_velocity < 0.05 and on_hand > 0:
                flags.append("SLOW_MOVING")
            if available > max(float(item.reorder_quantity) * 3.0, eoq * 2.5) and on_hand > 0:
                flags.append("OVERSTOCKED")

            recommendations.append(
                {
                    "item_id": str(item.id),
                    "sku": item.sku,
                    "name": item.name,
                    "available_stock": round(available, 2),
                    "daily_velocity": round(daily_velocity, 3),
                    "days_of_supply": days_of_supply,
                    "recommended_safety_stock": safety_stock,
                    "economic_order_qty": eoq,
                    "flags": flags,
                }
            )

        warehouses = list(
            self.db.scalars(
                select(Warehouse).where(Warehouse.organization_id == tenant.organization_id, Warehouse.is_deleted.is_(False))
            ).all()
        )
        wh_util = []
        for wh in warehouses:
            units = float(
                self.db.scalar(
                    select(func.coalesce(func.sum(StockLevel.quantity_on_hand), 0)).where(StockLevel.warehouse_id == wh.id)
                )
                or 0
            )
            cap = float(wh.total_capacity_units)
            wh_util.append(
                {
                    "warehouse_code": wh.code,
                    "units_on_hand": units,
                    "capacity_units": cap,
                    "utilization_percent": round((units / cap) * 100.0, 2) if cap > 0 else 0.0,
                }
            )

        return {
            "sku_count": len(recommendations),
            "stockout_risk_count": len([r for r in recommendations if "STOCKOUT_RISK" in r["flags"]]),
            "slow_moving_count": len([r for r in recommendations if "SLOW_MOVING" in r["flags"]]),
            "overstocked_count": len([r for r in recommendations if "OVERSTOCKED" in r["flags"]]),
            "items": recommendations,
            "warehouse_utilization": wh_util,
        }
