import React, { useEffect, useState } from "react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import { ProjectDetailPanel } from "./ProjectDetailPanel";

interface ProjectItem {
  id: string;
  project_code: string;
  name: string;
  start_date: string;
  end_date: string;
  budget_amount: string;
  contract_value: string;
  status: string;
}

export const ProjectsPage: React.FC = () => {
  const [projects, setProjects] = useState<ProjectItem[]>([]);

  const load = async () => {
    const data = await api.get<ProjectItem[]>("/projects").catch(() => []);
    setProjects(data);
  };

  useEffect(() => {
    void load();
  }, []);

  const cols: ColumnDef<ProjectItem>[] = [
    { key: "project_code", header: "Code", sortable: true },
    { key: "name", header: "Project Name", sortable: true },
    { key: "start_date", header: "Start" },
    { key: "end_date", header: "End" },
    { key: "budget_amount", header: "Budget", align: "right" },
    { key: "contract_value", header: "Contract Value", align: "right" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Project & Task Management"
        title="Enterprise Projects, Milestones & Profitability"
        subtitle="Track budgets, employee allocations, task progress, and project margins"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Total Projects" value={projects.length} />
        <KpiMetric label="Active Projects" value={projects.filter((p) => p.status === "ACTIVE").length} />
        <KpiMetric
          label="Total Contract Portfolio"
          value={`$${projects.reduce((acc, p) => acc + Number(p.contract_value), 0).toFixed(2)}`}
        />
      </div>
      <ProjectDetailPanel onCreated={() => void load()} />
      <DataTable rows={projects} columns={cols} getRowKey={(r) => r.id} searchFields={(r) => `${r.project_code} ${r.name}`} filterKey={(r) => r.status} />
    </div>
  );
};
