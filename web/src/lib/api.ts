export type DataMode = "fixture" | "live";

const token = () => localStorage.getItem("hookline_token") || "";

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers || {});
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  const t = token();
  if (t) headers.set("Authorization", `Bearer ${t}`);
  const res = await fetch(path, { ...init, headers });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  if (res.status === 204) return undefined as T;
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) return res.json();
  return (await res.text()) as T;
}

export const api = {
  dashboard: (workspaceId?: string) =>
    request<{
      workspace_id: string;
      metrics: { briefs: number; ideas: number; watchlists: number };
      recent_briefs: Array<{
        id: string;
        title: string;
        data_mode: DataMode;
        created_at: string;
      }>;
    }>(`/api/v1/dashboard${workspaceId ? `?workspace_id=${workspaceId}` : ""}`),

  status: () => request<Record<string, unknown>>("/api/v1/status"),

  workspaces: () =>
    request<Array<{ id: string; name: string; description?: string }>>("/api/v1/workspaces"),

  createWorkspace: (name: string) =>
    request<{ id: string }>("/api/v1/workspaces", {
      method: "POST",
      body: JSON.stringify({ name }),
    }),

  generateBrief: (body: {
    workspace_id: string;
    niche: string;
    channel_url?: string;
    live: boolean;
    fixture_path?: string;
  }) =>
    request<{ id: string; data_mode: DataMode; summary: string; payload: BriefPayload }>(
      "/api/v1/briefs/generate",
      { method: "POST", body: JSON.stringify(body) },
    ),

  briefs: (workspaceId?: string) =>
    request<
      Array<{
        id: string;
        title: string;
        niche_query: string;
        data_mode: DataMode;
        summary?: string;
        created_at: string;
      }>
    >(`/api/v1/briefs${workspaceId ? `?workspace_id=${workspaceId}` : ""}`),

  brief: (id: string) =>
    request<{
      id: string;
      data_mode: DataMode;
      summary?: string;
      payload: BriefPayload;
      niche_query: string;
      title: string;
    }>(`/api/v1/briefs/${id}`),

  exportUrl: (id: string, format: "md" | "json" | "html") =>
    `/api/v1/briefs/${id}/export?format=${format}`,

  watchlists: (workspaceId?: string) =>
    request<
      Array<{
        id: string;
        name: string;
        niche_query: string;
        live: boolean;
        fixture_path?: string;
      }>
    >(`/api/v1/watchlists${workspaceId ? `?workspace_id=${workspaceId}` : ""}`),

  createWatchlist: (
    workspaceId: string,
    body: {
      name: string;
      niche_query: string;
      live?: boolean;
      fixture_path?: string;
    },
  ) =>
    request(`/api/v1/watchlists?workspace_id=${workspaceId}`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  runDiff: (watchlistId: string, fixturePath?: string) =>
    request<{ snapshot_id: string; diff: WatchDiff }>(
      `/api/v1/watchlists/${watchlistId}/diff${
        fixturePath ? `?fixture_path=${encodeURIComponent(fixturePath)}` : ""
      }`,
      { method: "POST" },
    ),

  signals: (workspaceId?: string) =>
    request<
      Array<{
        snapshot_id: string;
        data_mode: DataMode;
        emerging_topics: string[];
        new_questions: string[];
        created_at: string;
      }>
    >(`/api/v1/signals${workspaceId ? `?workspace_id=${workspaceId}` : ""}`),

  ideas: (workspaceId?: string) =>
    request<Idea[]>(`/api/v1/ideas${workspaceId ? `?workspace_id=${workspaceId}` : ""}`),

  createIdea: (body: Partial<Idea> & { workspace_id: string; title: string }) =>
    request<Idea>("/api/v1/ideas", { method: "POST", body: JSON.stringify(body) }),

  updateIdea: (id: string, body: Partial<Idea>) =>
    request<Idea>(`/api/v1/ideas/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
};

export type Citation = {
  source_id: string;
  platform: string;
  title?: string;
  url?: string;
  quote?: string;
  timestamp_sec?: number;
};

export type BriefPayload = {
  niche: string;
  data_mode: DataMode;
  summary: string;
  generated_at: string;
  meta?: { data_mode_label?: string };
  audience_demand: Array<{
    theme: string;
    questions: string[];
    pain_points: string[];
    citations: Citation[];
  }>;
  packaging: Array<{
    video_id: string;
    title: string;
    overall: number;
    duration_sec?: number;
    hook_structure: string[];
    rules: Array<{
      rule_id: string;
      label: string;
      score: number;
      skill: string;
      evidence?: string;
    }>;
  }>;
  ideas: Array<{
    rank: number;
    title: string;
    thumbnail_concept: string;
    hook_outline: string;
    rationale: string;
    score: number;
    citations: Citation[];
  }>;
  sources: Citation[];
};

export type WatchDiff = {
  niche: string;
  data_mode: DataMode;
  emerging_topics: string[];
  new_questions: string[];
  new_source_ids: string[];
};

export type Idea = {
  id: string;
  workspace_id: string;
  brief_id?: string;
  stage: "backlog" | "scripted" | "filming" | "published" | "archived";
  title: string;
  thumbnail_concept?: string;
  hook_outline?: string;
  notes?: string;
  rank_score?: number;
  citations?: Citation[];
};
