import React, { useState } from "react";
import { useAuthStore } from "../../app/authStore";
import { api } from "../../services/apiClient";

export const PayrollWizardPanel: React.FC<{ onRunGenerated: () => void }> = ({ onRunGenerated }) => {
  const { activeCompanyId } = useAuthStore();
  const [runCode, setRunCode] = useState(`PR-${new Date().toISOString().slice(0, 7)}`);
  const [periodStart, setPeriodStart] = useState(`${new Date().toISOString().slice(0, 7)}-01`);
  const [periodEnd, setPeriodEnd] = useState(`${new Date().toISOString().slice(0, 7)}-28`);
  const [msg, setMsg] = useState<string | null>(null);

  const generateRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCompanyId) return;
    await api.post("/hrm/payroll-runs", {
      company_id: activeCompanyId,
      run_code: runCode,
      period_start: periodStart,
      period_end: periodEnd,
      currency: "USD",
    });
    setMsg(`Payroll run '${runCode.toUpperCase()}' computed.`);
    onRunGenerated();
  };

  return (
    <form onSubmit={generateRun} className="erp-card space-y-3 p-4">
      <div className="text-sm font-semibold text-slate-800">Generate Monthly Payroll Batch</div>
      {msg && <div className="rounded bg-emerald-50 px-3 py-1.5 text-xs text-emerald-700">{msg}</div>}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-4">
        <input required value={runCode} onChange={(e) => setRunCode(e.target.value)} placeholder="Run Code" className="erp-input uppercase" />
        <input required type="date" value={periodStart} onChange={(e) => setPeriodStart(e.target.value)} className="erp-input" />
        <input required type="date" value={periodEnd} onChange={(e) => setPeriodEnd(e.target.value)} className="erp-input" />
        <button type="submit" className="erp-btn-primary">Compute Payroll</button>
      </div>
    </form>
  );
};
