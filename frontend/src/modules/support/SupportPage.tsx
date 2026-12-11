import React, { useEffect, useState } from "react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { SupportTicket } from "../../types/erp";
import { TicketDetailPanel } from "./TicketDetailPanel";

export const SupportPage: React.FC = () => {
  const [tickets, setTickets] = useState<SupportTicket[]>([]);
  const [stats, setStats] = useState<{ sla_compliance_percent: number; mean_time_to_resolve_minutes: number; open_tickets: number } | null>(null);

  const load = async () => {
    const [t, s] = await Promise.all([
      api.get<SupportTicket[]>("/support/tickets").catch(() => []),
      api.get<{ sla_compliance_percent: number; mean_time_to_resolve_minutes: number; open_tickets: number }>("/support/analytics").catch(() => null),
    ]);
    setTickets(t);
    setStats(s);
  };

  useEffect(() => {
    void load();
  }, []);

  const escalate = async (id: string) => {
    await api.post(`/support/tickets/${id}/escalate`);
    await load();
  };

  const resolve = async (id: string) => {
    await api.post(`/support/tickets/${id}/resolve?csat_score=5`);
    await load();
  };

  const cols: ColumnDef<SupportTicket>[] = [
    { key: "ticket_number", header: "Ticket #", sortable: true },
    { key: "subject", header: "Subject", sortable: true },
    { key: "priority", header: "Priority", render: (r) => <StatusBadge value={r.priority} /> },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
    { key: "escalation_level", header: "Escalation", align: "right" },
    {
      key: "actions",
      header: "Workflow",
      render: (r) =>
        r.status !== "RESOLVED" ? (
          <div className="flex gap-1.5">
            <button type="button" onClick={() => void escalate(r.id)} className="erp-btn-secondary py-0.5 text-xs">
              Escalate
            </button>
            <button type="button" onClick={() => void resolve(r.id)} className="erp-btn-primary py-0.5 text-xs">
              Resolve
            </button>
          </div>
        ) : (
          "Resolved"
        ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Customer Support & Service Desk"
        title="Tickets, SLA Policies & Escalations"
        subtitle="Monitor customer service requests, SLA breach compliance, and resolution time"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Open Tickets" value={stats?.open_tickets ?? 0} />
        <KpiMetric label="SLA Compliance" value={`${stats?.sla_compliance_percent ?? 100}%`} />
        <KpiMetric label="MTTR (Minutes)" value={stats?.mean_time_to_resolve_minutes ?? 0} />
      </div>
      <TicketDetailPanel onCreated={() => void load()} />
      <DataTable rows={tickets} columns={cols} getRowKey={(r) => r.id} searchFields={(r) => `${r.ticket_number} ${r.subject}`} filterKey={(r) => r.status} />
    </div>
  );
};
