import React, { useEffect, useState } from "react";
import { GitBranch } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { WorkflowDefinition } from "../../types/erp";
import { WorkflowDesignerPanel } from "./WorkflowDesignerPanel";

interface PendingTask {
  id: string;
  instance_id: string;
  step_order: number;
  step_name: string;
  assigned_role: string;
  status: string;
}

export const WorkflowPage: React.FC = () => {
  const [defs, setDefs] = useState<WorkflowDefinition[]>([]);
  const [tasks, setTasks] = useState<PendingTask[]>([]);

  const load = async () => {
    const [d, t] = await Promise.all([
      api.get<WorkflowDefinition[]>("/workflows/definitions").catch(() => []),
      api.get<PendingTask[]>("/workflows/tasks/pending").catch(() => []),
    ]);
    setDefs(d);
    setTasks(t);
  };

  useEffect(() => {
    void load();
  }, []);

  const actTask = async (taskId: string, approve: boolean) => {
    await api.post(`/workflows/tasks/${taskId}/act?approve=${approve}`);
    await load();
  };

  const taskCols: ColumnDef<PendingTask>[] = [
    { key: "step_name", header: "Approval Step", sortable: true },
    { key: "step_order", header: "Level", align: "right" },
    { key: "assigned_role", header: "Assigned Role" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
    {
      key: "action",
      header: "Decision",
      render: (r) => (
        <div className="flex gap-1.5">
          <button type="button" onClick={() => void actTask(r.id, true)} className="rounded bg-emerald-600 px-2 py-0.5 text-xs text-white">
            Approve
          </button>
          <button type="button" onClick={() => void actTask(r.id, false)} className="rounded bg-rose-600 px-2 py-0.5 text-xs text-white">
            Reject
          </button>
        </div>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Workflow Automation Engine"
        title="Approval Pipelines & Business Rules"
        subtitle="Configure multi-level conditional approvals, event triggers, and SLA escalation chains"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Configured Workflows" value={defs.length} />
        <KpiMetric label="Pending Approvals" value={tasks.length} />
        <KpiMetric label="Active Rules" value={defs.filter((d) => d.is_active).length} />
      </div>

      <WorkflowDesignerPanel onCreated={() => void load()} />

      <h2 className="text-sm font-semibold text-slate-800">My Approval Inbox</h2>
      <DataTable rows={tasks} columns={taskCols} getRowKey={(r) => r.id} />

      <h2 className="text-sm font-semibold text-slate-800">Workflow Definitions &amp; Visual Steps</h2>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        {defs.map((d) => (
          <div key={d.id} className="erp-card p-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 font-semibold text-sm text-slate-800">
                <GitBranch className="h-4 w-4 text-enterprise-600" />
                {d.name}
              </div>
              <StatusBadge value={d.is_active ? "ACTIVE" : "INACTIVE"} />
            </div>
            <div className="mt-1 text-xs text-slate-500">
              {d.module} • Trigger: <span className="font-mono">{d.trigger_event}</span> ({d.trigger_type})
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-2 text-xs">
              {d.steps_json.map((s, idx) => (
                <React.Fragment key={s.step_order}>
                  <div className="rounded border border-slate-200 bg-slate-50 px-2.5 py-1">
                    <div className="font-medium text-slate-800">{s.step_name}</div>
                    <div className="text-[10px] text-slate-500">{s.assigned_role}</div>
                  </div>
                  {idx < d.steps_json.length - 1 && <span className="text-slate-400">&rarr;</span>}
                </React.Fragment>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
