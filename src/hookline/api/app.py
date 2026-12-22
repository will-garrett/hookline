"""FastAPI REST API + SPA static serving."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from hookline import __version__
from hookline.api.deps import require_auth
from hookline.collectors import agent_reach, youtube_analytics, youtube_api
from hookline.config import Settings, get_settings
from hookline.db import Base, check_db, get_db, get_engine
from hookline.logging_setup import configure_logging, get_logger
from hookline.marketing_skills import status as marketing_status
from hookline.models import BackgroundJob, Brief, Idea, Snapshot, Watchlist, Workspace
from hookline.report import brief_to_html, brief_to_json, brief_to_markdown
from hookline.schemas import (
    BriefCreateRequest,
    IdeaCreate,
    IdeaOut,
    IdeaUpdate,
    IntegrationStatus,
    JobOut,
    WatchlistCreate,
    WatchlistOut,
    WorkspaceCreate,
    WorkspaceOut,
)
from hookline.services import (
    enqueue_job,
    ensure_default_workspace,
    generate_and_store_brief,
    process_job,
    run_watch_diff,
    save_idea_from_brief,
)
from hookline.store import status as store_status
from hookline.transcribe import status as whisper_status

log = get_logger("hookline.api")

WEB_DIST = Path(__file__).resolve().parents[3] / "web" / "dist"


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    settings.ensure_dirs()
    engine = get_engine(settings)
    Base.metadata.create_all(engine)

    app = FastAPI(
        title="Hookline",
        version=__version__,
        description="YouTube Growth & Social Research Studio API",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/readyz")
    def readyz(session: Session = Depends(get_db)) -> dict[str, Any]:
        try:
            check_db(settings)
            return {"status": "ready", "database": True}
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=503, detail=f"db not ready: {exc}") from exc

    @app.get("/api/v1/status")
    def api_status(
        _: None = Depends(require_auth),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        integrations = [
            IntegrationStatus(**agent_reach.status(settings)),
            IntegrationStatus(**whisper_status(settings)),
            IntegrationStatus(**marketing_status()),
            IntegrationStatus(**store_status(settings)),
            IntegrationStatus(**youtube_api.status(settings)),
            IntegrationStatus(**youtube_analytics.status(settings)),
        ]
        return {
            "app": "hookline",
            "version": __version__,
            "env": settings.hookline_env,
            "auth_required": settings.auth_required,
            "data_modes": ["fixture", "live"],
            "youtube_analytics_note": (
                "YouTube Analytics OAuth is a documented stub — CTR/retention/impressions "
                "are not required to run and are not yet implemented."
            ),
            "integrations": [i.model_dump() for i in integrations],
        }

    # --- Workspaces ---
    @app.get("/api/v1/workspaces", response_model=list[WorkspaceOut])
    def list_workspaces(
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> list[Workspace]:
        ensure_default_workspace(session)
        session.commit()
        return session.query(Workspace).order_by(Workspace.created_at.desc()).all()

    @app.post("/api/v1/workspaces", response_model=WorkspaceOut)
    def create_workspace(
        body: WorkspaceCreate,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> Workspace:
        ws = Workspace(name=body.name, description=body.description)
        session.add(ws)
        session.commit()
        session.refresh(ws)
        return ws

    # --- Watchlists ---
    @app.get("/api/v1/watchlists", response_model=list[WatchlistOut])
    def list_watchlists(
        workspace_id: str | None = None,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> list[Watchlist]:
        q = session.query(Watchlist)
        if workspace_id:
            q = q.filter(Watchlist.workspace_id == workspace_id)
        return q.order_by(Watchlist.created_at.desc()).all()

    @app.post("/api/v1/watchlists", response_model=WatchlistOut)
    def create_watchlist(
        body: WatchlistCreate,
        workspace_id: str = Query(...),
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> Watchlist:
        if not session.get(Workspace, workspace_id):
            raise HTTPException(404, "workspace not found")
        wl = Watchlist(
            workspace_id=workspace_id,
            name=body.name,
            niche_query=body.niche_query,
            channel_url=body.channel_url,
            fixture_path=body.fixture_path,
            live=body.live,
        )
        session.add(wl)
        session.commit()
        session.refresh(wl)
        return wl

    @app.post("/api/v1/watchlists/{watchlist_id}/diff")
    def trigger_watch_diff(
        watchlist_id: str,
        fixture_path: str | None = None,
        live: bool | None = None,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> dict[str, Any]:
        wl = session.get(Watchlist, watchlist_id)
        if not wl:
            raise HTTPException(404, "watchlist not found")
        diff, snap = run_watch_diff(session, wl, current_fixture=fixture_path, live=live)
        session.commit()
        return {"snapshot_id": snap.id, "diff": diff.model_dump()}

    @app.get("/api/v1/signals")
    def emerging_signals(
        workspace_id: str | None = None,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> list[dict[str, Any]]:
        q = session.query(Snapshot).join(Watchlist)
        if workspace_id:
            q = q.filter(Watchlist.workspace_id == workspace_id)
        snaps = q.order_by(Snapshot.created_at.desc()).limit(20).all()
        return [
            {
                "snapshot_id": s.id,
                "watchlist_id": s.watchlist_id,
                "data_mode": s.data_mode,
                "emerging_topics": s.emerging_topics,
                "new_questions": s.new_questions,
                "created_at": s.created_at.isoformat(),
            }
            for s in snaps
            if s.emerging_topics or s.new_questions
        ]

    # --- Briefs ---
    @app.get("/api/v1/briefs")
    def list_briefs(
        workspace_id: str | None = None,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> list[dict[str, Any]]:
        q = session.query(Brief)
        if workspace_id:
            q = q.filter(Brief.workspace_id == workspace_id)
        rows = q.order_by(Brief.created_at.desc()).limit(50).all()
        return [
            {
                "id": b.id,
                "workspace_id": b.workspace_id,
                "title": b.title,
                "niche_query": b.niche_query,
                "data_mode": b.data_mode,
                "summary": b.summary,
                "created_at": b.created_at.isoformat(),
            }
            for b in rows
        ]

    @app.get("/api/v1/briefs/{brief_id}")
    def get_brief(
        brief_id: str,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> dict[str, Any]:
        brief = session.get(Brief, brief_id)
        if not brief:
            raise HTTPException(404, "brief not found")
        return {
            "id": brief.id,
            "workspace_id": brief.workspace_id,
            "title": brief.title,
            "niche_query": brief.niche_query,
            "data_mode": brief.data_mode,
            "summary": brief.summary,
            "payload": brief.payload,
            "created_at": brief.created_at.isoformat(),
        }

    @app.get("/api/v1/briefs/{brief_id}/export")
    def export_brief(
        brief_id: str,
        format: str = Query("json", pattern="^(md|json|html)$"),
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> Response:
        brief = session.get(Brief, brief_id)
        if not brief:
            raise HTTPException(404, "brief not found")
        from hookline.schemas import GrowthBrief

        gb = GrowthBrief.model_validate(brief.payload)
        if format == "md":
            return PlainTextResponse(brief.markdown or brief_to_markdown(gb), media_type="text/markdown")
        if format == "html":
            return HTMLResponse(brief.html or brief_to_html(gb))
        return Response(content=brief_to_json(gb), media_type="application/json")

    @app.post("/api/v1/briefs/generate")
    def generate_brief_sync(
        body: BriefCreateRequest,
        async_job: bool = Query(False),
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> dict[str, Any]:
        if not session.get(Workspace, body.workspace_id):
            raise HTTPException(404, "workspace not found")
        if async_job:
            job = enqueue_job(
                session,
                "brief",
                {
                    "workspace_id": body.workspace_id,
                    "niche": body.niche,
                    "channel_url": body.channel_url,
                    "live": body.live,
                    "fixture_path": body.fixture_path,
                },
            )
            session.commit()
            return {"job_id": job.id, "status": job.status}
        row, brief, _ = generate_and_store_brief(
            session,
            workspace_id=body.workspace_id,
            niche=body.niche,
            channel_url=body.channel_url,
            live=body.live,
            fixture_path=body.fixture_path,
        )
        session.commit()
        return {
            "id": row.id,
            "data_mode": brief.data_mode,
            "summary": brief.summary,
            "payload": brief.model_dump(),
        }

    # --- Jobs ---
    @app.get("/api/v1/jobs/{job_id}", response_model=JobOut)
    def get_job(
        job_id: str,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> BackgroundJob:
        job = session.get(BackgroundJob, job_id)
        if not job:
            raise HTTPException(404, "job not found")
        return job

    @app.post("/api/v1/jobs/{job_id}/run", response_model=JobOut)
    def run_job_now(
        job_id: str,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> BackgroundJob:
        job = session.get(BackgroundJob, job_id)
        if not job:
            raise HTTPException(404, "job not found")
        process_job(session, job)
        session.commit()
        session.refresh(job)
        return job

    # --- Ideas Kanban ---
    @app.get("/api/v1/ideas", response_model=list[IdeaOut])
    def list_ideas(
        workspace_id: str | None = None,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> list[Idea]:
        q = session.query(Idea)
        if workspace_id:
            q = q.filter(Idea.workspace_id == workspace_id)
        return q.order_by(Idea.updated_at.desc()).all()

    @app.post("/api/v1/ideas", response_model=IdeaOut)
    def create_idea(
        body: IdeaCreate,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> Idea:
        idea = save_idea_from_brief(
            session,
            body.workspace_id,
            body.brief_id,
            body.model_dump(),
        )
        if body.stage:
            idea.stage = body.stage
        session.commit()
        session.refresh(idea)
        return idea

    @app.patch("/api/v1/ideas/{idea_id}", response_model=IdeaOut)
    def update_idea(
        idea_id: str,
        body: IdeaUpdate,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> Idea:
        idea = session.get(Idea, idea_id)
        if not idea:
            raise HTTPException(404, "idea not found")
        for key, value in body.model_dump(exclude_unset=True).items():
            setattr(idea, key, value)
        session.commit()
        session.refresh(idea)
        return idea

    @app.delete("/api/v1/ideas/{idea_id}")
    def delete_idea(
        idea_id: str,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> dict[str, str]:
        idea = session.get(Idea, idea_id)
        if not idea:
            raise HTTPException(404, "idea not found")
        session.delete(idea)
        session.commit()
        return {"status": "deleted"}

    # --- Dashboard metrics ---
    @app.get("/api/v1/dashboard")
    def dashboard(
        workspace_id: str | None = None,
        _: None = Depends(require_auth),
        session: Session = Depends(get_db),
    ) -> dict[str, Any]:
        ws = ensure_default_workspace(session)
        session.commit()
        wid = workspace_id or ws.id
        briefs = session.query(Brief).filter(Brief.workspace_id == wid).count()
        ideas = session.query(Idea).filter(Idea.workspace_id == wid).count()
        watchlists = session.query(Watchlist).filter(Watchlist.workspace_id == wid).count()
        recent = (
            session.query(Brief)
            .filter(Brief.workspace_id == wid)
            .order_by(Brief.created_at.desc())
            .limit(5)
            .all()
        )
        return {
            "workspace_id": wid,
            "metrics": {"briefs": briefs, "ideas": ideas, "watchlists": watchlists},
            "recent_briefs": [
                {
                    "id": b.id,
                    "title": b.title,
                    "data_mode": b.data_mode,
                    "created_at": b.created_at.isoformat(),
                }
                for b in recent
            ],
        }

    # SPA
    if WEB_DIST.exists():
        assets = WEB_DIST / "assets"
        if assets.exists():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{full_path:path}")
        def spa_fallback(full_path: str) -> FileResponse:
            candidate = WEB_DIST / full_path
            if full_path and candidate.is_file():
                return FileResponse(candidate)
            index = WEB_DIST / "index.html"
            if index.exists():
                return FileResponse(index)
            return FileResponse(WEB_DIST / "index.html")
    else:

        @app.get("/")
        def root_fallback() -> JSONResponse:
            return JSONResponse(
                {
                    "app": "hookline",
                    "message": "API running. Build the web UI with `cd web && npm run build` to serve the SPA.",
                    "docs": "/docs",
                }
            )

    return app


app = create_app()
