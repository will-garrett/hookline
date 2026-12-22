"""FastAPI REST, auth, exports, Alembic."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient


def test_health_and_ready(client: TestClient):
    assert client.get("/healthz").json()["status"] == "ok"
    assert client.get("/readyz").json()["status"] == "ready"


def test_status_integrations(client: TestClient):
    data = client.get("/api/v1/status").json()
    assert data["app"] == "hookline"
    assert "youtube_analytics_note" in data
    names = {i["name"] for i in data["integrations"]}
    assert "Agent Reach" in names
    assert "faster-whisper" in names
    assert "Marketing Skills" in names
    assert "YouTube Analytics OAuth" in names


def test_brief_generate_export_and_ideas(client: TestClient, fixture_niche: Path):
    ws = client.get("/api/v1/workspaces").json()[0]
    resp = client.post(
        "/api/v1/briefs/generate",
        json={
            "workspace_id": ws["id"],
            "niche": "Starfinder actual play tips",
            "live": False,
            "fixture_path": str(fixture_niche),
        },
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["data_mode"] == "fixture"
    brief_id = body["id"]
    assert len(body["payload"]["ideas"]) >= 5

    md = client.get(f"/api/v1/briefs/{brief_id}/export?format=md")
    assert md.status_code == 200
    assert "FIXTURE" in md.text or "fixture" in md.text.lower()
    assert "Audience Demand" in md.text

    js = client.get(f"/api/v1/briefs/{brief_id}/export?format=json")
    assert js.status_code == 200
    assert js.json()["sources"]

    html = client.get(f"/api/v1/briefs/{brief_id}/export?format=html")
    assert html.status_code == 200
    assert "Hookline" in html.text

    idea = body["payload"]["ideas"][0]
    created = client.post(
        "/api/v1/ideas",
        json={
            "workspace_id": ws["id"],
            "brief_id": brief_id,
            "title": idea["title"],
            "thumbnail_concept": idea["thumbnail_concept"],
            "hook_outline": idea["hook_outline"],
            "citations": idea["citations"],
            "stage": "backlog",
        },
    )
    assert created.status_code == 200
    idea_id = created.json()["id"]
    patched = client.patch(f"/api/v1/ideas/{idea_id}", json={"stage": "scripted"})
    assert patched.json()["stage"] == "scripted"


def test_watch_diff_api(client: TestClient, fixture_niche: Path, fixture_delta: Path):
    ws = client.get("/api/v1/workspaces").json()[0]
    wl = client.post(
        f"/api/v1/watchlists?workspace_id={ws['id']}",
        json={
            "name": "SF",
            "niche_query": "Starfinder actual play tips",
            "fixture_path": str(fixture_niche),
            "live": False,
        },
    ).json()
    # Seed baseline
    from hookline.collectors.fixtures import load_fixture_bundle
    from hookline.db import session_scope
    from hookline.models import Watchlist
    from hookline.services import bundle_to_snapshot

    with session_scope() as session:
        row = session.get(Watchlist, wl["id"])
        bundle_to_snapshot(session, row, load_fixture_bundle(fixture_niche))

    diff = client.post(
        f"/api/v1/watchlists/{wl['id']}/diff",
        params={"fixture_path": str(fixture_delta)},
    )
    assert diff.status_code == 200, diff.text
    payload = diff.json()["diff"]
    assert payload["new_source_ids"]
    signals = client.get(f"/api/v1/signals?workspace_id={ws['id']}").json()
    assert signals


def test_auth_enforced_when_token_set(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'auth.db'}")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("HOOKLINE_ENV", "staging")
    monkeypatch.setenv("API_AUTH_TOKEN", "secret-token")

    from hookline.api.app import create_app
    from hookline.config import get_settings
    from hookline.db import Base, get_engine, reset_engine

    get_settings.cache_clear()
    reset_engine()
    settings = get_settings()
    Base.metadata.create_all(get_engine(settings))
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get("/api/v1/status").status_code == 401
        ok = client.get(
            "/api/v1/status",
            headers={"Authorization": "Bearer secret-token"},
        )
        assert ok.status_code == 200
    reset_engine()
    get_settings.cache_clear()


def test_alembic_upgrade(tmp_path, monkeypatch):
    db = tmp_path / "alembic.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db}")
    monkeypatch.setenv("HOOKLINE_ENV", "local")
    from hookline.config import get_settings
    from hookline.db import reset_engine

    get_settings.cache_clear()
    reset_engine()
    root = Path(__file__).resolve().parents[1]
    cfg = Config(str(root / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    # Force settings URL via env already set
    command.upgrade(cfg, "head")
    assert db.exists()
