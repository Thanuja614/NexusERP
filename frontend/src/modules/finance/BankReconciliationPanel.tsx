import React, { useEffect, useState } from "react";
import { useAuthStore } from "../../app/authStore";
import { api } from "../../services/apiClient";
import type { Account } from "../../types/erp";

interface BankAcct {
  id: string;
  account_code: string;
  bank_name: string;
  currency: string;
  current_balance: string;
}

export const BankReconciliationPanel: React.FC<{ accounts: Account[] }> = ({ accounts }) => {
  const { activeCompanyId } = useAuthStore();
  const [banks, setBanks] = useState<BankAcct[]>([]);
  const [form, setForm] = useState({ account_code: "", bank_name: "", account_number_masked: "****0000", opening_balance: "0.00" });

  const load = async () => {
    const b = await api.get<BankAcct[]>("/finance/bank-accounts").catch(() => []);
    setBanks(b);
  };

  useEffect(() => {
    void load();
  }, []);

  const createBank = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCompanyId) return;
    const cashGl = accounts.find((a) => a.code === "1000") ?? accounts[0];
    if (!cashGl) return;
    await api.post("/finance/bank-accounts", {
      company_id: activeCompanyId,
      ...form,
      gl_account_id: cashGl.id,
    });
    setForm({ account_code: "", bank_name: "", account_number_masked: "****0000", opening_balance: "0.00" });
    await load();
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
        {banks.map((b) => (
          <div key={b.id} className="erp-card p-4 text-xs">
            <div className="font-semibold text-slate-900">{b.bank_name}</div>
            <div className="text-slate-500">{b.account_code} • {b.currency}</div>
            <div className="mt-2 text-lg font-semibold text-slate-900">${b.current_balance}</div>
          </div>
        ))}
      </div>

      <form onSubmit={createBank} className="erp-card grid grid-cols-1 gap-3 p-4 md:grid-cols-5">
        <input required placeholder="Code (CHK-01)" value={form.account_code} onChange={(e) => setForm({ ...form, account_code: e.target.value })} className="erp-input uppercase" />
        <input required placeholder="Bank Name" value={form.bank_name} onChange={(e) => setForm({ ...form, bank_name: e.target.value })} className="erp-input" />
        <input required placeholder="Acct Masked" value={form.account_number_masked} onChange={(e) => setForm({ ...form, account_number_masked: e.target.value })} className="erp-input" />
        <input required type="number" step="0.01" placeholder="Opening Balance" value={form.opening_balance} onChange={(e) => setForm({ ...form, opening_balance: e.target.value })} className="erp-input" />
        <button type="submit" className="erp-btn-primary">Register Bank</button>
      </form>
    </div>
  );
};
