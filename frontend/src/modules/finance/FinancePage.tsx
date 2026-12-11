import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { useAuthStore } from "../../app/authStore";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api, ApiError } from "../../services/apiClient";
import type { Account, FinancialInvoice, JournalEntry } from "../../types/erp";
import { APARPaymentPanel } from "./APARPaymentPanel";
import { BankReconciliationPanel } from "./BankReconciliationPanel";
import { FinancialStatementsPanel } from "./FinancialStatementsPanel";

interface TrialBalanceResp {
  total_debits: string;
  total_credits: string;
  is_balanced: boolean;
  accounts: Array<{ code: string; name: string; account_type: string; debit: string; credit: string; net_balance: string }>;
}

export const FinancePage: React.FC = () => {
  const { activeCompanyId } = useAuthStore();
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [journals, setJournals] = useState<JournalEntry[]>([]);
  const [invoices, setInvoices] = useState<FinancialInvoice[]>([]);
  const [tb, setTb] = useState<TrialBalanceResp | null>(null);
  const [tab, setTab] = useState<"coa" | "journals" | "invoices" | "bank" | "statements">("coa");
  const [showNewJe, setShowNewJe] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [jeForm, setJeForm] = useState({
    entry_number: "",
    posting_date: new Date().toISOString().slice(0, 10),
    description: "",
    debit_account_id: "",
    credit_account_id: "",
    amount: "1000.00",
  });

  const load = async () => {
    if (!activeCompanyId) return;
    const [a, j, inv, trial] = await Promise.all([
      api.get<Account[]>(`/finance/accounts?company_id=${activeCompanyId}`).catch(() => []),
      api.get<JournalEntry[]>(`/finance/journals?company_id=${activeCompanyId}`).catch(() => []),
      api.get<FinancialInvoice[]>("/finance/invoices").catch(() => []),
      api.get<TrialBalanceResp>(`/finance/reports/trial-balance?company_id=${activeCompanyId}`).catch(() => null),
    ]);
    setAccounts(a);
    setJournals(j);
    setInvoices(inv);
    setTb(trial);
  };

  useEffect(() => {
    void load();
  }, [activeCompanyId]);

  const seedCoa = async () => {
    if (!activeCompanyId) return;
    await api.post(`/finance/accounts/seed-standard?company_id=${activeCompanyId}`);
    await load();
  };

  const createJournal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCompanyId) return;
    setErrorMsg(null);
    try {
      await api.post("/finance/journals", {
        company_id: activeCompanyId,
        entry_number: jeForm.entry_number,
        posting_date: jeForm.posting_date,
        description: jeForm.description,
        auto_post: true,
        lines: [
          { account_id: jeForm.debit_account_id, description: jeForm.description, debit: jeForm.amount },
          { account_id: jeForm.credit_account_id, description: jeForm.description, credit: jeForm.amount },
        ],
      });
      setShowNewJe(false);
      await load();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Failed to post journal entry.");
    }
  };

  const coaCols: ColumnDef<Account>[] = [
    { key: "code", header: "Code", sortable: true },
    { key: "name", header: "Account Name", sortable: true },
    { key: "account_type", header: "Type", render: (r) => <StatusBadge value={r.account_type} /> },
    { key: "sub_type", header: "Sub-Type" },
    { key: "normal_balance", header: "Normal Balance" },
    { key: "currency", header: "CCY" },
  ];

  const jeCols: ColumnDef<JournalEntry>[] = [
    { key: "entry_number", header: "Entry #", sortable: true },
    { key: "posting_date", header: "Date", sortable: true },
    { key: "source_module", header: "Source" },
    { key: "description", header: "Description" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
  ];

  const invCols: ColumnDef<FinancialInvoice>[] = [
    { key: "invoice_number", header: "Invoice #", sortable: true },
    { key: "invoice_type", header: "Type", render: (r) => <StatusBadge value={r.invoice_type} /> },
    { key: "counterparty_name", header: "Counterparty", sortable: true },
    { key: "due_date", header: "Due Date", sortable: true },
    { key: "total_amount", header: "Total", align: "right" },
    { key: "paid_amount", header: "Paid", align: "right" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Finance & General Ledger"
        title="Accounting, AP/AR & Financial Statements"
        subtitle="Double-entry ledger enforcement, subledger invoicing, and trial balance verification"
        actions={
          <div className="flex gap-2">
            {accounts.length === 0 && (
              <button type="button" onClick={() => void seedCoa()} className="erp-btn-secondary">
                Provision Standard CoA
              </button>
            )}
            <button type="button" onClick={() => setShowNewJe((v) => !v)} className="erp-btn-primary">
              <Plus className="h-4 w-4" /> New Journal Entry
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiMetric label="GL Accounts" value={accounts.length} />
        <KpiMetric label="Posted Journals" value={journals.filter((j) => j.status === "POSTED").length} />
        <KpiMetric label="Trial Balance Debits" value={`$${tb?.total_debits ?? "0.00"}`} />
        <KpiMetric label="Ledger Balanced" value={tb ? (tb.is_balanced ? "YES" : "NO") : "N/A"} />
      </div>

      {errorMsg && <div className="rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{errorMsg}</div>}

      {showNewJe && (
        <form onSubmit={createJournal} className="erp-card grid grid-cols-1 gap-3 p-4 md:grid-cols-3">
          <input required placeholder="Entry # (JE-101)" value={jeForm.entry_number} onChange={(e) => setJeForm({ ...jeForm, entry_number: e.target.value })} className="erp-input uppercase" />
          <input required type="date" value={jeForm.posting_date} onChange={(e) => setJeForm({ ...jeForm, posting_date: e.target.value })} className="erp-input" />
          <input required placeholder="Description" value={jeForm.description} onChange={(e) => setJeForm({ ...jeForm, description: e.target.value })} className="erp-input" />
          <select required value={jeForm.debit_account_id} onChange={(e) => setJeForm({ ...jeForm, debit_account_id: e.target.value })} className="erp-input">
            <option value="">Select Debit Account...</option>
            {accounts.map((a) => <option key={a.id} value={a.id}>{a.code} - {a.name}</option>)}
          </select>
          <select required value={jeForm.credit_account_id} onChange={(e) => setJeForm({ ...jeForm, credit_account_id: e.target.value })} className="erp-input">
            <option value="">Select Credit Account...</option>
            {accounts.map((a) => <option key={a.id} value={a.id}>{a.code} - {a.name}</option>)}
          </select>
          <div className="flex gap-2">
            <input required type="number" step="0.01" value={jeForm.amount} onChange={(e) => setJeForm({ ...jeForm, amount: e.target.value })} className="erp-input" />
            <button type="submit" className="erp-btn-primary shrink-0">Post</button>
          </div>
        </form>
      )}

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2 text-xs font-medium">
        {(["coa", "journals", "invoices", "bank", "statements"] as const).map((t) => (
          <button
            key={t}
            type="button"
            onClick={() => setTab(t)}
            className={`rounded px-3 py-1.5 capitalize ${tab === t ? "bg-enterprise-600 text-white" : "text-slate-600 hover:bg-slate-200"}`}
          >
            {t === "coa" ? "Chart of Accounts" : t === "invoices" ? "AP / AR & Payments" : t === "bank" ? "Banking & Rec" : t === "statements" ? "Financial Statements" : "General Ledger Journals"}
          </button>
        ))}
      </div>

      {tab === "coa" && (
        <DataTable rows={accounts} columns={coaCols} getRowKey={(r) => r.id} searchFields={(r) => `${r.code} ${r.name}`} filterKey={(r) => r.account_type} />
      )}
      {tab === "journals" && (
        <DataTable rows={journals} columns={jeCols} getRowKey={(r) => r.id} searchFields={(r) => `${r.entry_number} ${r.description}`} filterKey={(r) => r.status} />
      )}
      {tab === "invoices" && (
        <div className="space-y-4">
          <APARPaymentPanel invoices={invoices} onUpdated={() => void load()} />
          <DataTable rows={invoices} columns={invCols} getRowKey={(r) => r.id} searchFields={(r) => `${r.invoice_number} ${r.counterparty_name}`} filterKey={(r) => r.status} />
        </div>
      )}
      {tab === "bank" && <BankReconciliationPanel accounts={accounts} />}
      {tab === "statements" && tb && (
        <div className="space-y-4">
          <FinancialStatementsPanel />
          <div className="erp-card overflow-x-auto p-4">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-3 py-2">Code</th>
                <th className="px-3 py-2">Account</th>
                <th className="px-3 py-2">Type</th>
                <th className="px-3 py-2 text-right">Debit</th>
                <th className="px-3 py-2 text-right">Credit</th>
                <th className="px-3 py-2 text-right">Net Balance</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {tb.accounts.map((a) => (
                <tr key={a.code}>
                  <td className="px-3 py-2 font-mono">{a.code}</td>
                  <td className="px-3 py-2">{a.name}</td>
                  <td className="px-3 py-2">{a.account_type}</td>
                  <td className="px-3 py-2 text-right font-mono">{a.debit}</td>
                  <td className="px-3 py-2 text-right font-mono">{a.credit}</td>
                  <td className="px-3 py-2 text-right font-mono font-semibold">{a.net_balance}</td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>
      )}
    </div>
  );
};
