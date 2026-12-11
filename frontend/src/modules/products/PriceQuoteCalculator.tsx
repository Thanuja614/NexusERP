import React, { useState } from "react";
import { api } from "../../services/apiClient";

export const PriceQuoteCalculator: React.FC<{ onCreated: () => void }> = ({ onCreated }) => {
  const [form, setForm] = useState({ code: "", name: "", catalog_type: "PRODUCT", base_price: "100.00", cost_price: "60.00" });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/products", form);
    setForm({ code: "", name: "", catalog_type: "PRODUCT", base_price: "100.00", cost_price: "60.00" });
    onCreated();
  };

  return (
    <form onSubmit={submit} className="erp-card grid grid-cols-1 gap-3 p-4 md:grid-cols-6">
      <input required placeholder="Code (PRD-01)" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} className="erp-input uppercase" />
      <input required placeholder="Product / Service Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} className="erp-input md:col-span-2" />
      <select value={form.catalog_type} onChange={(e) => setForm({ ...form, catalog_type: e.target.value })} className="erp-input">
        <option value="PRODUCT">PRODUCT</option>
        <option value="SERVICE">SERVICE</option>
        <option value="BUNDLE">BUNDLE</option>
      </select>
      <input required type="number" step="0.01" placeholder="Price" value={form.base_price} onChange={(e) => setForm({ ...form, base_price: e.target.value })} className="erp-input" />
      <button type="submit" className="erp-btn-primary">Add Catalog Item</button>
    </form>
  );
};
