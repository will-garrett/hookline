"""Shared pytest fixtures."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Ensure deterministic local env before importing app modules
os.environ["HOOKLINE_ENV"] = "local"
os.environ["API_AUTH_TOKEN"] = ""
os.environ.pop("YOUTUBE_API_KEY", None)

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture()
def tmp_db(tmp_path, monkeypatch):
    db = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db}")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.setenv("HOOKLINE_ENV", "local")
    monkeypatch.delenv("API_AUTH_TOKEN", raising=False)

    from hookline.config import get_settings
    from hookline.db import Base, get_engine, reset_engine

    get_settings.cache_clear()
    reset_engine()
    settings = get_settings()
    engine = get_engine(settings)
    Base.metadata.create_all(engine)
    yield settings
    reset_engine()
    get_settings.cache_clear()


@pytest.fixture()
def client(tmp_db):
    from hookline.api.app import create_app

    app = create_app(tmp_db)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def fixture_niche() -> Path:
    return REPO / "fixtures" / "sample_niche"


@pytest.fixture()
def fixture_delta() -> Path:
    return REPO / "fixtures" / "sample_niche_delta"
