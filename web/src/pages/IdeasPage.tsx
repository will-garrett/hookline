import { useEffect, useState, useTransition } from "react";
import { api, type Idea } from "@/lib/api";

const STAGES: Idea["stage"][] = ["backlog", "scripted", "filming", "published", "archived"];

export function IdeasPage() {
  const [ideas, setIdeas] = useState<Idea[]>([]);
  const [workspaceId, setWorkspaceId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  async function refresh(wid: string) {
    setIdeas(await api.ideas(wid));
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

  function move(idea: Idea, stage: Idea["stage"]) {
    startTransition(async () => {
      await api.updateIdea(idea.id, { stage });
      await refresh(workspaceId);
    });
  }

  function exportJson() {
    const blob = new Blob([JSON.stringify(ideas, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "hookline-ideas.json";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-6 animate-rise">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="display text-3xl">Idea pipeline</h1>
          <p className="mt-1 text-[var(--ink-soft)]">
            Kanban across backlog → scripted → filming → published → archived.
          </p>
        </div>
        <button
          type="button"
          onClick={exportJson}
          className="rounded-sm border border-[var(--line)] bg-white px-3 py-1.5 text-sm"
        >
          Export JSON
        </button>
      </div>
      {error && <p className="text-sm text-[#8a1c1c]">{error}</p>}
      <div className="grid gap-3 overflow-x-auto md:grid-cols-5">
        {STAGES.map((stage) => (
          <div key={stage} className="min-w-[180px] border border-[var(--line)] bg-white/50 p-2">
            <h2 className="mb-2 px-1 text-xs uppercase tracking-[0.16em] text-[var(--ink-soft)]">
              {stage}
            </h2>
            <div className="space-y-2">
              {ideas
                .filter((i) => i.stage === stage)
                .map((idea) => (
                  <article key={idea.id} className="border border-[var(--line)] bg-white p-2 text-sm">
                    <h3 className="font-medium leading-snug">{idea.title}</h3>
                    {idea.hook_outline && (
                      <p className="mt-1 text-xs text-[var(--ink-soft)]">{idea.hook_outline}</p>
                    )}
                    <label className="mt-2 block text-[10px] uppercase tracking-wide text-[var(--ink-soft)]">
                      Move
                      <select
                        className="mt-1 w-full border border-[var(--line)] px-1 py-1 text-xs"
                        value={idea.stage}
                        disabled={pending}
                        onChange={(e) => move(idea, e.target.value as Idea["stage"])}
                      >
                        {STAGES.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </label>
                  </article>
                ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
