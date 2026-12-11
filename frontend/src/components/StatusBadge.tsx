import React from "react";

const TONE_MAP: Record<string, string> = {
  ACTIVE: "bg-emerald-50 text-emerald-700 border-emerald-200",
  APPROVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  POSTED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  PAID: "bg-emerald-50 text-emerald-700 border-emerald-200",
  PASSED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  RECEIVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  COMPLETED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  RESOLVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  DELIVERED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  DELIVERED_INVOICED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  OPEN: "bg-blue-50 text-blue-700 border-blue-200",
  CONFIRMED: "bg-blue-50 text-blue-700 border-blue-200",
  IN_PROGRESS: "bg-blue-50 text-blue-700 border-blue-200",
  IN_TRANSIT: "bg-blue-50 text-blue-700 border-blue-200",
  ONBOARDING: "bg-amber-50 text-amber-700 border-amber-200",
  PENDING: "bg-amber-50 text-amber-700 border-amber-200",
  PENDING_APPROVAL: "bg-amber-50 text-amber-700 border-amber-200",
  DRAFT: "bg-slate-100 text-slate-700 border-slate-300",
  PARTIALLY_PAID: "bg-amber-50 text-amber-700 border-amber-200",
  ESCALATED: "bg-rose-50 text-rose-700 border-rose-200",
  FAILED: "bg-rose-50 text-rose-700 border-rose-200",
  REJECTED: "bg-rose-50 text-rose-700 border-rose-200",
  HIGH: "bg-rose-50 text-rose-700 border-rose-200",
  CRITICAL: "bg-rose-100 text-rose-800 border-rose-300",
  SAMPLE: "bg-indigo-50 text-indigo-700 border-indigo-200",
};

export const StatusBadge: React.FC<{ value: string; label?: string }> = ({ value, label }) => {
  const key = value?.toUpperCase() ?? "";
  const cls = TONE_MAP[key] ?? "bg-slate-100 text-slate-700 border-slate-200";
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${cls}`}>
      {label ?? value}
    </span>
  );
};
