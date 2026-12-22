import { FormEvent, useEffect, useState, useTransition } from "react";
import { Link, useNavigate } from "react-router-dom";
import { DataModeBadge } from "@/components/DataModeBadge";
import { api } from "@/lib/api";

export function DashboardPage() {
  const navigate = useNavigate();
  const [workspaceId, setWorkspaceId] = useState("");
  const [metrics, setMetrics] = useState({ briefs: 0, ideas: 0, watchlists: 0 });
  const [recent, setRecent] = useState<
    Array<{ id: string; title: string; data_mode: string; created_at: string }>
  >([]);
  const [niche, setNiche] = useState("Starfinder actual play tips");
  const [channel, setChannel] = useState("");
  const [live, setLive] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    api
      .dashboard()
      .then((d) => {
        setWorkspaceId(d.workspace_id);
        setMetrics(d.metrics);
        setRecent(d.recent_briefs);
      })
      .catch((e) => setError(String(e.message || e)));
  }, []);

  function onGenerate(e: FormEvent) {
    e.preventDefault();
    if (!workspaceId) return;
    setError(null);
    startTransition(async () => {
      try {
        const brief = await api.generateBrief({
          workspace_id: workspaceId,
          niche,
          channel_url: channel || undefined,
          live,
          fixture_path: live ? undefined : "fixtures/sample_niche",
        });
        navigate(`/briefs/${brief.id}`);
      } catch (err) {
        setError(String((err as Error).message || err));
      }
    });
  }

  return (
    <div className="space-y-10">
      <section className="animate-rise relative overflow-hidden rounded-sm border border-[var(--line)] bg-[var(--card)] p-8 shadow-[var(--shadow)]">
        <div
          className="pointer-events-none absolute inset-0 opacity-40"
          style={{
            backgroundImage:
              "url(\"data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%2314213d' fill-opacity='0.05'%3E%3Cpath d='M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E\")",
          }}
        />
        <div className="relative">
          <p className="mb-3 text-xs uppercase tracking-[0.2em] text-[var(--ink-soft)]">
            YouTube growth & social research
          </p>
          <h1 className="display max-w-2xl text-4xl font-semibold leading-tight sm:text-5xl">
            Hookline
          </h1>
          <p className="mt-3 max-w-xl text-[var(--ink-soft)]">
            Turn a niche query into a cited growth brief — audience demand, packaging teardowns,
            and ranked video ideas.
          </p>
        </div>
      </section>

      <section className="animate-rise grid gap-4 sm:grid-cols-3" style={{ animationDelay: "0.08s" }}>
        {[
          { label: "Briefs", value: metrics.briefs },
          { label: "Ideas", value: metrics.ideas },
          { label: "Watchlists", value: metrics.watchlists },
        ].map((m) => (
          <div
            key={m.label}
            className="border-b-2 border-[var(--accent)] bg-white/50 px-4 py-5"
          >
            <div className="text-xs uppercase tracking-[0.16em] text-[var(--ink-soft)]">
              {m.label}
            </div>
            <div className="display mt-1 text-3xl font-semibold">{m.value}</div>
          </div>
        ))}
      </section>

      <section
        className="animate-rise border border-[var(--line)] bg-white/60 p-6 shadow-[var(--shadow)]"
        style={{ animationDelay: "0.14s" }}
      >
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="display text-2xl">Brief launcher</h2>
          <DataModeBadge mode={live ? "live" : "fixture"} />
        </div>
        <form className="grid gap-4" onSubmit={onGenerate}>
          <label className="grid gap-1 text-sm">
            <span className="text-[var(--ink-soft)]">Niche query or topic</span>
            <input
              className="rounded-sm border border-[var(--line)] bg-white px-3 py-2 outline-none focus:border-[var(--accent)]"
              value={niche}
              onChange={(e) => setNiche(e.target.value)}
              required
            />
          </label>
          <label className="grid gap-1 text-sm">
            <span className="text-[var(--ink-soft)]">Channel URL (optional)</span>
            <input
              className="rounded-sm border border-[var(--line)] bg-white px-3 py-2 outline-none focus:border-[var(--accent)]"
              value={channel}
              onChange={(e) => setChannel(e.target.value)}
              placeholder="https://www.youtube.com/@..."
            />
          </label>
          <label className="flex items-center gap-3 text-sm">
            <input
              type="checkbox"
              checked={live}
              onChange={(e) => setLive(e.target.checked)}
              className="accent-[var(--accent)]"
            />
            Live mode (Agent Reach / YouTube API / whisper when configured)
          </label>
          {error && (
            <p className="rounded-sm bg-[#fde8e4] px-3 py-2 text-sm text-[#8a1c1c]">{error}</p>
          )}
          <button
            type="submit"
            disabled={pending || !workspaceId}
            className="justify-self-start rounded-sm bg-[var(--ink)] px-5 py-2.5 text-sm font-medium text-[var(--paper)] transition hover:bg-[var(--accent)] disabled:opacity-50"
          >
            {pending ? "Generating…" : "Generate brief"}
          </button>
        </form>
      </section>

      <section className="animate-rise" style={{ animationDelay: "0.2s" }}>
        <h2 className="display mb-3 text-2xl">Recent briefs</h2>
        <div className="divide-y divide-[var(--line)] border-y border-[var(--line)]">
          {recent.length === 0 && (
            <p className="py-4 text-sm text-[var(--ink-soft)]">No briefs yet — launch one above.</p>
          )}
          {recent.map((b) => (
            <Link
              key={b.id}
              to={`/briefs/${b.id}`}
              className="flex flex-wrap items-center justify-between gap-3 py-3 transition hover:bg-white/40"
            >
              <span className="font-medium">{b.title}</span>
              <div className="flex items-center gap-3">
                <DataModeBadge mode={b.data_mode} />
                <span className="font-mono text-xs text-[var(--ink-soft)]">
                  {new Date(b.created_at).toLocaleString()}
                </span>
              </div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
