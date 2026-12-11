import React, { useEffect, useState } from "react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { WorkOrder } from "../../types/erp";
import { MRPWorkOrderPanel } from "./MRPWorkOrderPanel";

interface BomItem {
  id: string;
  bom_code: string;
  finished_item_id: string;
  output_quantity: string;
  component_count: number;
}

export const ManufacturingPage: React.FC = () => {
  const [workOrders, setWorkOrders] = useState<WorkOrder[]>([]);
  const [boms, setBoms] = useState<BomItem[]>([]);

  const load = async () => {
    const [wo, b] = await Promise.all([
      api.get<WorkOrder[]>("/manufacturing/work-orders").catch(() => []),
      api.get<BomItem[]>("/manufacturing/boms").catch(() => []),
    ]);
    setWorkOrders(wo);
    setBoms(b);
  };

  useEffect(() => {
    void load();
  }, []);

  const releaseWo = async (id: string) => {
    const today = new Date().toISOString().slice(0, 10);
    await api.post(`/manufacturing/work-orders/${id}/release?issue_date=${today}`);
    await load();
  };

  const woCols: ColumnDef<WorkOrder>[] = [
    { key: "wo_number", header: "Work Order #", sortable: true },
    { key: "planned_quantity", header: "Planned Qty", align: "right" },
    { key: "produced_quantity", header: "Produced Qty", align: "right" },
    { key: "actual_material_cost", header: "Material Cost", align: "right" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
    {
      key: "action",
      header: "Action",
      render: (r) =>
        r.status === "PLANNED" ? (
          <button type="button" onClick={() => void releaseWo(r.id)} className="erp-btn-secondary py-0.5 text-xs">
            Release to Floor
          </button>
        ) : (
          "-"
        ),
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Manufacturing & Quality Control"
        title="BOMs, MRP & Production Execution"
        subtitle="Manage multi-level Bills of Materials, shop-floor work orders, WIP GL, and QC inspections"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Active BOMs" value={boms.length} />
        <KpiMetric label="In-Progress Work Orders" value={workOrders.filter((w) => w.status === "IN_PROGRESS").length} />
        <KpiMetric label="Completed Work Orders" value={workOrders.filter((w) => w.status === "COMPLETED").length} />
      </div>
      <MRPWorkOrderPanel boms={boms} />
      <DataTable rows={workOrders} columns={woCols} getRowKey={(r) => r.id} searchFields={(r) => r.wo_number} filterKey={(r) => r.status} />
    </div>
  );
};
