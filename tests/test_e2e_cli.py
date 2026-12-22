"""End-to-end fixture brief & watch via library (mirrors CLI)."""

from __future__ import annotations

from pathlib import Path

from hookline.db import Base, get_engine, session_scope
from hookline.report import write_brief_exports
from hookline.services import ensure_default_workspace, generate_and_store_brief, run_watch_diff
from hookline.models import Watchlist
from hookline.collectors.pipeline import collect_niche
from hookline.services import bundle_to_snapshot


def test_e2e_brief_exports(tmp_db, fixture_niche, tmp_path):
    out = tmp_path / "demo"
    with session_scope(tmp_db) as session:
        ws = ensure_default_workspace(session)
        row, brief, _ = generate_and_store_brief(
            session,
            workspace_id=ws.id,
            niche="Starfinder actual play tips",
            live=False,
            fixture_path=str(fixture_niche),
            out_dir=out,
        )
        assert row.id
        assert brief.data_mode == "fixture"
    assert (out / "brief.json").exists()
    assert (out / "brief.md").exists()
    md = (out / "brief.md").read_text(encoding="utf-8")
    assert "Starfinder" in md
    assert "Citations" in md or "source" in md.lower()
    js = (out / "brief.json").read_text(encoding="utf-8")
    assert '"data_mode": "fixture"' in js


def test_e2e_watch_diff(tmp_db, fixture_niche, fixture_delta, tmp_path):
    with session_scope(tmp_db) as session:
        ws = ensure_default_workspace(session)
        wl = Watchlist(
            workspace_id=ws.id,
            name="SF watch",
            niche_query="Starfinder actual play tips",
            fixture_path=str(fixture_niche),
            live=False,
        )
        session.add(wl)
        session.flush()
        bundle_to_snapshot(session, wl, collect_niche("Starfinder actual play tips", fixture_path=fixture_niche))
        diff, snap = run_watch_diff(session, wl, current_fixture=str(fixture_delta), live=False)
        assert snap.id
        assert diff.new_source_ids
        assert diff.emerging_topics or diff.new_questions
