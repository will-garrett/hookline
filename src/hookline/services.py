"""Application services: briefs, watch diffs, default workspace."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from hookline.analyze import build_brief, diff_snapshots
from hookline.collectors.pipeline import collect_niche
from hookline.models import (
    BackgroundJob,
    Brief,
    Idea,
    IdeaStage,
    JobStatus,
    Snapshot,
    SourceItem,
    Watchlist,
    Workspace,
)
from hookline.report import brief_to_html, brief_to_json, brief_to_markdown, write_brief_exports
from hookline.schemas import GrowthBrief, NicheBundle, WatchDiff
from hookline.store import KnowledgeStore


def ensure_default_workspace(session: Session, name: str = "Studio") -> Workspace:
    ws = session.query(Workspace).filter(Workspace.name == name).first()
    if ws:
        return ws
    ws = Workspace(name=name, description="Default Hookline workspace")
    session.add(ws)
    session.flush()
    return ws


def persist_brief(session: Session, workspace_id: str, brief: GrowthBrief, fixture_path: str | None) -> Brief:
    row = Brief(
        workspace_id=workspace_id,
        niche_query=brief.niche,
        channel_url=brief.channel_url,
        data_mode=brief.data_mode,
        fixture_path=fixture_path,
        title=f"Brief: {brief.niche}",
        summary=brief.summary,
        payload=brief.model_dump(),
        markdown=brief_to_markdown(brief),
        html=brief_to_html(brief),
    )
    session.add(row)
    session.flush()
    brief.id = row.id
    row.payload = brief.model_dump()
    return row


def generate_and_store_brief(
    session: Session,
    *,
    workspace_id: str,
    niche: str,
    channel_url: str | None = None,
    live: bool = False,
    fixture_path: str | None = "fixtures/sample_niche",
    out_dir: str | Path | None = None,
) -> tuple[Brief, GrowthBrief, NicheBundle]:
    bundle = collect_niche(
        niche,
        channel_url=channel_url,
        live=live,
        fixture_path=fixture_path,
    )
    KnowledgeStore().ingest_bundle(bundle)
    brief = build_brief(bundle)
    row = persist_brief(session, workspace_id, brief, fixture_path if not live else None)
    if out_dir:
        write_brief_exports(brief, out_dir)
    return row, brief, bundle


def bundle_to_snapshot(
    session: Session,
    watchlist: Watchlist,
    bundle: NicheBundle,
    *,
    emerging: list | None = None,
    new_questions: list | None = None,
) -> Snapshot:
    snap = Snapshot(
        watchlist_id=watchlist.id,
        data_mode=bundle.data_mode,
        payload=bundle.model_dump(),
        emerging_topics=emerging or [],
        new_questions=new_questions or [],
    )
    session.add(snap)
    session.flush()
    for v in bundle.videos:
        session.add(
            SourceItem(
                snapshot_id=snap.id,
                external_id=f"youtube:{v.id}",
                platform="youtube",
                title=v.title,
                url=v.url,
                author=v.channel,
                published_at=v.published_at,
                metrics={"views": v.views, "likes": v.likes},
                body=v.description,
                raw=v.model_dump(),
            )
        )
    for p in bundle.reddit + bundle.x_posts:
        session.add(
            SourceItem(
                snapshot_id=snap.id,
                external_id=f"{p.platform}:{p.id}",
                platform=p.platform,
                title=p.title,
                url=p.url,
                author=p.author,
                published_at=p.published_at,
                metrics={"score": p.score, "comments": p.comments},
                body=p.body,
                raw=p.model_dump(),
            )
        )
    session.flush()
    return snap


def run_watch_diff(
    session: Session,
    watchlist: Watchlist,
    *,
    current_fixture: str | Path | None = None,
    live: bool | None = None,
) -> tuple[WatchDiff, Snapshot]:
    use_live = watchlist.live if live is None else live
    fixture = current_fixture or watchlist.fixture_path or "fixtures/sample_niche"
    current = collect_niche(
        watchlist.niche_query,
        channel_url=watchlist.channel_url,
        live=use_live,
        fixture_path=None if use_live else fixture,
    )
    previous_row = (
        session.query(Snapshot)
        .filter(Snapshot.watchlist_id == watchlist.id)
        .order_by(Snapshot.created_at.desc())
        .first()
    )
    previous_bundle = (
        NicheBundle.model_validate(previous_row.payload) if previous_row else None
    )
    if previous_bundle is None:
        # First snapshot — seed then compare against empty-ish prior by using same minus delta logic:
        # treat as no emerging if first run with identical content; still store snapshot.
        empty = NicheBundle(
            niche=current.niche,
            channel_url=current.channel_url,
            data_mode=current.data_mode,
            collected_at="1970-01-01T00:00:00Z",
            videos=[],
            reddit=[],
            x_posts=[],
            meta={},
        )
        previous_bundle = empty

    diff = diff_snapshots(
        previous_bundle,
        current,
        previous_id=previous_row.id if previous_row else None,
        current_id=None,
    )
    snap = bundle_to_snapshot(
        session,
        watchlist,
        current,
        emerging=diff.emerging_topics,
        new_questions=diff.new_questions,
    )
    diff.current_snapshot_id = snap.id
    KnowledgeStore().ingest_bundle(current)
    return diff, snap


def save_idea_from_brief(
    session: Session,
    workspace_id: str,
    brief_id: str | None,
    idea_payload: dict,
) -> Idea:
    idea = Idea(
        workspace_id=workspace_id,
        brief_id=brief_id,
        stage=IdeaStage.backlog.value,
        title=idea_payload["title"],
        thumbnail_concept=idea_payload.get("thumbnail_concept"),
        hook_outline=idea_payload.get("hook_outline"),
        notes=idea_payload.get("rationale") or idea_payload.get("notes"),
        rank_score=idea_payload.get("score") or idea_payload.get("rank_score"),
        citations=idea_payload.get("citations") or [],
    )
    session.add(idea)
    session.flush()
    return idea


def enqueue_job(session: Session, job_type: str, payload: dict) -> BackgroundJob:
    job = BackgroundJob(job_type=job_type, status=JobStatus.queued.value, payload=payload)
    session.add(job)
    session.flush()
    return job


def process_job(session: Session, job: BackgroundJob) -> BackgroundJob:
    job.status = JobStatus.running.value
    job.started_at = datetime.now(timezone.utc)
    job.progress = 10
    session.flush()
    try:
        if job.job_type == "brief":
            p = job.payload
            row, brief, _bundle = generate_and_store_brief(
                session,
                workspace_id=p["workspace_id"],
                niche=p["niche"],
                channel_url=p.get("channel_url"),
                live=bool(p.get("live")),
                fixture_path=p.get("fixture_path") or "fixtures/sample_niche",
                out_dir=p.get("out_dir"),
            )
            job.result = {"brief_id": row.id, "summary": brief.summary, "data_mode": brief.data_mode}
            job.progress = 100
        elif job.job_type == "watch":
            wl = session.get(Watchlist, job.payload["watchlist_id"])
            if not wl:
                raise ValueError("watchlist not found")
            diff, snap = run_watch_diff(
                session,
                wl,
                current_fixture=job.payload.get("fixture_path"),
                live=job.payload.get("live"),
            )
            job.result = {"snapshot_id": snap.id, "diff": diff.model_dump()}
            job.progress = 100
        else:
            raise ValueError(f"Unknown job type: {job.job_type}")
        job.status = JobStatus.succeeded.value
        job.finished_at = datetime.now(timezone.utc)
    except Exception as exc:  # noqa: BLE001
        job.status = JobStatus.failed.value
        job.error = str(exc)
        job.finished_at = datetime.now(timezone.utc)
    session.flush()
    return job
