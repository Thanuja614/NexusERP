import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, Building2, RefreshCw } from "lucide-react";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { useAuthStore } from "../../app/authStore";
import { api } from "../../services/apiClient";

interface BriefingData {
  executive_summary: string;
  financial_kpis: {
    revenue_90d: string;
    gross_profit_90d: string;
    net_income_90d: string;
    net_margin_percent: number;
  };
  branch_comparison: Array<{
    branch_code: string;
    branch_name: string;
    branch_type: string;
    headcount: number;
    warehouses: number;
  }>;
  anomalies_count: number;
  strategic_recommendations: string[];
}

export const ExecutiveDashboard: React.FC = () => {
  const { activeCompanyId, companies } = useAuthStore();
  const [briefing, setBriefing] = useState<BriefingData | null>(null);
  const [valuation, setValuation] = useState<{ total_inventory_value: string } | null>(null);
  const [salesStats, setSalesStats] = useState<{ weighted_pipeline_value: string; total_sales_orders_value: string } | null>(null);
  const [loading, setLoading] = useState(false);

  const activeCompany = companies.find((c) => c.id === activeCompanyId);

  const loadData = async () => {
    if (!activeCompanyId) return;
    setLoading(true);
    try {
      const [b, val, sal] = await Promise.all([
        api.get<BriefingData>(`/ai/executive-briefing?company_id=${activeCompanyId}`).catch(() => null),
        api.get<{ total_inventory_value: string }>("/inventory/reports/valuation").catch(() => null),
        api.get<{ weighted_pipeline_value: string; total_sales_orders_value: string }>("/sales/analytics").catch(() => null),
      ]);
      setBriefing(b);
      setValuation(val);
      setSalesStats(sal);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadData();
  }, [activeCompanyId]);

  const financialChart = briefing
    ? [
        { name: "Revenue (90d)", amount: Number(briefing.financial_kpis.revenue_90d) },
        { name: "Gross Profit", amount: Number(briefing.financial_kpis.gross_profit_90d) },
        { name: "Net Income", amount: Number(briefing.financial_kpis.net_income_90d) },
      ]
    : [];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Organization Command Center"
        title="Executive Operations & Financial Overview"
        subtitle={
          activeCompany
            ? `Consolidated metrics for ${activeCompany.name} (${activeCompany.base_currency})`
            : "Cross-domain enterprise telemetry"
        }
        actions={
          <div className="flex items-center gap-2">
            {activeCompany?.is_sample_data && <StatusBadge value="SAMPLE" label="Sample Enterprise Data" />}
            <button type="button" onClick={() => void loadData()} className="erp-btn-secondary">
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiMetric
          label="90-Day Revenue"
          value={briefing ? `$${briefing.financial_kpis.revenue_90d}` : "$0.00"}
          subtext={briefing ? `Net Margin: ${briefing.financial_kpis.net_margin_percent}%` : "Awaiting ledger postings"}
        />
        <KpiMetric
          label="Inventory Valuation"
          value={valuation ? `$${valuation.total_inventory_value}` : "$0.00"}
          subtext="Weighted average cost across warehouses"
        />
        <KpiMetric
          label="Weighted Sales Pipeline"
          value={salesStats ? `$${salesStats.weighted_pipeline_value}` : "$0.00"}
          subtext={`Orders booked: $${salesStats?.total_sales_orders_value ?? "0.00"}`}
        />
        <KpiMetric
          label="AI Anomaly Alerts"
          value={briefing?.anomalies_count ?? 0}
          subtext="Real-time financial & stock monitoring"
        />
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="erp-card p-4 lg:col-span-2">
          <h2 className="mb-3 text-sm font-semibold text-slate-800">90-Day Financial Performance</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={financialChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="amount" fill="#1a3e78" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="erp-card flex flex-col justify-between p-4">
          <div>
            <h2 className="text-sm font-semibold text-slate-800">Executive Decision Briefing</h2>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              {briefing?.executive_summary ?? "Select a company or post initial transactions to compute executive briefings."}
            </p>
            <h3 className="mt-4 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Strategic Recommendations
            </h3>
            <ul className="mt-2 space-y-2 text-xs text-slate-700">
              {(briefing?.strategic_recommendations ?? []).map((rec, i) => (
                <li key={i} className="flex items-start gap-2 rounded bg-slate-50 p-2">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>

      <div className="erp-card p-4">
        <h2 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
          <Building2 className="h-4 w-4 text-enterprise-600" />
          Branch Operational Footprint
        </h2>
        <div className="overflow-x-auto">
          <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
            <thead className="bg-slate-50 font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-3 py-2">Code</th>
                <th className="px-3 py-2">Branch Name</th>
                <th className="px-3 py-2">Type</th>
                <th className="px-3 py-2 text-right">Headcount</th>
                <th className="px-3 py-2 text-right">Warehouses</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(briefing?.branch_comparison ?? []).map((b) => (
                <tr key={b.branch_code}>
                  <td className="px-3 py-2 font-mono font-medium">{b.branch_code}</td>
                  <td className="px-3 py-2">{b.branch_name}</td>
                  <td className="px-3 py-2"><StatusBadge value={b.branch_type} /></td>
                  <td className="px-3 py-2 text-right">{b.headcount}</td>
                  <td className="px-3 py-2 text-right">{b.warehouses}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
