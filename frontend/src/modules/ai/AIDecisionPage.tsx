import React, { useEffect, useState } from "react";
import { Bot, Search, ShieldAlert } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuthStore } from "../../app/authStore";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import { DemandForecastExplorer } from "./DemandForecastExplorer";

export const AIDecisionPage: React.FC = () => {
  const { activeCompanyId } = useAuthStore();
  const [query, setQuery] = useState("Summarize business performance across finance, sales, and inventory");
  const [biAnswer, setBiAnswer] = useState<{
    detected_intent: string;
    summary: string;
    recommendations: string[];
  } | null>(null);
  const [invOpt, setInvOpt] = useState<{
    sku_count: number;
    stockout_risk_count: number;
    slow_moving_count: number;
    overstocked_count: number;
  } | null>(null);
  const [predFin, setPredFin] = useState<{
    projected_cash_flow: Array<{ month_offset: number; projected_net_cash: number }>;
    financial_recommendations: string[];
  } | null>(null);
  const [vendorRisk, setVendorRisk] = useState<{
    vendors: Array<{ vendor_code: string; name: string; composite_reliability_score: number; risk_tier: string }>;
  } | null>(null);
  const [hrIntel, setHrIntel] = useState<{ fairness_guardrail_notice: string; total_employees_analyzed: number } | null>(null);
  const [anomalies, setAnomalies] = useState<Array<{ id: string; domain: string; severity: string; title: string; anomaly_score: string }>>([]);

  const loadAll = async () => {
    if (!activeCompanyId) return;
    const [opt, pf, vr, hr, an] = await Promise.all([
      api.get<{ sku_count: number; stockout_risk_count: number; slow_moving_count: number; overstocked_count: number }>("/ai/inventory-optimization").catch(() => null),
      api.get<{ projected_cash_flow: Array<{ month_offset: number; projected_net_cash: number }>; financial_recommendations: string[] }>(`/ai/predictive-finance?company_id=${activeCompanyId}`).catch(() => null),
      api.get<{ vendors: Array<{ vendor_code: string; name: string; composite_reliability_score: number; risk_tier: string }> }>("/ai/vendor-risk").catch(() => null),
      api.get<{ fairness_guardrail_notice: string; total_employees_analyzed: number }>("/ai/employee-intelligence").catch(() => null),
      api.get<Array<{ id: string; domain: string; severity: string; title: string; anomaly_score: string }>>("/ai/anomalies/alerts").catch(() => []),
    ]);
    setInvOpt(opt);
    setPredFin(pf);
    setVendorRisk(vr);
    setHrIntel(hr);
    setAnomalies(an);
  };

  useEffect(() => {
    void loadAll();
  }, [activeCompanyId]);

  const runQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeCompanyId) return;
    const res = await api.post<{ detected_intent: string; summary: string; recommendations: string[] }>(
      "/ai/bi-assistant/query",
      { company_id: activeCompanyId, query }
    );
    setBiAnswer(res);
  };

  const scanAnomalies = async () => {
    if (!activeCompanyId) return;
    await api.post(`/ai/anomalies/scan?company_id=${activeCompanyId}`);
    await loadAll();
  };

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Local AI & Predictive Analytics"
        title="Business Intelligence Assistant & Risk Models"
        subtitle="100% locally computed ML models (Scikit-learn, Pandas, NumPy) with RBAC-scoped organizational data"
        actions={
          <button type="button" onClick={() => void scanAnomalies()} className="erp-btn-secondary">
            <ShieldAlert className="h-4 w-4" /> Scan Anomalies Now
          </button>
        }
      />

      <div className="erp-card p-4">
        <h2 className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-800">
          <Bot className="h-4 w-4 text-enterprise-600" /> Natural-Language BI Assistant
        </h2>
        <form onSubmit={runQuery} className="flex gap-2">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-slate-400" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Ask about revenue, low stock SKUs, payroll, or vendor performance..."
              className="erp-input pl-8"
            />
          </div>
          <button type="submit" className="erp-btn-primary">Analyze</button>
        </form>
        {biAnswer && (
          <div className="mt-3 rounded border border-slate-200 bg-slate-50 p-3 text-xs">
            <div className="mb-1 flex items-center gap-2">
              <StatusBadge value="ACTIVE" label={`Intent: ${biAnswer.detected_intent}`} />
            </div>
            <p className="leading-relaxed text-slate-700">{biAnswer.summary}</p>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
        <KpiMetric label="SKUs Analyzed" value={invOpt?.sku_count ?? 0} />
        <KpiMetric label="Stockout Risks" value={invOpt?.stockout_risk_count ?? 0} />
        <KpiMetric label="Employees Benchmarked" value={hrIntel?.total_employees_analyzed ?? 0} />
        <KpiMetric label="Flagged Anomalies" value={anomalies.length} />
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="erp-card p-4">
          <h3 className="mb-3 text-sm font-semibold text-slate-800">Predictive Net Cash Flow Trajectory</h3>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={predFin?.projected_cash_flow ?? []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month_offset" tickFormatter={(v) => `M+${v}`} tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 12 }} />
                <Tooltip />
                <Line type="monotone" dataKey="projected_net_cash" stroke="#1a3e78" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="erp-card p-4">
          <h3 className="mb-2 text-sm font-semibold text-slate-800">Supplier Risk Matrix &amp; HR Policy Guardrail</h3>
          {hrIntel && (
            <div className="mb-3 rounded border border-blue-200 bg-blue-50 p-2.5 text-xs text-blue-900">
              {hrIntel.fairness_guardrail_notice}
            </div>
          )}
          <div className="space-y-2">
            {(vendorRisk?.vendors ?? []).slice(0, 5).map((v) => (
              <div key={v.vendor_code} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs">
                <div>
                  <span className="font-mono font-semibold">{v.vendor_code}</span> — {v.name}
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono">{v.composite_reliability_score}/100</span>
                  <StatusBadge value={v.risk_tier === "HIGH" ? "FAILED" : v.risk_tier === "MEDIUM" ? "PENDING" : "ACTIVE"} label={v.risk_tier} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <DemandForecastExplorer />

      <div className="erp-card p-4">
        <h3 className="mb-2 text-sm font-semibold text-slate-800">IsolationForest Anomaly Alerts</h3>
        {anomalies.length === 0 ? (
          <p className="text-xs text-slate-500">No active anomalies flagged. Click &ldquo;Scan Anomalies Now&rdquo; to evaluate recent ledger and stock transactions.</p>
        ) : (
          <div className="space-y-2">
            {anomalies.map((a) => (
              <div key={a.id} className="flex items-center justify-between rounded border border-slate-200 px-3 py-2 text-xs">
                <div>
                  <span className="font-semibold">{a.domain}:</span> {a.title}
                </div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-slate-500">Score {a.anomaly_score}</span>
                  <StatusBadge value={a.severity} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
