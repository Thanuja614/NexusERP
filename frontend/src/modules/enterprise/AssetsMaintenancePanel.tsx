import React, { useState } from "react";
import { useAuthStore } from "../../app/authStore";
import { api } from "../../services/apiClient";

export const AssetsMaintenancePanel: React.FC<{ onCreated: () => void }> = ({ onCreated }) => {
  const { activeCompanyId } = useAuthStore();
  const [form, setForm] = useState({
    asset_code: "",
    name: "",
    category: "MACHINERY",
    purchase_date: new Date().toISOString().slice(0, 10),
    purchase_cost: "12000.00",
    useful_life_months: 60,
  });

  const registerAsset = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/enterprise/assets", form);
    setForm({ ...form, asset_code: "", name: "" });
    onCreated();
  };

  return (
    <form onSubmit={registerAsset} className="erp-card space-y-3 p-4">
      <div className="text-sm font-semibold text-slate-800">
        Register Fixed Asset &amp; Equipment {activeCompanyId ? "" : "(Default Scope)"}
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
        <input required placeholder="AST-01" value={form.asset_code} onChange={(e) => setForm({ ...form, asset_code: e.target.value })} className="erp-input uppercase" />
        <input required placeholder="Asset Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="erp-input md:col-span-2" />
        <input required type="number" step="0.01" placeholder="Purchase Cost" value={form.purchase_cost} onChange={(e) => setForm({ ...form, purchase_cost: e.target.value })} className="erp-input" />
        <button type="submit" className="erp-btn-primary">Register Asset</button>
      </div>
    </form>
  );
};
