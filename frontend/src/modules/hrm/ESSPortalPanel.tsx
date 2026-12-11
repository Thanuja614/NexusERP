import React, { useEffect, useState } from "react";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";

interface ESSSummary {
  linked_employee: { id: string; employee_code: string; name: string; status: string } | null;
  leave_requests: Array<{ id: string; start_date: string; end_date: string; status: string }>;
  payslips: Array<{ id: string; gross_pay: string; net_pay: string }>;
  lifecycle_tasks: Array<{ id: string; phase: string; title: string; is_completed: boolean }>;
}

export const ESSPortalPanel: React.FC = () => {
  const [ess, setEss] = useState<ESSSummary | null>(null);

  useEffect(() => {
    void (async () => {
      const data = await api.get<ESSSummary>("/hrm/ess/summary").catch(() => null);
      setEss(data);
    })();
  }, []);

  if (!ess || !ess.linked_employee) {
    return (
      <div className="erp-card p-4 text-xs text-slate-500">
        No employee profile is currently linked to this login account. Link a `user_id` to an employee record to enable Employee Self-Service.
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      <div className="erp-card p-4 text-xs space-y-2">
        <div className="font-semibold text-slate-800">My Profile</div>
        <div>{ess.linked_employee.name} ({ess.linked_employee.employee_code})</div>
        <StatusBadge value={ess.linked_employee.status} />
      </div>
      <div className="erp-card p-4 text-xs space-y-1.5">
        <div className="font-semibold text-slate-800">Recent Payslips ({ess.payslips.length})</div>
        {ess.payslips.slice(0, 4).map((p) => (
          <div key={p.id} className="flex justify-between border-b border-slate-100 py-1">
            <span>Gross: ${p.gross_pay}</span>
            <span className="font-semibold">Net: ${p.net_pay}</span>
          </div>
        ))}
      </div>
      <div className="erp-card p-4 text-xs space-y-1.5">
        <div className="font-semibold text-slate-800">Lifecycle Checklist ({ess.lifecycle_tasks.length})</div>
        {ess.lifecycle_tasks.map((t) => (
          <div key={t.id} className="flex items-center justify-between">
            <span>{t.title}</span>
            <StatusBadge value={t.is_completed ? "COMPLETED" : "PENDING"} />
          </div>
        ))}
      </div>
    </div>
  );
};
