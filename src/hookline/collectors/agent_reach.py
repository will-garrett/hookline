"""Agent Reach live adapter (optional).

Upstream pin: Agent Reach v1.6.3 (commit aa2aaa64a202)
Install: `uv tool install https://github.com/Panniantong/Agent-Reach/archive/refs/tags/v1.6.3.zip`
Note: The PyPI package named `agent-reach` is NOT this project (per upstream llms.txt).

Invokes the `agent-reach` CLI with JSON output:
  agent-reach youtube search <query>
  agent-reach reddit search <query>
  agent-reach twitter search <query>
"""

from __future__ import annotations

import json
import shutil
import subprocess
from typing import Any

from hookline.config import Settings, get_settings
from hookline.logging_setup import get_logger
from hookline.schemas import SocialPost, VideoItem

log = get_logger("hookline.agent_reach")

AGENT_REACH_PIN = "v1.6.3 (aa2aaa64a202)"


def agent_reach_available(settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    return shutil.which(settings.agent_reach_bin) is not None


def _run(settings: Settings, args: list[str], timeout: int = 120) -> dict[str, Any] | None:
    cmd = [settings.agent_reach_bin, *args]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.warning("agent_reach_failed", cmd=cmd, error=str(exc))
        return None
    if proc.returncode != 0:
        log.warning(
            "agent_reach_nonzero",
            cmd=cmd,
            code=proc.returncode,
            stderr=proc.stderr[:500],
        )
        return None
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        # Some versions print non-JSON banners; try last JSON object
        text = proc.stdout.strip()
        start = text.find("{")
        if start >= 0:
            try:
                return json.loads(text[start:])
            except json.JSONDecodeError:
                pass
        log.warning("agent_reach_bad_json", stdout=text[:300])
        return None


def _items(payload: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not payload or not payload.get("ok"):
        return []
    items = payload.get("items") or []
    return items if isinstance(items, list) else []


def search_youtube(query: str, settings: Settings | None = None, limit: int = 10) -> list[VideoItem]:
    settings = settings or get_settings()
    if not agent_reach_available(settings):
        return []
    payload = _run(settings, ["youtube", "search", query, "--limit", str(limit)])
    videos: list[VideoItem] = []
    for item in _items(payload)[:limit]:
        vid = str(item.get("id") or item.get("video_id") or item.get("url") or "")
        if not vid:
            continue
        videos.append(
            VideoItem(
                id=vid,
                title=str(item.get("title") or "Untitled"),
                url=str(item.get("url") or f"https://www.youtube.com/watch?v={vid}"),
                channel=item.get("channel") or item.get("author"),
                channel_url=item.get("channel_url"),
                published_at=item.get("published_at") or item.get("published"),
                duration_sec=item.get("duration") or item.get("duration_sec"),
                views=item.get("views") or item.get("view_count"),
                description=item.get("description"),
            )
        )
    return videos


def search_reddit(query: str, settings: Settings | None = None, limit: int = 15) -> list[SocialPost]:
    settings = settings or get_settings()
    if not agent_reach_available(settings):
        return []
    payload = _run(settings, ["reddit", "search", query, "--limit", str(limit)])
    posts: list[SocialPost] = []
    for item in _items(payload)[:limit]:
        posts.append(
            SocialPost(
                id=str(item.get("id") or item.get("url") or len(posts)),
                platform="reddit",
                title=item.get("title"),
                url=item.get("url"),
                author=item.get("author"),
                published_at=item.get("published_at") or item.get("created"),
                body=str(item.get("body") or item.get("selftext") or item.get("title") or ""),
                score=item.get("score"),
                comments=item.get("comments") or item.get("num_comments"),
                subreddit=item.get("subreddit"),
            )
        )
    return posts


def search_x(query: str, settings: Settings | None = None, limit: int = 15) -> list[SocialPost]:
    """Search X/Twitter via Agent Reach experimental twitter channel."""
    settings = settings or get_settings()
    if not agent_reach_available(settings):
        return []
    payload = _run(settings, ["twitter", "search", query, "--limit", str(limit)])
    posts: list[SocialPost] = []
    for item in _items(payload)[:limit]:
        posts.append(
            SocialPost(
                id=str(item.get("id") or item.get("url") or len(posts)),
                platform="x",
                title=None,
                url=item.get("url"),
                author=item.get("author") or item.get("user"),
                published_at=item.get("published_at") or item.get("created"),
                body=str(item.get("text") or item.get("body") or ""),
                score=item.get("likes") or item.get("score"),
                comments=item.get("replies") or item.get("comments"),
            )
        )
    return posts


def status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    available = agent_reach_available(settings)
    return {
        "name": "Agent Reach",
        "ready": available,
        "mode": "live" if available else "unavailable",
        "detail": (
            f"CLI `{settings.agent_reach_bin}` found"
            if available
            else "Install from GitHub tag v1.6.3 (PyPI name is a different project)"
        ),
        "version_pin": AGENT_REACH_PIN,
    }
