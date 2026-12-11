import React, { useEffect, useState } from "react";
import { DataTable, type ColumnDef } from "../../components/DataTable";
import { KpiMetric, PageHeader } from "../../components/PageHeader";
import { StatusBadge } from "../../components/StatusBadge";
import { api } from "../../services/apiClient";
import { PriceQuoteCalculator } from "./PriceQuoteCalculator";

interface ProductItem {
  id: string;
  code: string;
  name: string;
  catalog_type: string;
  lifecycle_stage: string;
  base_price: string;
  cost_price: string;
  currency: string;
}

export const ProductsPage: React.FC = () => {
  const [products, setProducts] = useState<ProductItem[]>([]);

  const load = async () => {
    const data = await api.get<ProductItem[]>("/products").catch(() => []);
    setProducts(data);
  };

  useEffect(() => {
    void load();
  }, []);

  const cols: ColumnDef<ProductItem>[] = [
    { key: "code", header: "Code", sortable: true },
    { key: "name", header: "Catalog Item", sortable: true },
    { key: "catalog_type", header: "Kind", render: (r) => <StatusBadge value={r.catalog_type} /> },
    { key: "lifecycle_stage", header: "Lifecycle", render: (r) => <StatusBadge value={r.lifecycle_stage} /> },
    { key: "base_price", header: "Base Price", align: "right" },
    { key: "cost_price", header: "Cost", align: "right" },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        moduleTag="Product & Service Catalog"
        title="Offerings, Variants, Price Lists & Bundles"
        subtitle="Unified commercial catalog synchronized with inventory availability and margins"
      />
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiMetric label="Catalog Entries" value={products.length} />
        <KpiMetric label="Products" value={products.filter((p) => p.catalog_type === "PRODUCT").length} />
        <KpiMetric label="Services" value={products.filter((p) => p.catalog_type === "SERVICE").length} />
      </div>
      <PriceQuoteCalculator onCreated={() => void load()} />
      <DataTable
        rows={products}
        columns={cols}
        getRowKey={(r) => r.id}
        searchFields={(r) => `${r.code} ${r.name}`}
        filterKey={(r) => r.catalog_type}
      />
    </div>
  );
};
