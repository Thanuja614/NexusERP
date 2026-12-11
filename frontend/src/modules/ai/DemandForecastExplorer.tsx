import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../../services/apiClient";
import type { InventoryItem } from "../../types/erp";

export const DemandForecastExplorer: React.FC = () => {
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [itemId, setItemId] = useState("");
  const [forecast, setForecast] = useState<{
    sku: string;
    total_predicted_demand: number;
    recommended_procurement_qty: number;
    forecasts: Array<{ period_index: number; predicted_demand: number }>;
    metrics: { model: string; mape_percent: number };
  } | null>(null);

  useEffect(() => {
    void (async () => {
      const list = await api.get<InventoryItem[]>("/inventory/items").catch(() => []);
      setItems(list);
      if (list[0]) setItemId(list[0].id);
    })();
  }, []);

  const runForecast = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!itemId) return;
    const res = await api.post<typeof forecast>("/ai/demand-forecast", {
      item_id: itemId,
      horizon_months: 4,
    });
    setForecast(res);
  };

  return (
    <div className="erp-card space-y-3 p-4">
      <h3 className="text-sm font-semibold text-slate-800">SKU Demand Forecasting (Ridge Harmonic Trend)</h3>
      <form onSubmit={runForecast} className="flex flex-wrap gap-2">
        <select required value={itemId} onChange={(e) => setItemId(e.target.value)} className="erp-input max-w-xs">
          <option value="">Select SKU...</option>
          {items.map((i) => <option key={i.id} value={i.id}>{i.sku} - {i.name}</option>)}
        </select>
        <button type="submit" className="erp-btn-primary">Run 4-Month Forecast</button>
      </form>
      {forecast && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div className="space-y-1.5 text-xs">
            <div><span className="text-slate-500">Model:</span> {forecast.metrics.model}</div>
            <div><span className="text-slate-500">Backtest MAPE:</span> {forecast.metrics.mape_percent}%</div>
            <div><span className="text-slate-500">4M Total Demand:</span> <strong>{forecast.total_predicted_demand}</strong></div>
            <div><span className="text-slate-500">Recommended Order:</span> <strong className="text-enterprise-700">{forecast.recommended_procurement_qty}</strong></div>
          </div>
          <div className="h-44 md:col-span-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={forecast.forecasts}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="period_index" tickFormatter={(v) => `M+${v}`} tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="predicted_demand" fill="#2454a1" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  );
};
