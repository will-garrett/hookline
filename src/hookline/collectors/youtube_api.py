"""YouTube Data API v3 optional adapter.

Pin: google-api-python-client>=2.154 (tested with 2.204.1)
Requires env: YOUTUBE_API_KEY
"""

from __future__ import annotations

from typing import Any

from hookline.config import Settings, get_settings
from hookline.logging_setup import get_logger
from hookline.schemas import VideoItem

log = get_logger("hookline.youtube_api")

YOUTUBE_API_PIN = "google-api-python-client 2.204.1 / YouTube Data API v3"


def youtube_api_available(settings: Settings | None = None) -> bool:
    settings = settings or get_settings()
    return bool(settings.youtube_api_key)


def _build_client(api_key: str):
    from googleapiclient.discovery import build

    return build("youtube", "v3", developerKey=api_key, cache_discovery=False)


def search_videos(query: str, settings: Settings | None = None, limit: int = 10) -> list[VideoItem]:
    settings = settings or get_settings()
    if not settings.youtube_api_key:
        return []
    try:
        youtube = _build_client(settings.youtube_api_key)
        search = (
            youtube.search()
            .list(q=query, part="snippet", type="video", maxResults=min(limit, 25), order="viewCount")
            .execute()
        )
        ids = [item["id"]["videoId"] for item in search.get("items", []) if item.get("id")]
        if not ids:
            return []
        details = (
            youtube.videos()
            .list(id=",".join(ids), part="snippet,statistics,contentDetails")
            .execute()
        )
    except Exception as exc:  # noqa: BLE001 — surface as empty live result
        log.warning("youtube_api_error", error=str(exc))
        return []

    videos: list[VideoItem] = []
    for item in details.get("items", []):
        snip = item.get("snippet", {})
        stats = item.get("statistics", {})
        content = item.get("contentDetails", {})
        videos.append(
            VideoItem(
                id=item["id"],
                title=snip.get("title", "Untitled"),
                url=f"https://www.youtube.com/watch?v={item['id']}",
                channel=snip.get("channelTitle"),
                channel_url=(
                    f"https://www.youtube.com/channel/{snip['channelId']}"
                    if snip.get("channelId")
                    else None
                ),
                published_at=snip.get("publishedAt"),
                duration_sec=_parse_duration(content.get("duration")),
                views=int(stats["viewCount"]) if stats.get("viewCount") else None,
                likes=int(stats["likeCount"]) if stats.get("likeCount") else None,
                comments=int(stats["commentCount"]) if stats.get("commentCount") else None,
                description=snip.get("description"),
            )
        )
    return videos


def _parse_duration(iso: str | None) -> int | None:
    """Parse ISO-8601 duration (PT#H#M#S) to seconds."""
    if not iso or not iso.startswith("PT"):
        return None
    import re

    match = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not match:
        return None
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def status(settings: Settings | None = None) -> dict[str, Any]:
    settings = settings or get_settings()
    ready = youtube_api_available(settings)
    return {
        "name": "YouTube Data API v3",
        "ready": ready,
        "mode": "live" if ready else "unavailable",
        "detail": "YOUTUBE_API_KEY configured" if ready else "Set YOUTUBE_API_KEY for live stats",
        "version_pin": YOUTUBE_API_PIN,
    }
