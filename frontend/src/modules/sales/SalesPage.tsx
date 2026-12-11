import React, { useEffect, useState } from "react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { SalesOrder } from "../../types/erp";
import { LeadConversionOrderPanel } from "./LeadConversionOrderPanel";

interface OpportunityItem {
  id: string;
  opportunity_number: string;
  title: string;
  stage: string;
  probability_percent: number;
  expected_value: string;
}

export const SalesPage: React.FC = () => {
  const [orders, setOrders] = useState<SalesOrder[]>([]);
  const [opps, setOpps] = useState<OpportunityItem[]>([]);
  const [analytics, setAnalytics] = useState<{ open_opportunities: number; weighted_pipeline_value: string; total_sales_orders_value: string } | null>(null);

  const load = async () => {
    const [so, op, an] = await Promise.all([
      api.get<SalesOrder[]>("/sales/orders").catch(() => []),
      api.get<OpportunityItem[]>("/sales/opportunities").catch(() => []),
      api.get<{ open_opportunities: number; weighted_pipeline_value: string; total_sales_orders_value: string }>("/sales/analytics").catch(() => null),
    ]);
    setOrders(so);
    setOpps(op);
    setAnalytics(an);
  };

  useEffect(() => {
    void load();
  }, []);

  const fulfillOrder = async (orderId: string) => {
    const today = new Date().toISOString().slice(0, 10);
    await api.post(`/sales/orders/${orderId}/fulfill?dispatch_date=${today}`);
    await load();
  };

  const soCols: ColumnDef<SalesOrder>[] = [
    { key: "order_number", header: "Order #", sortable: true },
    { key: "order_date", header: "Order Date", sortable: true },
    { key: "requested_delivery_date", header: "Delivery Due" },
    { key: "total_amount", header: "Total", align: "right" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
    {
      key: "action",
      header: "Fulfillment",
      render: (r) =>
        r.status === "CONFIRMED" ? (
          <button type="button" onClick={() => void fulfillOrder(r.id)} className="erp-btn-secondary py-0.5 text-xs">
            Ship &amp; Invoice
          </button>
        ) : (
          "Invoiced"
        ),
    },
  ];

  const oppCols: ColumnDef<OpportunityItem>[] = [
    { key: "opportunity_number", header: "Opp #", sortable: true },
    { key: "title", header: "Deal Title", sortable: true },
    { key: "stage", header: "Stage", render: (r) => <StatusBadge value={r.stage} /> },
    { key: "probability_percent", header: "Prob %", align: "right" },
    { key: "expected_value", header: "Expected Value", align: "right" },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Sales & Customer Relationship Management"
        title="Pipeline, Quotations & Order-to-Cash"
        subtitle="Manage customer credit limits, stock-reserved sales orders, deliveries, and AR invoicing"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Open Opportunities" value={analytics?.open_opportunities ?? 0} />
        <KpiMetric label="Weighted Pipeline" value={`$${analytics?.weighted_pipeline_value ?? "0.00"}`} />
        <KpiMetric label="Booked Sales Orders" value={`$${analytics?.total_sales_orders_value ?? "0.00"}`} />
      </div>

      <LeadConversionOrderPanel onUpdated={() => void load()} />

      <h2 className="text-sm font-semibold text-slate-800">Sales Orders</h2>
      <DataTable rows={orders} columns={soCols} getRowKey={(r) => r.id} searchFields={(r) => r.order_number} filterKey={(r) => r.status} />

      <h2 className="text-sm font-semibold text-slate-800">Sales Pipeline</h2>
      <DataTable rows={opps} columns={oppCols} getRowKey={(r) => r.id} searchFields={(r) => `${r.opportunity_number} ${r.title}`} filterKey={(r) => r.stage} />
    </div>
  );
};
