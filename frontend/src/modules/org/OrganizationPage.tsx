import React, { useEffect, useState } from "react";
import { Building2, Plus } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { Branch, Company } from "../../types/erp";
import { HierarchyTreePanel } from "./HierarchyTreePanel";

interface FiscalYearItem {
  id: string;
  code: string;
  name: string;
  start_date: string;
  end_date: string;
  is_closed: boolean;
  periods: Array<{ id: string; period_number: number; name: string; status: string; start_date: string; end_date: string }>;
}

export const OrganizationPage: React.FC = () => {
  const [companies, setCompanies] = useState<Company[]>([]);
  const [branches, setBranches] = useState<Branch[]>([]);
  const [fiscalYears, setFiscalYears] = useState<FiscalYearItem[]>([]);
  const [tab, setTab] = useState<"companies" | "branches" | "fiscal" | "hierarchy">("companies");
  const [showNewCompany, setShowNewCompany] = useState(false);
  const [form, setForm] = useState({ code: "", name: "", legal_name: "", base_currency: "USD", country_code: "US", city: "" });

  const load = async () => {
    const [c, b, f] = await Promise.all([
      api.get<Company[]>("/organizations/companies"),
      api.get<Branch[]>("/organizations/branches"),
      api.get<FiscalYearItem[]>("/organizations/fiscal-years"),
    ]);
    setCompanies(c);
    setBranches(b);
    setFiscalYears(f);
  };

  useEffect(() => {
    void load();
  }, []);

  const createCompany = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/organizations/companies", form);
    setShowNewCompany(false);
    setForm({ code: "", name: "", legal_name: "", base_currency: "USD", country_code: "US", city: "" });
    await load();
  };

  const togglePeriod = async (periodId: string, currentStatus: string) => {
    const next = currentStatus === "OPEN" ? "LOCKED" : "OPEN";
    await api.patch(`/organizations/accounting-periods/${periodId}/status?status_value=${next}`);
    await load();
  };

  const companyCols: ColumnDef<Company>[] = [
    { key: "code", header: "Code", sortable: true },
    { key: "name", header: "Company Name", sortable: true },
    { key: "legal_name", header: "Legal Entity" },
    { key: "base_currency", header: "Currency", sortable: true },
    { key: "country_code", header: "Country" },
    {
      key: "is_sample_data",
      header: "Origin",
      render: (r) => (r.is_sample_data ? <StatusBadge value="SAMPLE" label="Sample" /> : <StatusBadge value="ACTIVE" label="Live" />),
    },
  ];

  const branchCols: ColumnDef<Branch>[] = [
    { key: "code", header: "Code", sortable: true },
    { key: "name", header: "Branch Name", sortable: true },
    { key: "branch_type", header: "Type", render: (r) => <StatusBadge value={r.branch_type} /> },
    { key: "city", header: "City" },
    { key: "country_code", header: "Country" },
    { key: "is_headquarters", header: "HQ", render: (r) => (r.is_headquarters ? "Yes" : "No") },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Organization & Multi-Company"
        title="Corporate Structure & Fiscal Calendar"
        subtitle="Manage subsidiary legal entities, branches, currencies, and accounting period locks"
        actions={
          <button type="button" onClick={() => setShowNewCompany((v) => !v)} className="erp-btn-primary">
            <Plus className="h-4 w-4" /> Register Subsidiary
          </button>
        }
      />

      {showNewCompany && (
        <form onSubmit={createCompany} className="erp-card grid grid-cols-1 gap-3 p-4 md:grid-cols-3">
          <input required placeholder="Company Code (e.g. MEU)" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="erp-input uppercase" />
          <input required placeholder="Display Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="erp-input" />
          <input required placeholder="Legal Name" value={form.legal_name} onChange={(e) => setForm({ ...form, legal_name: e.target.value })} className="erp-input" />
          <input required placeholder="Currency (USD)" value={form.base_currency} onChange={(e) => setForm({ ...form, base_currency: e.target.value })} className="erp-input uppercase" />
          <input required placeholder="Country (US)" value={form.country_code} onChange={(e) => setForm({ ...form, country_code: e.target.value })} className="erp-input uppercase" />
          <div className="flex gap-2">
            <input placeholder="City" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} className="erp-input" />
            <button type="submit" className="erp-btn-primary shrink-0">Save</button>
          </div>
        </form>
      )}

      <div className="flex gap-2 border-b border-slate-200 pb-2 text-xs font-medium">
        {(["companies", "branches", "fiscal", "hierarchy"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`rounded px-3 py-1.5 capitalize ${tab === t ? "bg-enterprise-600 text-white" : "text-slate-600 hover:bg-slate-200"}`}
          >
            {t === "fiscal" ? "Fiscal Years & Period Locks" : t === "hierarchy" ? "Hierarchy & FX Converter" : t}
          </button>
        ))}
      </div>

      {tab === "hierarchy" && <HierarchyTreePanel />}

      {tab === "companies" && (
        <DataTable
          rows={companies}
          columns={companyCols}
          getRowKey={(r) => r.id}
          searchFields={(r) => `${r.code} ${r.name} ${r.legal_name}`}
        />
      )}

      {tab === "branches" && (
        <DataTable
          rows={branches}
          columns={branchCols}
          getRowKey={(r) => r.id}
          searchFields={(r) => `${r.code} ${r.name} ${r.city}`}
          filterKey={(r) => r.branch_type}
        />
      )}

      {tab === "fiscal" && (
        <div className="space-y-4">
          {fiscalYears.map((fy) => (
            <div key={fy.id} className="erp-card p-4">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Building2 className="h-4 w-4 text-enterprise-600" />
                  <span className="text-sm font-semibold">{fy.code} — {fy.name}</span>
                  <span className="text-xs text-slate-500">({fy.start_date} to {fy.end_date})</span>
                </div>
                <StatusBadge value={fy.is_closed ? "CLOSED" : "OPEN"} />
              </div>
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-4">
                {fy.periods.map((p) => (
                  <div key={p.id} className="flex items-center justify-between rounded border border-slate-200 px-2.5 py-2 text-xs">
                    <div>
                      <div className="font-medium text-slate-800">{p.name}</div>
                      <div className="text-[10px] text-slate-500">{p.start_date}</div>
                    </div>
                    <button
                      type="button"
                      onClick={() => void togglePeriod(p.id, p.status)}
                      className="rounded border border-slate-200 px-1.5 py-0.5 text-[10px] font-semibold hover:bg-slate-100"
                    >
                      {p.status}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
