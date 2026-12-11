import React, { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import type { PurchaseOrder } from "../../types/erp";
import { RFQComparisonPanel } from "./RFQComparisonPanel";

interface VendorItem {
  id: string;
  vendor_code: string;
  name: string;
  currency: string;
  payment_terms_days: number;
  category: string;
  reliability_score: string;
}

export const ProcurementPage: React.FC = () => {
  const [vendors, setVendors] = useState<VendorItem[]>([]);
  const [orders, setOrders] = useState<PurchaseOrder[]>([]);
  const [reqs, setReqs] = useState<Array<{ id: string; req_number: string; source: string; status: string; required_by_date: string }>>([]);

  const load = async () => {
    const [v, po, pr] = await Promise.all([
      api.get<VendorItem[]>("/procurement/vendors").catch(() => []),
      api.get<PurchaseOrder[]>("/procurement/purchase-orders").catch(() => []),
      api.get<Array<{ id: string; req_number: string; source: string; status: string; required_by_date: string }>>("/procurement/requisitions").catch(() => []),
    ]);
    setVendors(v);
    setOrders(po);
    setReqs(pr);
  };

  useEffect(() => {
    void load();
  }, []);

  const triggerAutoReorder = async () => {
    await api.post("/procurement/requisitions/auto-reorder");
    await load();
  };

  const approvePo = async (poId: string) => {
    await api.post(`/procurement/purchase-orders/${poId}/approve`);
    await load();
  };

  const poCols: ColumnDef<PurchaseOrder>[] = [
    { key: "po_number", header: "PO #", sortable: true },
    { key: "order_date", header: "Order Date", sortable: true },
    { key: "expected_delivery_date", header: "Expected Delivery" },
    { key: "total_amount", header: "Total", align: "right" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
    {
      key: "action",
      header: "Approval",
      render: (r) =>
        r.status === "PENDING_APPROVAL" ? (
          <button type="button" onClick={() => void approvePo(r.id)} className="erp-btn-secondary py-0.5 text-xs">
            Approve PO
          </button>
        ) : (
          "-"
        ),
    },
  ];

  const vendorCols: ColumnDef<VendorItem>[] = [
    { key: "vendor_code", header: "Vendor Code", sortable: true },
    { key: "name", header: "Supplier Name", sortable: true },
    { key: "category", header: "Category" },
    { key: "payment_terms_days", header: "Terms (Days)", align: "right" },
    { key: "reliability_score", header: "Score", align: "right" },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Procurement & Vendor Management"
        title="Requisitions, Purchase Orders & Suppliers"
        subtitle="Manage Procure-to-Pay approvals, auto-reorder requisitions, and supplier scorecards"
        actions={
          <button type="button" onClick={() => void triggerAutoReorder()} className="erp-btn-secondary">
            <RefreshCw className="h-3.5 w-3.5" /> Scan Low Stock &rarr; Auto PR
          </button>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Approved Vendors" value={vendors.length} />
        <KpiMetric label="Purchase Requisitions" value={reqs.length} />
        <KpiMetric label="Purchase Orders" value={orders.length} />
      </div>

      <RFQComparisonPanel onVendorCreated={() => void load()} />

      <h2 className="text-sm font-semibold text-slate-800">Purchase Orders</h2>
      <DataTable rows={orders} columns={poCols} getRowKey={(r) => r.id} searchFields={(r) => r.po_number} filterKey={(r) => r.status} />

      <h2 className="text-sm font-semibold text-slate-800">Supplier Directory</h2>
      <DataTable rows={vendors} columns={vendorCols} getRowKey={(r) => r.id} searchFields={(r) => `${r.vendor_code} ${r.name}`} />
    </div>
  );
};
