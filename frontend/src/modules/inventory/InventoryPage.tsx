import React, { useEffect, useState } from "react";
import { AlertCircle, Plus } from "lucide-react";
import { useAuthStore } from "../../app/authStore";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { InventoryItem } from "../../types/erp";
import { StockTransferAdjustmentPanel } from "./StockTransferAdjustmentPanel";

interface ValuationResp {
  total_inventory_value: string;
  warehouses: Array<{
    warehouse_id: string;
    code: string;
    name: string;
    units_on_hand: string;
    capacity_units: string;
    utilization_percent: number;
    valuation: string;
  }>;
}

interface StockLevelItem {
  id: string;
  item_id: string;
  warehouse_id: string;
  quantity_on_hand: string;
  quantity_reserved: string;
  available: string;
  weighted_avg_cost: string;
}

export const InventoryPage: React.FC = () => {
  const { activeCompanyId } = useAuthStore();
  const [items, setItems] = useState<InventoryItem[]>([]);
  const [valuation, setValuation] = useState<ValuationResp | null>(null);
  const [levels, setLevels] = useState<StockLevelItem[]>([]);
  const [alerts, setAlerts] = useState<Array<{ sku: string; name: string; available: string; reorder_level: string }>>([]);
  const [showNew, setShowNew] = useState(false);
  const [skuForm, setSkuForm] = useState({ sku: "", name: "", reorder_level: "10", standard_cost: "25.00" });

  const load = async () => {
    const [it, val, lv, al] = await Promise.all([
      api.get<InventoryItem[]>("/inventory/items").catch(() => []),
      api.get<ValuationResp>("/inventory/reports/valuation").catch(() => null),
      api.get<StockLevelItem[]>("/inventory/stock-levels").catch(() => []),
      api.get<Array<{ sku: string; name: string; available: string; reorder_level: string }>>("/inventory/alerts/reorder").catch(() => []),
    ]);
    setItems(it);
    setValuation(val);
    setLevels(lv);
    setAlerts(al);
  };

  useEffect(() => {
    void load();
  }, [activeCompanyId]);

  const createSku = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/inventory/items", skuForm);
    setShowNew(false);
    setSkuForm({ sku: "", name: "", reorder_level: "10", standard_cost: "25.00" });
    await load();
  };

  const itemCols: ColumnDef<InventoryItem>[] = [
    { key: "sku", header: "SKU", sortable: true },
    { key: "barcode", header: "Barcode" },
    { key: "name", header: "Item Description", sortable: true },
    { key: "item_type", header: "Type", render: (r) => <StatusBadge value={r.item_type} /> },
    { key: "reorder_level", header: "Reorder Lvl", align: "right" },
    { key: "standard_cost", header: "Std Cost", align: "right" },
    { key: "is_active", header: "Status", render: (r) => <StatusBadge value={r.is_active ? "ACTIVE" : "INACTIVE"} /> },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Inventory & Multi-Warehouse"
        title="Stock Control, Warehouses & Valuation"
        subtitle="Track real-time on-hand/reserved stock, weighted average cost, and reorder alerts"
        actions={
          <button type="button" onClick={() => setShowNew((v) => !v)} className="erp-btn-primary">
            <Plus className="h-4 w-4" /> New SKU
          </button>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiMetric label="Total Valuation" value={`$${valuation?.total_inventory_value ?? "0.00"}`} />
        <KpiMetric label="Active SKUs" value={items.length} />
        <KpiMetric label="Warehouses" value={valuation?.warehouses.length ?? 0} />
        <KpiMetric label="Low Stock Alerts" value={alerts.length} />
      </div>

      {showNew && (
        <form onSubmit={createSku} className="erp-card grid grid-cols-1 gap-3 p-4 md:grid-cols-4">
          <input required placeholder="SKU (e.g. PUMP-01)" value={skuForm.sku} onChange={(e) => setSkuForm({ ...skuForm, sku: e.target.value })} className="erp-input uppercase" />
          <input required placeholder="Item Name" value={skuForm.name} onChange={(e) => setSkuForm({ ...skuForm, name: e.target.value })} className="erp-input" />
          <input required type="number" step="0.01" placeholder="Reorder Level" value={skuForm.reorder_level} onChange={(e) => setSkuForm({ ...skuForm, reorder_level: e.target.value })} className="erp-input" />
          <div className="flex gap-2">
            <input required type="number" step="0.01" placeholder="Std Cost" value={skuForm.standard_cost} onChange={(e) => setSkuForm({ ...skuForm, standard_cost: e.target.value })} className="erp-input" />
            <button type="submit" className="erp-btn-primary shrink-0">Save</button>
          </div>
        </form>
      )}

      {alerts.length > 0 && (
        <div className="erp-card border-amber-200 bg-amber-50/60 p-4">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-800">
            <AlertCircle className="h-4 w-4" /> Items At or Below Reorder Point ({alerts.length})
          </h3>
          <div className="mt-2 flex flex-wrap gap-2">
            {alerts.map((a) => (
              <span key={a.sku} className="rounded border border-amber-300 bg-white px-2.5 py-1 text-xs text-amber-900">
                {a.sku}: {a.available} avail (min {a.reorder_level})
              </span>
            ))}
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {(valuation?.warehouses ?? []).map((w) => (
          <div key={w.warehouse_id} className="erp-card p-4">
            <div className="flex items-center justify-between">
              <div className="text-sm font-semibold">{w.name}</div>
              <span className="font-mono text-xs text-slate-500">{w.code}</span>
            </div>
            <div className="mt-2 text-xs text-slate-600">
              Units: {w.units_on_hand} / {w.capacity_units} ({w.utilization_percent}%)
            </div>
            <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-slate-200">
              <div className="h-full bg-enterprise-600" style={{ width: `${Math.min(100, w.utilization_percent)}%` }} />
            </div>
            <div className="mt-2 text-xs font-medium text-slate-800">Value: ${w.valuation}</div>
          </div>
        ))}
      </div>

      <StockTransferAdjustmentPanel items={items} onDone={() => void load()} />

      <DataTable
        rows={items}
        columns={itemCols}
        getRowKey={(r) => r.id}
        searchFields={(r) => `${r.sku} ${r.name} ${r.barcode ?? ""}`}
        filterKey={(r) => r.item_type}
      />

      <div className="text-xs text-slate-500">Tracked stock level buckets: {levels.length}</div>
    </div>
  );
};
