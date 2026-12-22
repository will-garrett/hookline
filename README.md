# Hookline

**YouTube Growth & Social Research Studio** — collect top niche videos plus Reddit/X discussion, slice opening-30s hooks, score packaging with Marketing Skills rubrics, and ship a **cited** growth brief (Markdown, JSON, HTML, and interactive UI).

Hookline runs offline with deterministic fixtures (CI, demos, zero API keys) and optionally live against Agent Reach, YouTube Data API v3, faster-whisper, and Quivr.

```mermaid
flowchart TB
  subgraph inputs [Inputs]
    Q[Niche query / channel URL]
    F[fixtures/sample_niche]
    L[Live collectors]
  end
  subgraph core [Hookline core]
    COL[collectors]
    TX[transcribe / hook slice]
    MS[marketing_skills scores]
    AN[analyze + ideas]
    RP[report md/json/html]
    API[FastAPI + worker]
    UI[React creator studio]
  end
  subgraph store [Persistence]
    DB[(SQLite / Postgres)]
    FTS[Local FTS5 / Quivr]
  end
  Q --> COL
  F --> COL
  L --> COL
  COL --> TX --> MS --> AN --> RP
  AN --> API --> UI
  API --> DB
  COL --> FTS
```

## Quick start (local)

```bash
python -m venv .venv && source .venv/bin/activate
make install
cp deploy/.env.example .env
make migrate
hookline brief --niche "Starfinder actual play tips" --fixture fixtures/sample_niche --out output/demo
hookline serve
# UI: http://127.0.0.1:8000  (or cd web && npm run dev → :5173)
```

`ytgrowth` is an alias for the same CLI.

## Live vs fixture

| Mode | Flag / UI | Label |
|------|-----------|-------|
| Offline fixture | default / toggle off | **FIXTURE / OFFLINE** |
| Live | `--live` / toggle on | **LIVE** |

Labels appear in CLI output, `brief.json` (`data_mode` + `meta.data_mode_label`), Markdown/HTML, and UI badges.

## Upstream pins (inspected 2026-12-22)

| Integration | Pin | How Hookline uses it |
|-------------|-----|----------------------|
| [Agent Reach](https://github.com/Panniantong/Agent-Reach) | **v1.6.3** (`aa2aaa64a202`) | Optional live YouTube/Reddit/X via `agent-reach` CLI JSON. Install from GitHub tag — upstream notes the PyPI name `agent-reach` is a **different** project. |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) | **1.2.1** | Optional `[transcribe]` extra for local audio; captions/fixtures work without it. |
| [Marketing Skills](https://github.com/coreyhaines31/marketingskills) | **52e78c716af7** | Markdown Agent Skills — vendored rubric extracts in `skills/reference/`; scored in `marketing_skills.py`. |
| [Quivr](https://github.com/The-Vibe-Company/quivr) | **v2.29.1** / `f3db60624456` | Optional HTTP ingestion/search (`QUIVR_*`); local SQLite FTS5 / Postgres always available. |
| YouTube Data API v3 | `google-api-python-client` **2.204.1** | Optional public stats via `YOUTUBE_API_KEY`. |
| YouTube Analytics OAuth | Stub interface | **Not required.** CTR/retention/impressions documented in `/api/v1/status` + Integrations UI. |

Live extra: `pip install -e ".[live]"` (GitHub Agent Reach) and/or `.[transcribe]`.

## Stack layout

- `src/hookline/` — config, models, collectors, analyze, report, CLI, FastAPI, worker jobs
- `alembic/` — migrations (Workspaces, Watchlists, Snapshots, Briefs, Ideas, Jobs, Source Items)
- `web/` — React + TypeScript + Vite + Tailwind creator studio → `web/dist`
- `fixtures/sample_niche` + `fixtures/sample_niche_delta` — Starfinder AP offline demo + watch delta
- `deploy/` — `.env.example`, Caddyfile, Render blueprint; `docs/DEPLOYMENT.md`

## API surface

- `GET /healthz`, `GET /readyz`
- `GET /api/v1/status` — env + integration readiness (incl. Analytics OAuth gap note)
- Workspaces, watchlists, brief generate/list/detail/export (`md|json|html`)
- Ideas Kanban CRUD, watch diff + signals feed
- Optional bearer auth when `API_AUTH_TOKEN` is set or `HOOKLINE_ENV` is `staging`/`production`

## Docker / staging / production

```bash
docker compose up --build          # local full stack
# production overlay with Caddy TLS:
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d
```

Full guide: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Development

```bash
make test          # pytest offline
make build         # web typecheck+build + demo brief
make docker-up     # compose stack
```

CI (`.github/workflows/ci.yml`): pytest, fixture brief + watch, frontend typecheck/build, Docker image smoke build.

## License

MIT
