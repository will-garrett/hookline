import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Integration = {
  name: string;
  ready: boolean;
  mode: string;
  detail: string;
  version_pin?: string;
};

export function IntegrationsPage() {
  const [env, setEnv] = useState<string>("");
  const [note, setNote] = useState("");
  const [items, setItems] = useState<Integration[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .status()
      .then((s) => {
        setEnv(String(s.env || ""));
        setNote(String(s.youtube_analytics_note || ""));
        setItems((s.integrations as Integration[]) || []);
      })
      .catch((e) => setError(String(e.message || e)));
  }, []);

  return (
    <div className="space-y-6 animate-rise">
      <div>
        <h1 className="display text-3xl">Integrations & environment</h1>
        <p className="mt-1 text-[var(--ink-soft)]">
          Live readiness for collectors, transcription, rubrics, and search stores.
        </p>
      </div>
      {error && <p className="text-sm text-[#8a1c1c]">{error}</p>}
      <p className="font-mono text-sm">
        HOOKLINE_ENV=<strong>{env || "…"}</strong>
      </p>
      <div className="grid gap-3 sm:grid-cols-2">
        {items.map((i) => (
          <article key={i.name} className="border border-[var(--line)] bg-white/60 p-4">
            <div className="flex items-center justify-between gap-2">
              <h2 className="font-medium">{i.name}</h2>
              <span
                className={`rounded-sm px-2 py-0.5 font-mono text-[10px] uppercase tracking-wide ${
                  i.ready ? "bg-[#0b6e4f] text-white" : "bg-[#14213d]/80 text-white"
                }`}
              >
                {i.ready ? "ready" : i.mode}
              </span>
            </div>
            <p className="mt-2 text-sm text-[var(--ink-soft)]">{i.detail}</p>
            {i.version_pin && (
              <p className="mt-2 font-mono text-[11px] text-[var(--ink-soft)]">pin: {i.version_pin}</p>
            )}
          </article>
        ))}
      </div>
      {note && (
        <aside className="border border-dashed border-[var(--line)] bg-[#eef5f1] p-4 text-sm">
          <h2 className="mb-1 font-medium">YouTube Analytics OAuth gap</h2>
          <p className="text-[var(--ink-soft)]">{note}</p>
        </aside>
      )}
    </div>
  );
}
