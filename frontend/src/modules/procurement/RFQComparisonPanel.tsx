import React, { useState } from "react";
import { api } from "../../services/apiClient";

export const RFQComparisonPanel: React.FC<{ onVendorCreated: () => void }> = ({ onVendorCreated }) => {
  const [form, setForm] = useState({ vendor_code: "", name: "", category: "MATERIALS", payment_terms_days: 30 });
  const [msg, setMsg] = useState<string | null>(null);

  const createVendor = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/procurement/vendors", form);
    setMsg(`Vendor '${form.vendor_code.toUpperCase()}' onboarded.`);
    setForm({ vendor_code: "", name: "", category: "MATERIALS", payment_terms_days: 30 });
    onVendorCreated();
  };

  return (
    <form onSubmit={createVendor} className="erp-card space-y-3 p-4">
      <div className="text-sm font-semibold text-slate-800">Onboard Approved Supplier</div>
      {msg && <div className="rounded bg-emerald-50 px-3 py-1.5 text-xs text-emerald-700">{msg}</div>}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
        <input required placeholder="VND-CODE" value={form.vendor_code} onChange={(e) => setForm({ ...form, vendor_code: e.target.value })} className="erp-input uppercase" />
        <input required placeholder="Supplier Legal Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="erp-input md:col-span-2" />
        <input required type="number" placeholder="Net Terms (Days)" value={form.payment_terms_days} onChange={(e) => setForm({ ...form, payment_terms_days: Number(e.target.value) })} className="erp-input" />
        <button type="submit" className="erp-btn-primary">Register Vendor</button>
      </div>
    </form>
  );
};
