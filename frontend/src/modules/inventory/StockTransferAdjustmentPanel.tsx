import React, { useEffect, useState } from "react";
import { api, ApiError } from "../../services/apiClient";
import type { InventoryItem } from "../../types/erp";

interface WhOption {
  id: string;
  code: string;
  name: string;
}

export const StockTransferAdjustmentPanel: React.FC<{
  items: InventoryItem[];
  onDone: () => void;
}> = ({ items, onDone }) => {
  const [warehouses, setWarehouses] = useState<WhOption[]>([]);
  const [itemId, setItemId] = useState("");
  const [warehouseId, setWarehouseId] = useState("");
  const [delta, setDelta] = useState("10");
  const [unitCost, setUnitCost] = useState("25.00");
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      const whs = await api.get<WhOption[]>("/inventory/warehouses").catch(() => []);
      setWarehouses(whs);
      if (whs[0]) setWarehouseId(whs[0].id);
    })();
  }, []);

  const submitAdjustment = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.post("/inventory/adjustments", {
        item_id: itemId,
        warehouse_id: warehouseId,
        quantity_delta: delta,
        unit_cost: unitCost,
        movement_type: Number(delta) > 0 ? "RECEIPT" : "ISSUE",
      });
      setMsg("Stock movement posted to inventory ledger.");
      onDone();
    } catch (err) {
      setMsg(err instanceof ApiError ? err.detail : "Adjustment rejected.");
    }
  };

  return (
    <form onSubmit={submitAdjustment} className="erp-card space-y-3 p-4">
      <h3 className="text-sm font-semibold text-slate-800">Stock Receipt / Adjustment</h3>
      {msg && <div className="rounded bg-slate-100 px-3 py-1.5 text-xs text-slate-800">{msg}</div>}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
        <select required value={itemId} onChange={(e) => setItemId(e.target.value)} className="erp-input">
          <option value="">Select SKU...</option>
          {items.map((i) => <option key={i.id} value={i.id}>{i.sku} - {i.name}</option>)}
        </select>
        <select required value={warehouseId} onChange={(e) => setWarehouseId(e.target.value)} className="erp-input">
          <option value="">Select Warehouse...</option>
          {warehouses.map((w) => <option key={w.id} value={w.id}>{w.code} - {w.name}</option>)}
        </select>
        <input required type="number" step="0.001" placeholder="Qty (+/-)" value={delta} onChange={(e) => setDelta(e.target.value)} className="erp-input" />
        <input required type="number" step="0.01" placeholder="Unit Cost" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} className="erp-input" />
        <button type="submit" className="erp-btn-primary">Post Movement</button>
      </div>
    </form>
  );
};
