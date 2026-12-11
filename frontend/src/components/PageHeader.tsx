import React from "react";

interface PageHeaderProps {
  title: string;
  moduleTag: string;
  subtitle?: string;
  actions?: React.ReactNode;
}

export const PageHeader: React.FC<PageHeaderProps> = ({
  title,
  moduleTag,
  subtitle,
  actions,
}) => (
  <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3.5">
    <div>
      <div className="text-[11px] font-semibold uppercase tracking-wider text-enterprise-600">
        {moduleTag}
      </div>
      <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
      {subtitle && <p className="mt-0.5 text-sm text-slate-500">{subtitle}</p>}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
  </div>
);

export const KpiMetric: React.FC<{
  label: string;
  value: string | number;
  subtext?: string;
}> = ({ label, value, subtext }) => (
  <div className="erp-card px-4 py-3">
    <div className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</div>
    <div className="mt-1 text-xl font-semibold text-slate-900 tabular-nums">{value}</div>
    {subtext && <div className="mt-0.5 text-xs text-slate-500">{subtext}</div>}
  </div>
);
