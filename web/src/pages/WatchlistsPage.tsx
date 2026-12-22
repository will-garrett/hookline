import { FormEvent, useEffect, useState, useTransition } from "react";
import { DataModeBadge } from "@/components/DataModeBadge";
import { api, type WatchDiff } from "@/lib/api";

export function WatchlistsPage() {
  const [workspaceId, setWorkspaceId] = useState("");
  const [lists, setLists] = useState<
    Array<{ id: string; name: string; niche_query: string; live: boolean; fixture_path?: string }>
  >([]);
  const [signals, setSignals] = useState<
    Array<{
      snapshot_id: string;
      data_mode: string;
      emerging_topics: string[];
      new_questions: string[];
      created_at: string;
    }>
  >([]);
  const [lastDiff, setLastDiff] = useState<WatchDiff | null>(null);
  const [name, setName] = useState("Starfinder watch");
  const [niche, setNiche] = useState("Starfinder actual play tips");
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  async function refresh(wid: string) {
    const [wl, sig] = await Promise.all([api.watchlists(wid), api.signals(wid)]);
    setLists(wl);
    setSignals(sig);
  }

  useEffect(() => {
    api
      .dashboard()
      .then(async (d) => {
        setWorkspaceId(d.workspace_id);
        await refresh(d.workspace_id);
      })
      .catch((e) => setError(String(e.message || e)));
  }, []);

  function onCreate(e: FormEvent) {
    e.preventDefault();
    if (!workspaceId) return;
    startTransition(async () => {
      try {
        await api.createWatchlist(workspaceId, {
          name,
          niche_query: niche,
          live: false,
          fixture_path: "fixtures/sample_niche",
        });
        await refresh(workspaceId);
      } catch (err) {
        setError(String((err as Error).message || err));
      }
    });
  }

  function runDiff(id: string) {
    startTransition(async () => {
      try {
        // Seed baseline implicitly via API if empty; use delta fixture for demo signal
        const result = await api.runDiff(id, "fixtures/sample_niche_delta");
        setLastDiff(result.diff);
        await refresh(workspaceId);
      } catch (err) {
        setError(String((err as Error).message || err));
      }
    });
  }

  return (
    <div className="space-y-8 animate-rise">
      <div>
        <h1 className="display text-3xl">Watchlists & emerging signals</h1>
        <p className="mt-1 text-[var(--ink-soft)]">
          Track niches, run snapshot diffs, and inspect newly flagged topics.
        </p>
      </div>

      <form
        onSubmit={onCreate}
        className="grid gap-3 border border-[var(--line)] bg-white/60 p-4 sm:grid-cols-[1fr_1fr_auto]"
      >
        <input
          className="rounded-sm border border-[var(--line)] px-3 py-2"
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Watchlist name"
          required
        />
        <input
          className="rounded-sm border border-[var(--line)] px-3 py-2"
          value={niche}
          onChange={(e) => setNiche(e.target.value)}
          placeholder="Niche query"
          required
        />
        <button
          type="submit"
          disabled={pending}
          className="rounded-sm bg-[var(--ink)] px-4 py-2 text-sm text-[var(--paper)] hover:bg-[var(--accent)]"
        >
          Add watchlist
        </button>
      </form>

      {error && <p className="text-sm text-[#8a1c1c]">{error}</p>}

      <div className="space-y-3">
        {lists.map((wl) => (
          <div
            key={wl.id}
            className="flex flex-wrap items-center justify-between gap-3 border border-[var(--line)] bg-white/55 p-4"
          >
            <div>
              <h2 className="font-medium">{wl.name}</h2>
              <p className="text-sm text-[var(--ink-soft)]">{wl.niche_query}</p>
            </div>
            <div className="flex items-center gap-3">
              <DataModeBadge mode={wl.live ? "live" : "fixture"} />
              <button
                type="button"
                disabled={pending}
                onClick={() => runDiff(wl.id)}
                className="rounded-sm border border-[var(--line)] bg-white px-3 py-1.5 text-sm hover:border-[var(--accent)]"
              >
                Run diff (delta fixture)
              </button>
            </div>
          </div>
        ))}
      </div>

      {lastDiff && (
        <section className="border border-[var(--accent)]/40 bg-[#fff8f1] p-4">
          <div className="mb-2 flex items-center justify-between gap-2">
            <h2 className="display text-xl">Latest diff — {lastDiff.niche}</h2>
            <DataModeBadge mode={lastDiff.data_mode} />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--ink-soft)]">
                Emerging topics
              </h3>
              <ul className="mt-1 list-disc pl-5 text-sm">
                {lastDiff.emerging_topics.map((t) => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--ink-soft)]">
                New questions
              </h3>
              <ul className="mt-1 list-disc pl-5 text-sm">
                {lastDiff.new_questions.map((q) => (
                  <li key={q}>{q}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      )}

      <section>
        <h2 className="display mb-3 text-2xl">Signal feed</h2>
        <div className="divide-y divide-[var(--line)] border-y border-[var(--line)]">
          {signals.map((s) => (
            <div key={s.snapshot_id} className="py-3">
              <div className="mb-1 flex flex-wrap items-center gap-2">
                <DataModeBadge mode={s.data_mode} />
                <span className="font-mono text-xs text-[var(--ink-soft)]">
                  {new Date(s.created_at).toLocaleString()}
                </span>
              </div>
              <p className="text-sm">
                <strong>Topics:</strong> {s.emerging_topics.join(", ") || "—"}
              </p>
              <p className="text-sm text-[var(--ink-soft)]">
                <strong>Questions:</strong> {s.new_questions.slice(0, 3).join(" · ") || "—"}
              </p>
            </div>
          ))}
          {!signals.length && (
            <p className="py-3 text-sm text-[var(--ink-soft)]">
              No emerging signals yet — run a watchlist diff.
            </p>
          )}
        </div>
      </section>
    </div>
  );
}
