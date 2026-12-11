import React, { useState } from "react";
import { api } from "../../services/apiClient";

export const TicketDetailPanel: React.FC<{ onCreated: () => void }> = ({ onCreated }) => {
  const [form, setForm] = useState({
    ticket_number: `TKT-${Date.now().toString().slice(-4)}`,
    priority: "MEDIUM",
    ticket_type: "INCIDENT",
    subject: "",
  });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/support/tickets", form);
    setForm({ ticket_number: `TKT-${Date.now().toString().slice(-4)}`, priority: "MEDIUM", ticket_type: "INCIDENT", subject: "" });
    onCreated();
  };

  return (
    <form onSubmit={submit} className="erp-card grid grid-cols-1 gap-3 p-4 md:grid-cols-5">
      <input required value={form.ticket_number} onChange={(e) => setForm({ ...form, ticket_number: e.target.value })} className="erp-input uppercase" />
      <input required placeholder="Ticket Subject" value={form.subject} onChange={(e) => setForm({ ...form, subject: e.target.value })} className="erp-input md:col-span-2" />
      <select value={form.priority} onChange={(e) => setForm({ ...form, priority: e.target.value })} className="erp-input">
        <option value="LOW">LOW</option>
        <option value="MEDIUM">MEDIUM</option>
        <option value="HIGH">HIGH</option>
        <option value="CRITICAL">CRITICAL</option>
      </select>
      <button type="submit" className="erp-btn-primary">Open Ticket</button>
    </form>
  );
};
