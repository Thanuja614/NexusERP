import React, { useEffect, useState } from "react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { UserProfile } from "../../types/erp";
import { RoleBuilderPanel } from "./RoleBuilderPanel";

interface RoleItem {
  id: string;
  code: string;
  name: string;
  description: string;
  permissions: string[];
}

interface AuditEntry {
  id: string;
  action: string;
  resource_type: string;
  severity: string;
  summary: string;
  occurred_at: string;
}

export const IAMPage: React.FC = () => {
  const [users, setUsers] = useState<UserProfile[]>([]);
  const [roles, setRoles] = useState<RoleItem[]>([]);
  const [audits, setAudits] = useState<AuditEntry[]>([]);
  const [tab, setTab] = useState<"users" | "roles" | "audit">("users");

  const loadIam = async () => {
    const [u, r, a] = await Promise.all([
      api.get<UserProfile[]>("/iam/users").catch(() => []),
      api.get<RoleItem[]>("/iam/roles").catch(() => []),
      api.get<AuditEntry[]>("/iam/audit-logs").catch(() => []),
    ]);
    setUsers(u);
    setRoles(r);
    setAudits(a);
  };

  useEffect(() => {
    void loadIam();
  }, []);

  const userCols: ColumnDef<UserProfile>[] = [
    { key: "username", header: "Username", sortable: true },
    { key: "full_name", header: "Full Name", sortable: true },
    { key: "email", header: "Email" },
    { key: "roles", header: "Roles", render: (r) => r.roles.join(", ") },
    { key: "is_active", header: "Status", render: (r) => <StatusBadge value={r.is_active ? "ACTIVE" : "DISABLED"} /> },
  ];

  const auditCols: ColumnDef<AuditEntry>[] = [
    { key: "occurred_at", header: "Timestamp", sortable: true },
    { key: "action", header: "Action", sortable: true },
    { key: "resource_type", header: "Resource" },
    { key: "severity", header: "Severity", render: (r) => <StatusBadge value={r.severity} /> },
    { key: "summary", header: "Summary" },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Identity & Access Management"
        title="Users, RBAC Roles & Security Audit Trails"
        subtitle="Enforce least-privilege permissions and monitor authentication & authorization logs"
      />

      <div className="flex gap-2 border-b border-slate-200 pb-2 text-xs font-medium">
        {(["users", "roles", "audit"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`rounded px-3 py-1.5 capitalize ${tab === t ? "bg-enterprise-600 text-white" : "text-slate-600 hover:bg-slate-200"}`}
          >
            {t === "audit" ? "Security Audit Trail" : t}
          </button>
        ))}
      </div>

      {tab === "users" && (
        <div className="space-y-4">
          <RoleBuilderPanel onCreated={() => void loadIam()} />
          <DataTable rows={users} columns={userCols} getRowKey={(r) => r.id} searchFields={(r) => `${r.username} ${r.full_name} ${r.email}`} />
        </div>
      )}

      {tab === "roles" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {roles.map((r) => (
            <div key={r.id} className="erp-card p-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900">{r.name}</h3>
                <span className="font-mono text-xs text-slate-500">{r.code}</span>
              </div>
              <p className="mt-1 text-xs text-slate-500">{r.description}</p>
              <div className="mt-3 flex flex-wrap gap-1">
                {r.permissions.slice(0, 12).map((p) => (
                  <span key={p} className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] text-slate-700">
                    {p}
                  </span>
                ))}
                {r.permissions.length > 12 && (
                  <span className="text-[10px] text-slate-500">+{r.permissions.length - 12} more</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {tab === "audit" && (
        <DataTable rows={audits} columns={auditCols} getRowKey={(r) => r.id} searchFields={(r) => `${r.action} ${r.summary}`} filterKey={(r) => r.severity} />
      )}
    </div>
  );
};
