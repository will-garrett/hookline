"""Hybrid knowledge store: optional Quivr + local SQLite FTS5 / PostgreSQL fallback.

Upstream Quivr: The-Vibe-Company/quivr v2.29.1 (HEAD f3db60624456)
Quivr is a Go engine with HTTP API — Hookline talks over HTTP when QUIVR_BASE_URL
is set. The Python `quivr-plugin-sdk` is for writing plugins, not search clients.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from hookline.config import Settings, get_settings
from hookline.db import get_engine
from hookline.logging_setup import get_logger
from hookline.schemas import NicheBundle

log = get_logger("hookline.store")

QUIVR_PIN = "The-Vibe-Company/quivr v2.29.1 (f3db60624456)"


def _knowledge_engine(settings: Settings) -> Engine:
    """Use a dedicated SQLite file (or shared Postgres) so FTS never locks the app DB."""
    if settings.is_sqlite:
        path = settings.storage_dir / "knowledge.db"
        path.parent.mkdir(parents=True, exist_ok=True)
        return create_engine(
            f"sqlite:///{path}",
            connect_args={"check_same_thread": False, "timeout": 30},
            future=True,
        )
    return get_engine(settings)


class LocalFTSStore:
    """Zero-infra fallback using SQLite FTS5 or PostgreSQL full-text search."""

    def __init__(self, engine: Engine | None = None, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.engine = engine or _knowledge_engine(self.settings)
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with self.engine.begin() as conn:
            if self.settings.is_sqlite:
                conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS knowledge_docs (
                            id TEXT PRIMARY KEY,
                            niche TEXT,
                            platform TEXT,
                            title TEXT,
                            url TEXT,
                            body TEXT,
                            meta_json TEXT,
                            created_at TEXT DEFAULT CURRENT_TIMESTAMP
                        )
                        """
                    )
                )
                conn.execute(
                    text(
                        """
                        CREATE VIRTUAL TABLE IF NOT EXISTS knowledge_fts
                        USING fts5(id, niche, platform, title, body, content='knowledge_docs', content_rowid='rowid')
                        """
                    )
                )
            else:
                conn.execute(
                    text(
                        """
                        CREATE TABLE IF NOT EXISTS knowledge_docs (
                            id VARCHAR(64) PRIMARY KEY,
                            niche VARCHAR(500),
                            platform VARCHAR(50),
                            title TEXT,
                            url TEXT,
                            body TEXT,
                            meta_json JSONB,
                            created_at TIMESTAMPTZ DEFAULT NOW(),
                            search_vector TSVECTOR
                        )
                        """
                    )
                )

    def ingest_bundle(self, bundle: NicheBundle) -> int:
        count = 0
        docs: list[dict[str, Any]] = []
        for v in bundle.videos:
            body = " ".join(s.text for s in v.transcript_segments) or (v.description or "")
            docs.append(
                {
                    "id": f"yt:{v.id}",
                    "niche": bundle.niche,
                    "platform": "youtube",
                    "title": v.title,
                    "url": v.url,
                    "body": body,
                    "meta": {"views": v.views, "data_mode": bundle.data_mode},
                }
            )
        for p in bundle.reddit + bundle.x_posts:
            docs.append(
                {
                    "id": f"{p.platform}:{p.id}",
                    "niche": bundle.niche,
                    "platform": p.platform,
                    "title": p.title or "",
                    "url": p.url or "",
                    "body": p.body,
                    "meta": {"score": p.score, "data_mode": bundle.data_mode},
                }
            )
        with self.engine.begin() as conn:
            for doc in docs:
                if self.settings.is_sqlite:
                    conn.execute(
                        text(
                            """
                            INSERT OR REPLACE INTO knowledge_docs
                            (id, niche, platform, title, url, body, meta_json)
                            VALUES (:id, :niche, :platform, :title, :url, :body, :meta_json)
                            """
                        ),
                        {
                            **{k: doc[k] for k in ("id", "niche", "platform", "title", "url", "body")},
                            "meta_json": json.dumps(doc["meta"]),
                        },
                    )
                    try:
                        conn.execute(
                            text("DELETE FROM knowledge_fts WHERE id = :id"),
                            {"id": doc["id"]},
                        )
                    except Exception:  # noqa: BLE001
                        pass
                    conn.execute(
                        text(
                            """
                            INSERT INTO knowledge_fts(id, niche, platform, title, body)
                            VALUES (:id, :niche, :platform, :title, :body)
                            """
                        ),
                        {
                            "id": doc["id"],
                            "niche": doc["niche"],
                            "platform": doc["platform"],
                            "title": doc["title"],
                            "body": doc["body"],
                        },
                    )
                else:
                    conn.execute(
                        text(
                            """
                            INSERT INTO knowledge_docs
                            (id, niche, platform, title, url, body, meta_json, search_vector)
                            VALUES (
                              :id, :niche, :platform, :title, :url, :body,
                              CAST(:meta_json AS JSONB),
                              to_tsvector('english', coalesce(:title,'') || ' ' || coalesce(:body,''))
                            )
                            ON CONFLICT (id) DO UPDATE SET
                              body = EXCLUDED.body,
                              title = EXCLUDED.title,
                              search_vector = EXCLUDED.search_vector
                            """
                        ),
                        {
                            **{k: doc[k] for k in ("id", "niche", "platform", "title", "url", "body")},
                            "meta_json": json.dumps(doc["meta"]),
                        },
                    )
                count += 1
        return count

    def search(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        with self.engine.connect() as conn:
            if self.settings.is_sqlite:
                rows = conn.execute(
                    text(
                        """
                        SELECT d.id, d.niche, d.platform, d.title, d.url, d.body
                        FROM knowledge_fts f
                        JOIN knowledge_docs d ON d.id = f.id
                        WHERE knowledge_fts MATCH :q
                        LIMIT :limit
                        """
                    ),
                    {"q": query, "limit": limit},
                ).mappings()
            else:
                rows = conn.execute(
                    text(
                        """
                        SELECT id, niche, platform, title, url, body
                        FROM knowledge_docs
                        WHERE search_vector @@ plainto_tsquery('english', :q)
                        LIMIT :limit
                        """
                    ),
                    {"q": query, "limit": limit},
                ).mappings()
            return [dict(r) for r in rows]


class QuivrClient:
    """Optional live Quivr HTTP client."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def enabled(self) -> bool:
        return bool(self.settings.quivr_base_url)

    def ingest(self, documents: list[dict[str, Any]]) -> bool:
        if not self.enabled:
            return False
        headers = {}
        if self.settings.quivr_api_key:
            headers["Authorization"] = f"Bearer {self.settings.quivr_api_key}"
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.post(
                    f"{self.settings.quivr_base_url.rstrip('/')}/api/documents",
                    json={"documents": documents},
                    headers=headers,
                )
                return resp.status_code < 400
        except Exception as exc:  # noqa: BLE001
            log.warning("quivr_ingest_failed", error=str(exc))
            return False

    def search(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        if not self.enabled:
            return []
        headers = {}
        if self.settings.quivr_api_key:
            headers["Authorization"] = f"Bearer {self.settings.quivr_api_key}"
        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(
                    f"{self.settings.quivr_base_url.rstrip('/')}/api/search",
                    params={"q": query, "limit": limit},
                    headers=headers,
                )
                if resp.status_code >= 400:
                    return []
                data = resp.json()
                return data.get("results") or data.get("hits") or []
        except Exception as exc:  # noqa: BLE001
            log.warning("quivr_search_failed", error=str(exc))
            return []


class KnowledgeStore:
    """Facade: try Quivr, always keep local FTS as continuous watch store."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.local = LocalFTSStore(settings=self.settings)
        self.quivr = QuivrClient(settings=self.settings)

    def ingest_bundle(self, bundle: NicheBundle) -> dict[str, Any]:
        local_count = self.local.ingest_bundle(bundle)
        quivr_ok = False
        if self.quivr.enabled:
            docs = [
                {
                    "id": f"yt:{v.id}",
                    "title": v.title,
                    "content": " ".join(s.text for s in v.transcript_segments)
                    or (v.description or ""),
                    "url": v.url,
                }
                for v in bundle.videos
            ]
            quivr_ok = self.quivr.ingest(docs)
        return {"local": local_count, "quivr": quivr_ok}

    def search(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        if self.quivr.enabled:
            hits = self.quivr.search(query, limit=limit)
            if hits:
                return hits
        return self.local.search(query, limit=limit)


def status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    quivr = QuivrClient(settings)
    return {
        "name": "Quivr + local FTS",
        "ready": True,
        "mode": "quivr+local" if quivr.enabled else "local-fts",
        "detail": (
            f"Quivr at {settings.quivr_base_url} + local FTS fallback"
            if quivr.enabled
            else "Local SQLite FTS5 / PostgreSQL search (Quivr optional via QUIVR_BASE_URL)"
        ),
        "version_pin": QUIVR_PIN,
    }
