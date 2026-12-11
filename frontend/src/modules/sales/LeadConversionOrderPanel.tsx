import React, { useState } from "react";
import { api } from "../../services/apiClient";

export const LeadConversionOrderPanel: React.FC<{ onUpdated: () => void }> = ({ onUpdated }) => {
  const [leadForm, setLeadForm] = useState({ lead_number: "", company_name: "", contact_name: "", estimated_value: "5000.00" });
  const [msg, setMsg] = useState<string | null>(null);

  const createLead = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/sales/leads", { ...leadForm, score: 75 });
    setMsg(`Lead '${leadForm.company_name}' captured into pipeline.`);
    setLeadForm({ lead_number: "", company_name: "", contact_name: "", estimated_value: "5000.00" });
    onUpdated();
  };

  return (
    <form onSubmit={createLead} className="erp-card space-y-3 p-4">
      <div className="text-sm font-semibold text-slate-800">Capture New Sales Lead</div>
      {msg && <div className="rounded bg-emerald-50 px-3 py-1.5 text-xs text-emerald-700">{msg}</div>}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
        <input required placeholder="LD-001" value={leadForm.lead_number} onChange={(e) => setLeadForm({ ...leadForm, lead_number: e.target.value })} className="erp-input uppercase" />
        <input required placeholder="Company Name" value={leadForm.company_name} onChange={(e) => setLeadForm({ ...leadForm, company_name: e.target.value })} className="erp-input" />
        <input required placeholder="Primary Contact" value={leadForm.contact_name} onChange={(e) => setLeadForm({ ...leadForm, contact_name: e.target.value })} className="erp-input" />
        <input required type="number" step="0.01" placeholder="Est. Value" value={leadForm.estimated_value} onChange={(e) => setLeadForm({ ...leadForm, estimated_value: e.target.value })} className="erp-input" />
        <button type="submit" className="erp-btn-primary">Add Lead</button>
      </div>
    </form>
  );
};
