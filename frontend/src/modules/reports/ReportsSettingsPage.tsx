import React, { useEffect, useState } from "react";
import { Download, HardDrive } from "lucide-react";
import { useAuthStore } from "../../app/authStore";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";

export const ReportsPage: React.FC = () => {
  const [dataset, setDataset] = useState("CUSTOMERS");
  const [reportRows, setReportRows] = useState<Array<Record<string, unknown>>>([]);
  const [backups, setBackups] = useState<Array<{ id: string; snapshot_code: string; sha256: string; record_count: number; status: string }>>([]);

  const loadBackups = async () => {
    const b = await api.get<Array<{ id: string; snapshot_code: string; sha256: string; record_count: number; status: string }>>("/enterprise/backups/snapshots").catch(() => []);
    setBackups(b);
  };

  useEffect(() => {
    void loadBackups();
  }, []);

  const runReport = async () => {
    const res = await api.get<{ rows: Array<Record<string, unknown>> }>(`/enterprise/reports/run?dataset=${dataset}&export_format=JSON`);
    setReportRows(res.rows);
  };

  const downloadCsv = async () => {
    const res = await api.get<{ csv_content: string }>(`/enterprise/reports/run?dataset=${dataset}&export_format=CSV`);
    const blob = new Blob([res.csv_content], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `nexuserp_${dataset.toLowerCase()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const createBackup = async () => {
    const code = `SNAP-${new Date().toISOString().replace(/[-:T.Z]/g, "").slice(0, 12)}`;
    await api.post(`/enterprise/backups/snapshot?snapshot_code=${code}`);
    await loadBackups();
  };

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Enterprise Data & Continuity"
        title="Report Designer, Export Center & Backups"
        subtitle="Build cross-module extracts, export CSV reports, and verify checksummed tenant backups"
        actions={
          <button type="button" onClick={() => void createBackup()} className="erp-btn-secondary">
            <HardDrive className="h-4 w-4" /> Create Backup Snapshot
          </button>
        }
      />

      <div className="erp-card p-4">
        <h2 className="mb-3 text-sm font-semibold text-slate-800">Dynamic Dataset Explorer</h2>
        <div className="flex flex-wrap items-center gap-2">
          <select value={dataset} onChange={(e) => setDataset(e.target.value)} className="erp-input max-w-xs">
            <option value="CUSTOMERS">Customers</option>
            <option value="EMPLOYEES">Employees</option>
            <option value="INVOICES">Financial Invoices</option>
            <option value="ITEMS">Inventory SKUs</option>
          </select>
          <button type="button" onClick={() => void runReport()} className="erp-btn-primary">Run Query</button>
          <button type="button" onClick={() => void downloadCsv()} className="erp-btn-secondary">
            <Download className="h-4 w-4" /> Export CSV
          </button>
        </div>
        {reportRows.length > 0 && (
          <pre className="mt-3 max-h-60 overflow-auto rounded bg-slate-900 p-3 text-xs text-slate-100">
            {JSON.stringify(reportRows, null, 2)}
          </pre>
        )}
      </div>

      <div className="erp-card p-4">
        <h2 className="mb-3 text-sm font-semibold text-slate-800">Verified Backup Snapshots</h2>
        <div className="space-y-2 text-xs">
          {backups.map((b) => (
            <div key={b.id} className="flex flex-wrap items-center justify-between gap-2 rounded border border-slate-200 px-3 py-2">
              <div>
                <span className="font-mono font-semibold">{b.snapshot_code}</span> • {b.record_count} records
              </div>
              <div className="flex items-center gap-2">
                <span className="font-mono text-[10px] text-slate-500">SHA256: {b.sha256.slice(0, 16)}...</span>
                <StatusBadge value={b.status} />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export const SettingsPage: React.FC = () => {
  const { user, roles, organizationCode } = useAuthStore();
  const [curPw, setCurPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/iam/auth/change-password", { current_password: curPw, new_password: newPw });
    setCurPw("");
    setNewPw("");
    setMsg("Password updated successfully.");
  };

  return (
    <div className="space-y-5">
      <PageHeader moduleTag="Account" title="User Profile & Security Settings" />
      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        <div className="erp-card space-y-2 p-4 text-sm">
          <h2 className="font-semibold text-slate-900">Identity Summary</h2>
          <div><span className="text-slate-500">Organization:</span> {organizationCode}</div>
          <div><span className="text-slate-500">Full Name:</span> {user?.full_name}</div>
          <div><span className="text-slate-500">Username:</span> {user?.username}</div>
          <div><span className="text-slate-500">Email:</span> {user?.email}</div>
          <div><span className="text-slate-500">Assigned Roles:</span> {roles.join(", ")}</div>
        </div>

        <form onSubmit={changePassword} className="erp-card space-y-3 p-4">
          <h2 className="text-sm font-semibold text-slate-900">Rotate Password</h2>
          {msg && <div className="rounded bg-emerald-50 px-3 py-2 text-xs text-emerald-700">{msg}</div>}
          <input required type="password" placeholder="Current password" value={curPw} onChange={(e) => setCurPw(e.target.value)} className="erp-input" />
          <input required type="password" placeholder="New password (min 8 chars, mixed case + digit)" value={newPw} onChange={(e) => setNewPw(e.target.value)} className="erp-input" />
          <button type="submit" className="erp-btn-primary">Update Password</button>
        </form>
      </div>
    </div>
  );
};
