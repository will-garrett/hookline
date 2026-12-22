import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { DataModeBadge } from "@/components/DataModeBadge";
import { api } from "@/lib/api";

export function BriefsPage() {
  const [rows, setRows] = useState<
    Array<{
      id: string;
      title: string;
      niche_query: string;
      data_mode: string;
      summary?: string;
      created_at: string;
    }>
  >([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .briefs()
      .then(setRows)
      .catch((e) => setError(String(e.message || e)));
  }, []);

  return (
    <div className="space-y-6 animate-rise">
      <div>
        <h1 className="display text-3xl">Brief explorer</h1>
        <p className="mt-1 text-[var(--ink-soft)]">Open a brief to inspect demand, packaging, and ideas.</p>
      </div>
      {error && <p className="text-sm text-[#8a1c1c]">{error}</p>}
      <div className="divide-y divide-[var(--line)] border border-[var(--line)] bg-white/55">
        {rows.map((b) => (
          <Link key={b.id} to={`/briefs/${b.id}`} className="block p-4 hover:bg-white/70">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-medium">{b.title}</h2>
              <DataModeBadge mode={b.data_mode} />
            </div>
            <p className="mt-1 text-sm text-[var(--ink-soft)]">{b.summary}</p>
          </Link>
        ))}
        {!rows.length && !error && (
          <p className="p-4 text-sm text-[var(--ink-soft)]">No briefs yet.</p>
        )}
      </div>
    </div>
  );
}
