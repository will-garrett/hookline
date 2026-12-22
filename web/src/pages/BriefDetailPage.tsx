import { useEffect, useState, useTransition } from "react";
import { Link, useParams } from "react-router-dom";
import { DataModeBadge } from "@/components/DataModeBadge";
import { HookTimeline } from "@/components/HookTimeline";
import { api, type BriefPayload } from "@/lib/api";

type Tab = "demand" | "packaging" | "ideas";

export function BriefDetailPage() {
  const { id } = useParams();
  const [tab, setTab] = useState<Tab>("demand");
  const [payload, setPayload] = useState<BriefPayload | null>(null);
  const [workspaceId, setWorkspaceId] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    if (!id) return;
    Promise.all([api.brief(id), api.dashboard()])
      .then(([b, d]) => {
        setPayload(b.payload);
        setWorkspaceId(d.workspace_id);
      })
      .catch((e) => setMessage(String(e.message || e)));
  }, [id]);

  function saveIdea(idea: BriefPayload["ideas"][number]) {
    if (!workspaceId || !id) return;
    startTransition(async () => {
      await api.createIdea({
        workspace_id: workspaceId,
        brief_id: id,
        title: idea.title,
        thumbnail_concept: idea.thumbnail_concept,
        hook_outline: idea.hook_outline,
        notes: idea.rationale,
        rank_score: idea.score,
        citations: idea.citations,
        stage: "backlog",
      });
      setMessage(`Saved “${idea.title}” to Idea Pipeline`);
    });
  }

  if (!payload) {
    return <p className="text-[var(--ink-soft)]">{message || "Loading brief…"}</p>;
  }

  const tabs: Array<{ id: Tab; label: string }> = [
    { id: "demand", label: "Audience Demand" },
    { id: "packaging", label: "Packaging & Hooks" },
    { id: "ideas", label: "Ranked Ideas" },
  ];

  return (
    <div className="space-y-6 animate-rise">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to="/briefs" className="text-sm text-[var(--ink-soft)] hover:text-[var(--accent)]">
            ← All briefs
          </Link>
          <h1 className="display mt-2 text-3xl">{payload.niche}</h1>
          <p className="mt-2 max-w-2xl text-[var(--ink-soft)]">{payload.summary}</p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <DataModeBadge
            mode={payload.data_mode}
            label={payload.meta?.data_mode_label}
          />
          <div className="flex gap-2 text-sm">
            {(["md", "json", "html"] as const).map((fmt) => (
              <a
                key={fmt}
                className="rounded-sm border border-[var(--line)] bg-white px-3 py-1 uppercase tracking-wide hover:border-[var(--accent)]"
                href={api.exportUrl(id!, fmt)}
                target="_blank"
                rel="noreferrer"
              >
                {fmt}
              </a>
            ))}
          </div>
        </div>
      </div>

      {message && <p className="text-sm text-[var(--accent-2)]">{message}</p>}

      <div className="flex gap-1 border-b border-[var(--line)]">
        {tabs.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-4 py-2 text-sm transition ${
              tab === t.id
                ? "border-b-2 border-[var(--accent)] font-medium"
                : "text-[var(--ink-soft)] hover:text-[var(--ink)]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "demand" && (
        <div className="space-y-6">
          {payload.audience_demand.map((c) => (
            <article key={c.theme} className="border-l-2 border-[var(--accent)] pl-4">
              <h2 className="display text-xl">{c.theme}</h2>
              {!!c.questions.length && (
                <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
                  {c.questions.map((q) => (
                    <li key={q}>{q}</li>
                  ))}
                </ul>
              )}
              {!!c.pain_points.length && (
                <div className="mt-3">
                  <h3 className="text-xs uppercase tracking-[0.14em] text-[var(--ink-soft)]">
                    Pain points
                  </h3>
                  <ul className="mt-1 space-y-1 text-sm">
                    {c.pain_points.map((p) => (
                      <li key={p}>{p}</li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="mt-3 space-y-2">
                {c.citations.map((cite) => (
                  <blockquote
                    key={cite.source_id + (cite.quote || "")}
                    className="border border-[var(--line)] bg-white/70 px-3 py-2 text-sm"
                  >
                    <p>“{cite.quote}”</p>
                    <footer className="mt-1 font-mono text-[11px] text-[var(--ink-soft)]">
                      {cite.platform}
                      {cite.url && (
                        <>
                          {" · "}
                          <a className="underline" href={cite.url} target="_blank" rel="noreferrer">
                            source
                          </a>
                        </>
                      )}
                      {cite.timestamp_sec != null && ` · t=${cite.timestamp_sec}s`}
                    </footer>
                  </blockquote>
                ))}
              </div>
            </article>
          ))}
        </div>
      )}

      {tab === "packaging" && (
        <div className="space-y-6">
          {payload.packaging.map((pack) => (
            <article
              key={pack.video_id}
              className="border border-[var(--line)] bg-white/60 p-4 shadow-[var(--shadow)]"
            >
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="display text-xl">{pack.title}</h2>
                <span className="font-mono text-sm">
                  Score {(pack.overall * 100).toFixed(0)} / 100
                </span>
              </div>
              <p className="mt-1 text-sm text-[var(--ink-soft)]">
                Duration {pack.duration_sec ?? "n/a"}s · Marketing Skills checklist
              </p>
              <div className="mt-4">
                <h3 className="mb-2 text-xs uppercase tracking-[0.14em] text-[var(--ink-soft)]">
                  0–30s Hook Timeline
                </h3>
                <HookTimeline structure={pack.hook_structure || []} />
              </div>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full min-w-[480px] text-left text-sm">
                  <thead>
                    <tr className="border-b border-[var(--line)] text-xs uppercase tracking-wide text-[var(--ink-soft)]">
                      <th className="py-2 pr-2">Rule</th>
                      <th className="py-2 pr-2">Skill</th>
                      <th className="py-2 pr-2">Score</th>
                      <th className="py-2">Evidence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pack.rules.map((r) => (
                      <tr key={r.rule_id} className="border-b border-[var(--line)]/60">
                        <td className="py-2 pr-2">{r.label}</td>
                        <td className="py-2 pr-2 font-mono text-xs">{r.skill}</td>
                        <td className="py-2 pr-2">{r.score.toFixed(2)}</td>
                        <td className="py-2 text-[var(--ink-soft)]">{r.evidence}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </article>
          ))}
        </div>
      )}

      {tab === "ideas" && (
        <div className="space-y-4">
          {payload.ideas.map((idea) => (
            <article
              key={idea.rank + idea.title}
              className="border border-[var(--line)] bg-white/60 p-4"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-mono text-xs text-[var(--ink-soft)]">
                    #{idea.rank} · score {idea.score.toFixed(2)}
                  </p>
                  <h2 className="display text-xl">{idea.title}</h2>
                </div>
                <button
                  type="button"
                  disabled={pending}
                  onClick={() => saveIdea(idea)}
                  className="rounded-sm bg-[var(--ink)] px-3 py-1.5 text-sm text-[var(--paper)] hover:bg-[var(--accent)] disabled:opacity-50"
                >
                  Save to Idea Board
                </button>
              </div>
              <p className="mt-2 text-sm">
                <strong>Thumbnail:</strong> {idea.thumbnail_concept}
              </p>
              <p className="mt-1 text-sm">
                <strong>Hook:</strong> {idea.hook_outline}
              </p>
              <p className="mt-2 text-sm text-[var(--ink-soft)]">{idea.rationale}</p>
              <ul className="mt-2 space-y-1 text-xs text-[var(--ink-soft)]">
                {idea.citations.map((c) => (
                  <li key={c.source_id}>
                    [{c.platform}] {c.title || c.source_id}
                    {c.url && (
                      <>
                        {" — "}
                        <a className="underline" href={c.url} target="_blank" rel="noreferrer">
                          cite
                        </a>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      )}
    </div>
  );
}
