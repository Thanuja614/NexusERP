import React, { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useAuthStore } from "../../app/authStore";
import { api } from "../../services/apiClient";
import type { FinancialInvoice } from "../../types/erp";

interface AgingResp {
  invoice_type: string;
  buckets: Record<string, string>;
  total_open: string;
}

export const APARPaymentPanel: React.FC<{ invoices: FinancialInvoice[]; onUpdated: () => void }> = ({
  invoices,
  onUpdated,
}) => {
  const { activeCompanyId } = useAuthStore();
  const [arAging, setArAging] = useState<AgingResp | null>(null);
  const [payForm, setPayForm] = useState({
    payment_number: `PAY-${Date.now().toString().slice(-5)}`,
    direction: "INCOMING",
    invoice_id: "",
    amount: "100.00",
    payment_date: new Date().toISOString().slice(0, 10),
  });

  useEffect(() => {
    if (!activeCompanyId) return;
    void (async () => {
      const ag = await api
        .get<AgingResp>(`/finance/aging?company_id=${activeCompanyId}&invoice_type=RECEIVABLE`)
        .catch(() => null);
      setArAging(ag);
    })();
  }, [activeCompanyId, invoices.length]);

  const recordPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCompanyId) return;
    await api.post("/finance/payments", {
      company_id: activeCompanyId,
      payment_number: payForm.payment_number,
      direction: payForm.direction,
      invoice_id: payForm.invoice_id || null,
      payment_date: payForm.payment_date,
      amount: payForm.amount,
    });
    setPayForm({ ...payForm, payment_number: `PAY-${Date.now().toString().slice(-5)}` });
    onUpdated();
  };

  const chartData = arAging
    ? Object.entries(arAging.buckets).map(([bucket, val]) => ({ bucket, amount: Number(val) }))
    : [];

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
      <div className="erp-card p-4">
        <h3 className="mb-2 text-sm font-semibold text-slate-800">
          AR Aging Exposure (Open: ${arAging?.total_open ?? "0.00"})
        </h3>
        <div className="h-52">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="bucket" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="amount" fill="#2454a1" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <form onSubmit={recordPayment} className="erp-card space-y-3 p-4">
        <h3 className="text-sm font-semibold text-slate-800">Record Payment / Receipt</h3>
        <div className="grid grid-cols-2 gap-2">
          <input required value={payForm.payment_number} onChange={(e) => setPayForm({ ...payForm, payment_number: e.target.value })} className="erp-input uppercase" />
          <select value={payForm.direction} onChange={(e) => setPayForm({ ...payForm, direction: e.target.value })} className="erp-input">
            <option value="INCOMING">INCOMING (AR)</option>
            <option value="OUTGOING">OUTGOING (AP)</option>
          </select>
        </div>
        <select value={payForm.invoice_id} onChange={(e) => setPayForm({ ...payForm, invoice_id: e.target.value })} className="erp-input">
          <option value="">Unallocated / Select Open Invoice...</option>
          {invoices
            .filter((i) => i.status !== "PAID")
            .map((i) => (
              <option key={i.id} value={i.id}>
                {i.invoice_number} — {i.counterparty_name} (${i.total_amount})
              </option>
            ))}
        </select>
        <div className="grid grid-cols-2 gap-2">
          <input required type="number" step="0.01" value={payForm.amount} onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })} className="erp-input" />
          <input required type="date" value={payForm.payment_date} onChange={(e) => setPayForm({ ...payForm, payment_date: e.target.value })} className="erp-input" />
        </div>
        <button type="submit" className="erp-btn-primary w-full">Post Payment to GL</button>
      </form>
    </div>
  );
};
