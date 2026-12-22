# Hookline Deployment Guide

Hookline is a 12-factor app: config via environment variables, a real database with Alembic migrations, a FastAPI API, a background worker, and a built SPA served from `web/dist`.

## Architecture (local → staging → production)

```mermaid
flowchart LR
  UI[React SPA web/dist] --> API[FastAPI hookline serve]
  CLI[hookline CLI] --> API
  API --> DB[(SQLite or Postgres)]
  API --> Store[Local FTS / Quivr]
  Worker[hookline worker] --> DB
  Worker --> Collectors[Fixtures / Agent Reach / YT API]
  Collectors --> Whisper[faster-whisper optional]
  Caddy[Caddy TLS] --> API
```

## Local

```bash
python -m venv .venv && source .venv/bin/activate
make install
cp deploy/.env.example .env
make migrate
# terminal A
hookline serve --reload
# terminal B (optional UI hot reload)
cd web && npm install && npm run dev
# offline demo
make demo
```

Defaults: `HOOKLINE_ENV=local`, SQLite at `./data/hookline.db`, no auth token required.

One-command Docker stack (API + Postgres + worker):

```bash
docker compose up --build
# http://localhost:8000
```

Optional Quivr: set `QUIVR_BASE_URL` / `QUIVR_API_KEY` pointing at a Quivr 2.29.x deployment (`docker compose --profile quivr` placeholder in compose file).

## Staging

1. Provision Postgres and set `DATABASE_URL=postgresql+psycopg://...`.
2. Set `HOOKLINE_ENV=staging` and a strong `API_AUTH_TOKEN`.
3. Set `CORS_ORIGINS` to the staging web origin.
4. Run migrations: `hookline migrate`.
5. Run API + worker (compose or PaaS).
6. Clients must send `Authorization: Bearer $API_AUTH_TOKEN`.

Smoke:

```bash
curl -H "Authorization: Bearer $API_AUTH_TOKEN" https://staging.example/api/v1/status
curl https://staging.example/healthz
```

## Production

Use `docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d` with secrets injected (never commit `.env`).

Checklist:

| Concern | Guidance |
|---------|----------|
| Secrets | `API_AUTH_TOKEN`, DB password, optional `YOUTUBE_API_KEY` / Quivr keys via secret store |
| TLS | Caddy in `deploy/Caddyfile` terminates HTTPS (`HOOKLINE_DOMAIN`, `ACME_EMAIL`) |
| Migrations | Run `hookline migrate` before/with API boot |
| Backups | Nightly `pg_dump` of Postgres; retain storage volume snapshots |
| Observability | Structured JSON logs (`LOG_LEVEL`); scrape `/healthz` + `/readyz` |
| Rollback | Keep previous image tag; redeploy prior tag + `alembic downgrade` only if schema requires |
| Scaling | Scale `worker` replicas for job throughput; keep a single writer-friendly Postgres |
| Auth | Bearer token required when `HOOKLINE_ENV=staging\|production` or `API_AUTH_TOKEN` is set |

PaaS: see `deploy/render.yaml` for a Render-shaped web+worker+Postgres blueprint (also adaptable to Fly.io).

## Live vs fixture

| Mode | How | Needs |
|------|-----|-------|
| Fixture / offline | `--fixture` / UI toggle off | Nothing — CI & demos |
| Live | `--live` / UI toggle on | Agent Reach CLI and/or `YOUTUBE_API_KEY`; optional `[transcribe]` |

YouTube Analytics OAuth is a **documented stub** (`src/hookline/collectors/youtube_analytics.py`). CTR/retention/impressions are not required to run.

## Upstream pins

See README for Agent Reach, faster-whisper, Marketing Skills, Quivr, and YouTube Data API pins.
