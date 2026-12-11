import React, { useState } from "react";
import { api } from "../../services/apiClient";

export const ProjectDetailPanel: React.FC<{ onCreated: () => void }> = ({ onCreated }) => {
  const [form, setForm] = useState({
    project_code: "",
    name: "",
    start_date: new Date().toISOString().slice(0, 10),
    end_date: new Date(Date.now() + 90 * 86400000).toISOString().slice(0, 10),
    budget_amount: "15000.00",
    contract_value: "25000.00",
  });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/projects", form);
    setForm({ ...form, project_code: "", name: "" });
    onCreated();
  };

  return (
    <form onSubmit={submit} className="erp-card grid grid-cols-1 gap-3 p-4 md:grid-cols-6">
      <input required placeholder="PRJ-01" value={form.project_code} onChange={(e) => setForm({ ...form, project_code: e.target.value })} className="erp-input uppercase" />
      <input required placeholder="Project Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="erp-input md:col-span-2" />
      <input required type="number" step="0.01" placeholder="Budget" value={form.budget_amount} onChange={(e) => setForm({ ...form, budget_amount: e.target.value })} className="erp-input" />
      <input required type="number" step="0.01" placeholder="Contract" value={form.contract_value} onChange={(e) => setForm({ ...form, contract_value: e.target.value })} className="erp-input" />
      <button type="submit" className="erp-btn-primary">Create Project</button>
    </form>
  );
};
