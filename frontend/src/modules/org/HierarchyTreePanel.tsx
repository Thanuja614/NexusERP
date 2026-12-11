import React, { useEffect, useState } from "react";
import { ArrowRightLeft, GitFork } from "lucide-react";
import { api, ApiError } from "../../services/apiClient";

interface HierarchyTree {
  organization: { id: string; code: string; name: string };
  companies: Array<{
    id: string;
    code: string;
    name: string;
    base_currency: string;
    branches: Array<{
      id: string;
      code: string;
      name: string;
      branch_type: string;
      departments: Array<{ id: string; code: string; name: string }>;
    }>;
  }>;
  business_units: Array<{ id: string; code: string; name: string; cost_center_code: string | null }>;
}

export const HierarchyTreePanel: React.FC = () => {
  const [tree, setTree] = useState<HierarchyTree | null>(null);
  const [fxAmount, setFxAmount] = useState("1000.00");
  const [fromCcy, setFromCcy] = useState("EUR");
  const [toCcy, setToCcy] = useState("USD");
  const [fxResult, setFxResult] = useState<string | null>(null);
  const [fxError, setFxError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      const data = await api.get<HierarchyTree>("/organizations/hierarchy").catch(() => null);
      setTree(data);
    })();
  }, []);

  const convertCurrency = async (e: React.FormEvent) => {
    e.preventDefault();
    setFxError(null);
    try {
      const res = await api.get<{ converted_amount: string; rate_used: string }>(
        `/organizations/currency-convert?amount=${fxAmount}&from_currency=${fromCcy}&to_currency=${toCcy}`
      );
      setFxResult(`${fxAmount} ${fromCcy} = ${res.converted_amount} ${toCcy} (Rate: ${res.rate_used})`);
    } catch (err) {
      setFxResult(null);
      setFxError(err instanceof ApiError ? err.detail : "No FX rate configured for pair.");
    }
  };

  return (
    <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
      <div className="erp-card p-4 lg:col-span-2">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
          <GitFork className="h-4 w-4 text-enterprise-600" /> Enterprise Hierarchy Tree
        </h3>
        {!tree ? (
          <p className="text-xs text-slate-500">Loading organization hierarchy...</p>
        ) : (
          <div className="space-y-3 text-xs">
            <div className="rounded bg-enterprise-50 px-3 py-2 font-semibold text-enterprise-900">
              {tree.organization.code} — {tree.organization.name}
            </div>
            {tree.companies.map((c) => (
              <div key={c.id} className="ml-4 border-l-2 border-slate-200 pl-3">
                <div className="font-semibold text-slate-800">
                  {c.code} — {c.name} ({c.base_currency})
                </div>
                <div className="mt-1.5 space-y-2">
                  {c.branches.map((b) => (
                    <div key={b.id} className="ml-4 rounded border border-slate-200 bg-slate-50 p-2">
                      <div className="font-medium text-slate-700">
                        {b.code} — {b.name} [{b.branch_type}]
                      </div>
                      {b.departments.length > 0 && (
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          {b.departments.map((d) => (
                            <span key={d.id} className="rounded bg-white px-2 py-0.5 text-[11px] border border-slate-200">
                              {d.code}: {d.name}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="erp-card p-4">
        <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
          <ArrowRightLeft className="h-4 w-4 text-enterprise-600" /> Multi-Currency FX Calculator
        </h3>
        <form onSubmit={convertCurrency} className="space-y-3">
          <input required type="number" step="0.01" value={fxAmount} onChange={(e) => setFxAmount(e.target.value)} className="erp-input" />
          <div className="grid grid-cols-2 gap-2">
            <input required maxLength={3} value={fromCcy} onChange={(e) => setFromCcy(e.target.value.toUpperCase())} className="erp-input uppercase" />
            <input required maxLength={3} value={toCcy} onChange={(e) => setToCcy(e.target.value.toUpperCase())} className="erp-input uppercase" />
          </div>
          <button type="submit" className="erp-btn-primary w-full">Convert</button>
        </form>
        {fxResult && <div className="mt-3 rounded bg-emerald-50 p-2.5 text-xs font-medium text-emerald-800">{fxResult}</div>}
        {fxError && <div className="mt-3 rounded bg-amber-50 p-2.5 text-xs text-amber-800">{fxError}</div>}
      </div>
    </div>
  );
};
