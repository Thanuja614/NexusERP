import React, { useState } from "react";
import { api } from "../../services/apiClient";

export const WorkflowDesignerPanel: React.FC<{ onCreated: () => void }> = ({ onCreated }) => {
  const [form, setForm] = useState({
    code: "",
    name: "",
    module: "PROCUREMENT",
    trigger_event: "po.submitted",
    threshold_amount: "5000",
    step1_role: "INVENTORY_MANAGER",
    step2_role: "FINANCE_CONTROLLER",
  });

  const createWorkflow = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/workflows/definitions", {
      code: form.code,
      name: form.name,
      module: form.module,
      trigger_type: "THRESHOLD",
      trigger_event: form.trigger_event,
      condition_json: { field: "amount", op: "gt", value: Number(form.threshold_amount) },
      steps: [
        { step_order: 1, step_name: "Manager Review", assigned_role: form.step1_role },
        { step_order: 2, step_name: "Controller Signoff", assigned_role: form.step2_role },
      ],
      actions: [{ type: "NOTIFY", title: form.name, message: "Approval workflow started." }],
    });
    setForm({ ...form, code: "", name: "" });
    onCreated();
  };

  return (
    <form onSubmit={createWorkflow} className="erp-card space-y-3 p-4">
      <div className="text-sm font-semibold text-slate-800">Configure Conditional 2-Stage Approval Rule</div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-5">
        <input required placeholder="WF-CODE" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="erp-input uppercase" />
        <input required placeholder="Workflow Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="erp-input" />
        <input required placeholder="Event (po.submitted)" value={form.trigger_event} onChange={(e) => setForm({ ...form, trigger_event: e.target.value })} className="erp-input" />
        <input required type="number" placeholder="Threshold >" value={form.threshold_amount} onChange={(e) => setForm({ ...form, threshold_amount: e.target.value })} className="erp-input" />
        <button type="submit" className="erp-btn-primary">Save Rule</button>
      </div>
    </form>
  );
};
