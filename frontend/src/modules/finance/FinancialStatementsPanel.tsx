import React, { useEffect, useState } from "react";
import { useAuthStore } from "../../app/authStore";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";

export const FinancialStatementsPanel: React.FC = () => {
  const { activeCompanyId } = useAuthStore();
  const [pnl, setPnl] = useState<{ total_revenue: string; total_cogs: string; gross_profit: string; operating_expenses: string; net_income: string } | null>(null);
  const [bs, setBs] = useState<{ total_assets: string; total_liabilities: string; total_equity_including_net_income: string; accounting_equation_balanced: boolean } | null>(null);
  const [cf, setCf] = useState<{ operating_cash_flow: string; investing_cash_flow: string; financing_cash_flow: string; net_cash_change: string } | null>(null);

  useEffect(() => {
    if (!activeCompanyId) return;
    const today = new Date().toISOString().slice(0, 10);
    const start = `${today.slice(0, 4)}-01-01`;
    void (async () => {
      const [p, b, c] = await Promise.all([
        api.get<typeof pnl>(`/finance/reports/profit-and-loss?company_id=${activeCompanyId}&start_date=${start}&end_date=${today}`).catch(() => null),
        api.get<typeof bs>(`/finance/reports/balance-sheet?company_id=${activeCompanyId}&as_of_date=${today}`).catch(() => null),
        api.get<typeof cf>(`/finance/reports/cash-flow?company_id=${activeCompanyId}&start_date=${start}&end_date=${today}`).catch(() => null),
      ]);
      setPnl(p);
      setBs(b);
      setCf(c);
    })();
  }, [activeCompanyId]);

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
      <div className="erp-card space-y-2 p-4 text-xs">
        <h3 className="text-sm font-semibold text-slate-900">Profit &amp; Loss (YTD)</h3>
        <div className="flex justify-between"><span>Revenue</span><span className="font-mono">${pnl?.total_revenue ?? "0.00"}</span></div>
        <div className="flex justify-between"><span>COGS</span><span className="font-mono">${pnl?.total_cogs ?? "0.00"}</span></div>
        <div className="flex justify-between font-medium"><span>Gross Profit</span><span className="font-mono">${pnl?.gross_profit ?? "0.00"}</span></div>
        <div className="flex justify-between"><span>OpEx</span><span className="font-mono">${pnl?.operating_expenses ?? "0.00"}</span></div>
        <div className="flex justify-between border-t border-slate-200 pt-1.5 font-semibold"><span>Net Income</span><span className="font-mono">${pnl?.net_income ?? "0.00"}</span></div>
      </div>

      <div className="erp-card space-y-2 p-4 text-xs">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">Balance Sheet</h3>
          {bs && <StatusBadge value={bs.accounting_equation_balanced ? "ACTIVE" : "FAILED"} label={bs.accounting_equation_balanced ? "Balanced" : "Imbalanced"} />}
        </div>
        <div className="flex justify-between"><span>Total Assets</span><span className="font-mono">${bs?.total_assets ?? "0.00"}</span></div>
        <div className="flex justify-between"><span>Total Liabilities</span><span className="font-mono">${bs?.total_liabilities ?? "0.00"}</span></div>
        <div className="flex justify-between border-t border-slate-200 pt-1.5 font-semibold"><span>Equity + Net Income</span><span className="font-mono">${bs?.total_equity_including_net_income ?? "0.00"}</span></div>
      </div>

      <div className="erp-card space-y-2 p-4 text-xs">
        <h3 className="text-sm font-semibold text-slate-900">Cash Flow Statement</h3>
        <div className="flex justify-between"><span>Operating</span><span className="font-mono">${cf?.operating_cash_flow ?? "0.00"}</span></div>
        <div className="flex justify-between"><span>Investing</span><span className="font-mono">${cf?.investing_cash_flow ?? "0.00"}</span></div>
        <div className="flex justify-between"><span>Financing</span><span className="font-mono">${cf?.financing_cash_flow ?? "0.00"}</span></div>
        <div className="flex justify-between border-t border-slate-200 pt-1.5 font-semibold"><span>Net Cash Change</span><span className="font-mono">${cf?.net_cash_change ?? "0.00"}</span></div>
      </div>
    </div>
  );
};
