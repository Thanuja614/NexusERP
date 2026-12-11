import React, { useState } from "react";
import { UserPlus } from "lucide-react";
import { api, ApiError } from "../../services/apiClient";

export const RoleBuilderPanel: React.FC<{ onCreated: () => void }> = ({ onCreated }) => {
  const [form, setForm] = useState({
    username: "",
    full_name: "",
    email: "",
    password: "",
    role_code: "EMPLOYEE",
  });
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [okMsg, setOkMsg] = useState<string | null>(null);

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setOkMsg(null);
    try {
      await api.post("/iam/users", {
        username: form.username,
        full_name: form.full_name,
        email: form.email,
        password: form.password,
        role_codes: [form.role_code],
      });
      setOkMsg(`User '${form.username}' provisioned with role ${form.role_code}.`);
      setForm({ username: "", full_name: "", email: "", password: "", role_code: "EMPLOYEE" });
      onCreated();
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Failed to create user.");
    }
  };

  return (
    <div className="erp-card p-4">
      <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-800">
        <UserPlus className="h-4 w-4 text-enterprise-600" /> Provision Enterprise User
      </h3>
      {errorMsg && <div className="mb-2 rounded bg-rose-50 px-3 py-1.5 text-xs text-rose-700">{errorMsg}</div>}
      {okMsg && <div className="mb-2 rounded bg-emerald-50 px-3 py-1.5 text-xs text-emerald-700">{okMsg}</div>}
      <form onSubmit={createUser} className="grid grid-cols-1 gap-3 md:grid-cols-5">
        <input required placeholder="Username" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} className="erp-input" />
        <input required placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="erp-input" />
        <input required type="email" placeholder="Email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="erp-input" />
        <input required type="password" placeholder="Password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="erp-input" />
        <div className="flex gap-2">
          <select value={form.role_code} onChange={(e) => setForm({ ...form, role_code: e.target.value })} className="erp-input">
            <option value="EMPLOYEE">EMPLOYEE</option>
            <option value="FINANCE_CONTROLLER">FINANCE_CONTROLLER</option>
            <option value="HR_MANAGER">HR_MANAGER</option>
            <option value="INVENTORY_MANAGER">INVENTORY_MANAGER</option>
            <option value="SALES_MANAGER">SALES_MANAGER</option>
            <option value="OPERATIONS_MANAGER">OPERATIONS_MANAGER</option>
            <option value="ORG_ADMIN">ORG_ADMIN</option>
          </select>
          <button type="submit" className="erp-btn-primary shrink-0">Add</button>
        </div>
      </form>
    </div>
  );
};
