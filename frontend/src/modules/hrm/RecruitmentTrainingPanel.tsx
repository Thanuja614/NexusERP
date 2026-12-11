import React, { useState } from "react";
import { api } from "../../services/apiClient";

export const RecruitmentTrainingPanel: React.FC = () => {
  const [reqForm, setReqForm] = useState({ code: "", title: "", headcount: 1, skills: "Python,SQL" });
  const [progForm, setProgForm] = useState({ code: "", title: "", target_skill: "", duration_hours: 12 });
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const createReq = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/hrm/recruitment/requisitions", {
      code: reqForm.code,
      title: reqForm.title,
      headcount: Number(reqForm.headcount),
      required_skills: reqForm.skills.split(",").map((s) => s.trim()).filter(Boolean),
    });
    setStatusMsg(`Job requisition '${reqForm.code.toUpperCase()}' opened.`);
    setReqForm({ code: "", title: "", headcount: 1, skills: "Python,SQL" });
  };

  const createTraining = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/hrm/training/programs", progForm);
    setStatusMsg(`Training program '${progForm.title}' published.`);
    setProgForm({ code: "", title: "", target_skill: "", duration_hours: 12 });
  };

  return (
    <div className="space-y-4">
      {statusMsg && <div className="rounded bg-emerald-50 px-3 py-2 text-xs text-emerald-700">{statusMsg}</div>}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
        <form onSubmit={createReq} className="erp-card space-y-2.5 p-4">
          <h3 className="text-sm font-semibold text-slate-800">Open Job Requisition (ATS)</h3>
          <input required placeholder="Req Code (REQ-10)" value={reqForm.code} onChange={(e) => setReqForm({ ...reqForm, code: e.target.value })} className="erp-input uppercase" />
          <input required placeholder="Position Title" value={reqForm.title} onChange={(e) => setReqForm({ ...reqForm, title: e.target.value })} className="erp-input" />
          <input placeholder="Required Skills (comma-separated)" value={reqForm.skills} onChange={(e) => setReqForm({ ...reqForm, skills: e.target.value })} className="erp-input" />
          <button type="submit" className="erp-btn-primary">Create Requisition</button>
        </form>

        <form onSubmit={createTraining} className="erp-card space-y-2.5 p-4">
          <h3 className="text-sm font-semibold text-slate-800">Publish Training Program</h3>
          <input required placeholder="Code (TRN-01)" value={progForm.code} onChange={(e) => setProgForm({ ...progForm, code: e.target.value })} className="erp-input uppercase" />
          <input required placeholder="Program Title" value={progForm.title} onChange={(e) => setProgForm({ ...progForm, title: e.target.value })} className="erp-input" />
          <input required placeholder="Target Skill" value={progForm.target_skill} onChange={(e) => setProgForm({ ...progForm, target_skill: e.target.value })} className="erp-input" />
          <button type="submit" className="erp-btn-primary">Create Program</button>
        </form>
      </div>
    </div>
  );
};
