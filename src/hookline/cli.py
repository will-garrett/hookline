"""Hookline CLI — also exposed as `ytgrowth`."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.table import Table

from hookline import __version__
from hookline.analyze import build_brief, diff_snapshots
from hookline.collectors.pipeline import collect_niche
from hookline.config import get_settings
from hookline.db import Base, get_engine, reset_engine, session_scope
from hookline.logging_setup import configure_logging
from hookline.report import watch_diff_to_markdown, write_brief_exports
from hookline.services import (
    ensure_default_workspace,
    generate_and_store_brief,
    process_job,
    run_watch_diff,
)
from hookline.models import BackgroundJob, JobStatus, Watchlist

app = typer.Typer(
    name="hookline",
    help="Hookline — YouTube Growth & Social Research Studio",
    no_args_is_help=True,
)
console = Console()


@app.callback()
def main_callback() -> None:
    """Hookline CLI."""
    settings = get_settings()
    configure_logging(settings.log_level)


@app.command("version")
def version_cmd() -> None:
    console.print(f"hookline {__version__}")


@app.command("migrate")
def migrate_cmd(
    revision: str = typer.Option("head", help="Alembic revision target"),
) -> None:
    """Run database migrations (Alembic). Falls back to create_all for SQLite demos."""
    from alembic import command
    from alembic.config import Config

    settings = get_settings()
    cfg = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    cfg.set_main_option("sqlalchemy.url", settings.database_url)
    try:
        command.upgrade(cfg, revision)
        console.print(f"[green]Migrated to {revision}[/green] ({settings.database_url})")
    except Exception as exc:  # noqa: BLE001
        console.print(f"[yellow]Alembic upgrade note:[/yellow] {exc}")
        reset_engine()
        engine = get_engine(settings)
        Base.metadata.create_all(engine)
        console.print("[green]Applied SQLAlchemy create_all fallback[/green]")


@app.command("brief")
def brief_cmd(
    niche: str = typer.Option(..., "--niche", help="Niche query"),
    channel: Optional[str] = typer.Option(None, "--channel", help="Target channel URL"),
    live: bool = typer.Option(False, "--live", help="Use live collectors (requires keys/tools)"),
    fixture: Optional[str] = typer.Option(
        "fixtures/sample_niche", "--fixture", help="Fixture directory for offline mode"
    ),
    out: str = typer.Option("output/demo", "--out", help="Output directory"),
) -> None:
    """Generate a cited growth brief (Markdown, JSON, HTML)."""
    settings = get_settings()
    reset_engine()
    engine = get_engine(settings)
    Base.metadata.create_all(engine)

    mode = "LIVE" if live else "FIXTURE / OFFLINE"
    console.print(f"[bold]Data mode:[/bold] {mode}")
    console.print(f"Niche: {niche}")

    with session_scope(settings) as session:
        ws = ensure_default_workspace(session)
        row, brief, _bundle = generate_and_store_brief(
            session,
            workspace_id=ws.id,
            niche=niche,
            channel_url=channel,
            live=live,
            fixture_path=None if live else fixture,
            out_dir=out,
        )
        console.print(f"[green]Brief saved[/green] id={row.id}")
        console.print(brief.summary)
        console.print(f"Exports → {Path(out).resolve()}")


@app.command("watch")
def watch_cmd(
    niche: str = typer.Option(..., "--niche", help="Niche query"),
    fixture: Optional[str] = typer.Option(
        None, "--fixture", help="Current snapshot fixture (default: sample_niche_delta)"
    ),
    baseline: Optional[str] = typer.Option(
        "fixtures/sample_niche", "--baseline", help="Baseline fixture for first snapshot"
    ),
    live: bool = typer.Option(False, "--live"),
    out: str = typer.Option("output/watch", "--out"),
) -> None:
    """Diff a niche against the prior snapshot and flag emerging topics."""
    settings = get_settings()
    reset_engine()
    engine = get_engine(settings)
    Base.metadata.create_all(engine)

    current_fixture = fixture or "fixtures/sample_niche_delta"
    mode = "LIVE" if live else "FIXTURE / OFFLINE"
    console.print(f"[bold]Data mode:[/bold] {mode}")

    with session_scope(settings) as session:
        ws = ensure_default_workspace(session)
        wl = (
            session.query(Watchlist)
            .filter(Watchlist.workspace_id == ws.id, Watchlist.niche_query == niche)
            .first()
        )
        if not wl:
            wl = Watchlist(
                workspace_id=ws.id,
                name=f"Watch: {niche}",
                niche_query=niche,
                fixture_path=baseline,
                live=live,
            )
            session.add(wl)
            session.flush()
            # Seed baseline snapshot
            if not live and baseline:
                from hookline.services import bundle_to_snapshot

                base_bundle = collect_niche(niche, live=False, fixture_path=baseline)
                bundle_to_snapshot(session, wl, base_bundle)

        diff, snap = run_watch_diff(
            session,
            wl,
            current_fixture=None if live else current_fixture,
            live=live,
        )
        out_dir = Path(out)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "diff.json").write_text(diff.model_dump_json(indent=2), encoding="utf-8")
        (out_dir / "diff.md").write_text(watch_diff_to_markdown(diff), encoding="utf-8")

        table = Table(title="Emerging Topics")
        table.add_column("Topic")
        for t in diff.emerging_topics:
            table.add_row(t)
        console.print(table)
        console.print(f"New questions: {len(diff.new_questions)}")
        console.print(f"Snapshot id={snap.id} → {out_dir.resolve()}")


@app.command("serve")
def serve_cmd(
    host: Optional[str] = typer.Option(None, "--host"),
    port: Optional[int] = typer.Option(None, "--port"),
    reload: bool = typer.Option(False, "--reload"),
) -> None:
    """Start the FastAPI server (API + SPA)."""
    settings = get_settings()
    reset_engine()
    engine = get_engine(settings)
    Base.metadata.create_all(engine)
    uvicorn.run(
        "hookline.api.app:app",
        host=host or settings.host,
        port=port or settings.port,
        reload=reload,
        log_level=settings.log_level.lower(),
    )


@app.command("worker")
def worker_cmd(
    once: bool = typer.Option(False, "--once", help="Process one queued job and exit"),
    poll: float = typer.Option(2.0, "--poll", help="Seconds between polls"),
) -> None:
    """Background worker for brief/watch jobs."""
    import time

    settings = get_settings()
    reset_engine()
    engine = get_engine(settings)
    Base.metadata.create_all(engine)
    console.print("[bold]Hookline worker[/bold] started")
    while True:
        with session_scope(settings) as session:
            job = (
                session.query(BackgroundJob)
                .filter(BackgroundJob.status == JobStatus.queued.value)
                .order_by(BackgroundJob.created_at.asc())
                .first()
            )
            if job:
                console.print(f"Processing job {job.id} ({job.job_type})")
                process_job(session, job)
                console.print(f"→ {job.status}")
                if once:
                    break
            elif once:
                console.print("No queued jobs")
                break
        if once:
            break
        time.sleep(poll)


if __name__ == "__main__":
    app()
