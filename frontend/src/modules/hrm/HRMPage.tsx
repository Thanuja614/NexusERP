import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { useAuthStore } from "../../app/authStore";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { RecordDrawer } from "../../components/RecordDrawer";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { Employee } from "../../types/erp";
import { ESSPortalPanel } from "./ESSPortalPanel";
import { PayrollWizardPanel } from "./PayrollWizardPanel";
import { RecruitmentTrainingPanel } from "./RecruitmentTrainingPanel";

interface LeaveReq {
  id: string;
  employee_id: string;
  start_date: string;
  end_date: string;
  total_days: string;
  reason: string;
  status: string;
}

interface PayrollRun {
  id: string;
  run_code: string;
  period_start: string;
  period_end: string;
  status: string;
  total_gross: string;
  total_tax: string;
  total_net: string;
}

export const HRMPage: React.FC = () => {
  const { activeCompanyId } = useAuthStore();
  const [employees, setEmployees] = useState<Employee[]>([]);
  const [leaves, setLeaves] = useState<LeaveReq[]>([]);
  const [runs, setRuns] = useState<PayrollRun[]>([]);
  const [selectedEmp, setSelectedEmp] = useState<Employee | null>(null);
  const [showNewEmp, setShowNewEmp] = useState(false);
  const [tab, setTab] = useState<"employees" | "leave" | "payroll" | "ats" | "ess">("employees");
  const [empForm, setEmpForm] = useState({
    employee_code: "",
    first_name: "",
    last_name: "",
    work_email: "",
    hire_date: new Date().toISOString().slice(0, 10),
  });

  const load = async () => {
    const [e, l, p] = await Promise.all([
      api.get<Employee[]>("/hrm/employees").catch(() => []),
      api.get<LeaveReq[]>("/hrm/leave-requests").catch(() => []),
      api.get<PayrollRun[]>("/hrm/payroll-runs").catch(() => []),
    ]);
    setEmployees(e);
    setLeaves(l);
    setRuns(p);
  };

  useEffect(() => {
    void load();
  }, []);

  const createEmployee = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/hrm/employees", { ...empForm, company_id: activeCompanyId });
    setShowNewEmp(false);
    setEmpForm({ employee_code: "", first_name: "", last_name: "", work_email: "", hire_date: new Date().toISOString().slice(0, 10) });
    await load();
  };

  const reviewLeave = async (id: string, approve: boolean) => {
    await api.post(`/hrm/leave-requests/${id}/review?approve=${approve}`);
    await load();
  };

  const postPayrollGl = async (runId: string) => {
    const today = new Date().toISOString().slice(0, 10);
    await api.post(`/finance/payroll-runs/${runId}/post-gl?posting_date=${today}`);
    await load();
  };

  const empCols: ColumnDef<Employee>[] = [
    { key: "employee_code", header: "Code", sortable: true },
    { key: "first_name", header: "Employee Name", sortable: true, render: (r) => `${r.first_name} ${r.last_name}` },
    { key: "work_email", header: "Email" },
    { key: "employment_type", header: "Type" },
    { key: "hire_date", header: "Hire Date", sortable: true },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
  ];

  const leaveCols: ColumnDef<LeaveReq>[] = [
    { key: "start_date", header: "From", sortable: true },
    { key: "end_date", header: "To" },
    { key: "total_days", header: "Days", align: "right" },
    { key: "reason", header: "Reason" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
    {
      key: "actions",
      header: "Action",
      render: (r) =>
        r.status === "PENDING" ? (
          <div className="flex gap-1.5">
            <button type="button" onClick={() => void reviewLeave(r.id, true)} className="rounded bg-emerald-600 px-2 py-0.5 text-xs text-white">
              Approve
            </button>
            <button type="button" onClick={() => void reviewLeave(r.id, false)} className="rounded bg-rose-600 px-2 py-0.5 text-xs text-white">
              Reject
            </button>
          </div>
        ) : (
          "-"
        ),
    },
  ];

  const payrollCols: ColumnDef<PayrollRun>[] = [
    { key: "run_code", header: "Run Code", sortable: true },
    { key: "period_start", header: "Period Start" },
    { key: "period_end", header: "Period End" },
    { key: "total_gross", header: "Gross", align: "right" },
    { key: "total_tax", header: "Tax", align: "right" },
    { key: "total_net", header: "Net Pay", align: "right" },
    { key: "status", header: "GL Status", render: (r) => <StatusBadge value={r.status} /> },
    {
      key: "post",
      header: "GL Posting",
      render: (r) =>
        r.status === "DRAFT" ? (
          <button type="button" onClick={() => void postPayrollGl(r.id)} className="erp-btn-secondary py-0.5 text-xs">
            Post to GL
          </button>
        ) : (
          "Posted"
        ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Human Resource Management"
        title="Workforce, Leave & Payroll Operations"
        subtitle="Manage employee onboarding, attendance, time-off approvals, and payroll GL batches"
        actions={
          <button type="button" onClick={() => setShowNewEmp((v) => !v)} className="erp-btn-primary">
            <Plus className="h-4 w-4" /> Hire Employee
          </button>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Total Employees" value={employees.length} />
        <KpiMetric label="Pending Leave Requests" value={leaves.filter((l) => l.status === "PENDING").length} />
        <KpiMetric label="Payroll Runs" value={runs.length} />
      </div>

      {showNewEmp && (
        <form onSubmit={createEmployee} className="erp-card grid grid-cols-1 gap-3 p-4 md:grid-cols-5">
          <input required placeholder="EMP-101" value={empForm.employee_code} onChange={(e) => setEmpForm({ ...empForm, employee_code: e.target.value })} className="erp-input uppercase" />
          <input required placeholder="First Name" value={empForm.first_name} onChange={(e) => setEmpForm({ ...empForm, first_name: e.target.value })} className="erp-input" />
          <input required placeholder="Last Name" value={empForm.last_name} onChange={(e) => setEmpForm({ ...empForm, last_name: e.target.value })} className="erp-input" />
          <input required type="email" placeholder="Work Email" value={empForm.work_email} onChange={(e) => setEmpForm({ ...empForm, work_email: e.target.value })} className="erp-input" />
          <div className="flex gap-2">
            <input required type="date" value={empForm.hire_date} onChange={(e) => setEmpForm({ ...empForm, hire_date: e.target.value })} className="erp-input" />
            <button type="submit" className="erp-btn-primary shrink-0">Create</button>
          </div>
        </form>
      )}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2 text-xs font-medium">
        {(["employees", "leave", "payroll", "ats", "ess"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`rounded px-3 py-1.5 capitalize ${tab === t ? "bg-enterprise-600 text-white" : "text-slate-600 hover:bg-slate-200"}`}
          >
            {t === "leave" ? "Leave Management" : t === "payroll" ? "Payroll Runs" : t === "ats" ? "ATS & Training" : t === "ess" ? "Self-Service (ESS)" : "Employee Directory"}
          </button>
        ))}
      </div>

      {tab === "employees" && (
        <DataTable
          rows={employees}
          columns={empCols}
          getRowKey={(r) => r.id}
          searchFields={(r) => `${r.employee_code} ${r.first_name} ${r.last_name} ${r.work_email}`}
          filterKey={(r) => r.status}
          onRowClick={(r) => setSelectedEmp(r)}
        />
      )}
      {tab === "leave" && <DataTable rows={leaves} columns={leaveCols} getRowKey={(r) => r.id} filterKey={(r) => r.status} />}
      {tab === "payroll" && (
        <div className="space-y-4">
          <PayrollWizardPanel onRunGenerated={() => void load()} />
          <DataTable rows={runs} columns={payrollCols} getRowKey={(r) => r.id} />
        </div>
      )}
      {tab === "ats" && <RecruitmentTrainingPanel />}
      {tab === "ess" && <ESSPortalPanel />}

      <RecordDrawer
        open={Boolean(selectedEmp)}
        title={selectedEmp ? `${selectedEmp.first_name} ${selectedEmp.last_name}` : ""}
        subtitle={selectedEmp?.employee_code}
        onClose={() => setSelectedEmp(null)}
      >
        {selectedEmp && (
          <div className="space-y-3 text-sm">
            <div><span className="font-medium text-slate-500">Email:</span> {selectedEmp.work_email}</div>
            <div><span className="font-medium text-slate-500">Status:</span> <StatusBadge value={selectedEmp.status} /></div>
            <div><span className="font-medium text-slate-500">Hire Date:</span> {selectedEmp.hire_date}</div>
            <div><span className="font-medium text-slate-500">Hourly Rate:</span> ${selectedEmp.hourly_cost_rate}</div>
            <div>
              <span className="font-medium text-slate-500">Skills:</span>
              <div className="mt-1 flex flex-wrap gap-1">
                {selectedEmp.skills_json.map((s) => (
                  <span key={s} className="rounded bg-slate-100 px-2 py-0.5 text-xs">{s}</span>
                ))}
              </div>
            </div>
          </div>
        )}
      </RecordDrawer>
    </div>
  );
};
