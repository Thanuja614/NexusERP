import React, { useEffect, useState } from "react";
import { BookOpen } from "lucide-react";
import { api } from "../../services/apiClient";

interface Article {
  id: string;
  slug: string;
  category: string;
  title: string;
  body: string;
  is_announcement: boolean;
}

export const KnowledgeCommsPanel: React.FC = () => {
  const [articles, setArticles] = useState<Article[]>([]);
  const [form, setForm] = useState({ slug: "", category: "SOP", title: "", body: "", is_announcement: false });

  const load = async () => {
    const rows = await api.get<Article[]>("/enterprise/knowledge").catch(() => []);
    setArticles(rows);
  };

  useEffect(() => {
    void load();
  }, []);

  const publish = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.post("/enterprise/knowledge", form);
    setForm({ slug: "", category: "SOP", title: "", body: "", is_announcement: false });
    await load();
  };

  return (
    <div className="space-y-4">
      <form onSubmit={publish} className="erp-card space-y-2.5 p-4">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <BookOpen className="h-4 w-4 text-enterprise-600" /> Knowledge Base &amp; Internal Communications
        </h3>
        <div className="grid grid-cols-1 gap-2 md:grid-cols-3">
          <input required placeholder="slug-id" value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} className="erp-input" />
          <input required placeholder="Article Title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} className="erp-input md:col-span-2" />
        </div>
        <textarea required rows={2} placeholder="SOP content or announcement..." value={form.body} onChange={(e) => setForm({ ...form, body: e.target.value })} className="erp-input" />
        <button type="submit" className="erp-btn-primary">Publish Article</button>
      </form>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {articles.map((a) => (
          <div key={a.id} className="erp-card p-4 text-xs">
            <div className="font-semibold text-slate-900">{a.title}</div>
            <div className="mt-0.5 text-[10px] uppercase text-slate-500">{a.category}</div>
            <p className="mt-2 text-slate-600">{a.body}</p>
          </div>
        ))}
      </div>
    </div>
  );
};
