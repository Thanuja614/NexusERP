import React, { useEffect, useState } from "react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import { AssetsMaintenancePanel } from "./AssetsMaintenancePanel";
import { KnowledgeCommsPanel } from "./KnowledgeCommsPanel";

interface AssetItem {
  id: string;
  asset_code: string;
  name: string;
  category: string;
  purchase_cost: string;
  net_book_value: string;
  status: string;
}

interface ShipmentItem {
  id: string;
  tracking_number: string;
  carrier_name: string;
  status: string;
}

interface RiskItem {
  id: string;
  record_code: string;
  record_domain: string;
  title: string;
  severity: string;
  risk_score: number;
  status: string;
}

export const EnterprisePage: React.FC = () => {
  const [assets, setAssets] = useState<AssetItem[]>([]);
  const [shipments, setShipments] = useState<ShipmentItem[]>([]);
  const [risks, setRisks] = useState<RiskItem[]>([]);

  const loadEnterprise = async () => {
    const [a, s, r] = await Promise.all([
      api.get<AssetItem[]>("/enterprise/assets").catch(() => []),
      api.get<ShipmentItem[]>("/enterprise/logistics/shipments").catch(() => []),
      api.get<RiskItem[]>("/enterprise/compliance-risk").catch(() => []),
    ]);
    setAssets(a);
    setShipments(s);
    setRisks(r);
  };

  useEffect(() => {
    void loadEnterprise();
  }, []);

  const assetCols: ColumnDef<AssetItem>[] = [
    { key: "asset_code", header: "Asset Code", sortable: true },
    { key: "name", header: "Equipment Name", sortable: true },
    { key: "category", header: "Category" },
    { key: "purchase_cost", header: "Cost", align: "right" },
    { key: "net_book_value", header: "Net Book Value", align: "right" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
  ];

  const riskCols: ColumnDef<RiskItem>[] = [
    { key: "record_code", header: "Code", sortable: true },
    { key: "record_domain", header: "Domain", render: (r) => <StatusBadge value={r.record_domain} /> },
    { key: "title", header: "Control / Finding / Risk" },
    { key: "severity", header: "Severity", render: (r) => <StatusBadge value={r.severity} /> },
    { key: "risk_score", header: "Score", align: "right" },
    { key: "status", header: "Status", render: (r) => <StatusBadge value={r.status} /> },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Enterprise Suite"
        title="Assets, Fleet, Logistics, Compliance & Risk"
        subtitle="Manage fixed asset depreciation, shipment tracking, compliance controls, and QMS CAPA"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Registered Assets" value={assets.length} />
        <KpiMetric label="Tracked Shipments" value={shipments.length} />
        <KpiMetric label="Compliance & Risk Items" value={risks.length} />
      </div>

      <AssetsMaintenancePanel onCreated={() => void loadEnterprise()} />

      <h2 className="text-sm font-semibold text-slate-800">Fixed Assets &amp; Book Values</h2>
      <DataTable rows={assets} columns={assetCols} getRowKey={(r) => r.id} searchFields={(r) => `${r.asset_code} ${r.name}`} />

      <h2 className="text-sm font-semibold text-slate-800">Compliance, Audit, Risk &amp; QMS Register</h2>
      <DataTable rows={risks} columns={riskCols} getRowKey={(r) => r.id} filterKey={(r) => r.record_domain} />

      <KnowledgeCommsPanel />
    </div>
  );
};
