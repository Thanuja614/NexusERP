import React, { useEffect, useState } from "react";
import { api } from "../services/apiClient";

interface CustomFieldDef {
  id: string;
  entity_type: string;
  field_key: string;
  label: string;
  field_type: "TEXT" | "NUMBER" | "DATE" | "SELECT" | "BOOLEAN";
  is_required: boolean;
}

interface DynamicCustomFieldsProps {
  entityType: string;
  values: Record<string, string | boolean>;
  onChange: (next: Record<string, string | boolean>) => void;
}

export const DynamicCustomFields: React.FC<DynamicCustomFieldsProps> = ({
  entityType,
  values,
  onChange,
}) => {
  const [fields, setFields] = useState<CustomFieldDef[]>([]);

  useEffect(() => {
    void (async () => {
      const list = await api
        .get<CustomFieldDef[]>(`/enterprise/custom-fields?entity_type=${entityType}`)
        .catch(() => []);
      setFields(list);
    })();
  }, [entityType]);

  if (fields.length === 0) return null;

  return (
    <div className="rounded border border-slate-200 bg-slate-50/70 p-3">
      <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
        Configured Custom Fields ({entityType})
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {fields.map((f) => (
          <div key={f.id}>
            <label className="mb-1 block text-xs font-medium text-slate-700">
              {f.label} {f.is_required && <span className="text-rose-600">*</span>}
            </label>
            {f.field_type === "BOOLEAN" ? (
              <input
                type="checkbox"
                checked={Boolean(values[f.field_key])}
                onChange={(e) => onChange({ ...values, [f.field_key]: e.target.checked })}
                className="h-4 w-4 rounded border-slate-300"
              />
            ) : (
              <input
                type={f.field_type === "NUMBER" ? "number" : f.field_type === "DATE" ? "date" : "text"}
                required={f.is_required}
                value={String(values[f.field_key] ?? "")}
                onChange={(e) => onChange({ ...values, [f.field_key]: e.target.value })}
                className="erp-input"
              />
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
