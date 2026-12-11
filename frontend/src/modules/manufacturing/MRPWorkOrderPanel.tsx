import React, { useState } from "react";
import { api } from "../../services/apiClient";

interface BomOption {
  id: string;
  bom_code: string;
}

export const MRPWorkOrderPanel: React.FC<{ boms: BomOption[] }> = ({ boms }) => {
  const [bomId, setBomId] = useState("");
  const [qty, setQty] = useState("10");
  const [mrpRes, setMrpRes] = useState<{
    estimated_routing_hours: string;
    materials: Array<{ sku: string; name: string; gross_required: string; available_stock: string; net_shortage: string }>;
  } | null>(null);

  const runMrp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bomId) return;
    const res = await api.get<typeof mrpRes>(`/manufacturing/boms/${bomId}/mrp?target_quantity=${qty}`);
    setMrpRes(res);
  };

  return (
    <div className="erp-card space-y-3 p-4">
      <h3 className="text-sm font-semibold text-slate-800">MRP Net Material Requirement Simulator</h3>
      <form onSubmit={runMrp} className="flex flex-wrap gap-2">
        <select required value={bomId} onChange={(e) => setBomId(e.target.value)} className="erp-input max-w-xs">
          <option value="">Select BOM...</option>
          {boms.map((b) => <option key={b.id} value={b.id}>{b.bom_code}</option>)}
        </select>
        <input required type="number" step="1" value={qty} onChange={(e) => setQty(e.target.value)} className="erp-input max-w-[120px]" />
        <button type="submit" className="erp-btn-primary">Explode MRP</button>
      </form>
      {mrpRes && (
        <div className="space-y-1.5 text-xs">
          <div className="text-slate-600">Estimated Routing Hours: <span className="font-semibold">{mrpRes.estimated_routing_hours}h</span></div>
          {mrpRes.materials.map((m) => (
            <div key={m.sku} className="flex justify-between rounded border border-slate-200 px-3 py-1.5">
              <span>{m.sku} — {m.name}</span>
              <span>Gross: {m.gross_required} | Avail: {m.available_stock} | <strong className="text-rose-700">Short: {m.net_shortage}</strong></span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
