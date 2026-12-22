"""Collect niche data in fixture or live mode."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from hookline.collectors import agent_reach, youtube_api
from hookline.collectors.fixtures import load_fixture_bundle
from hookline.config import Settings, get_settings
from hookline.schemas import NicheBundle, VideoItem
from hookline.transcribe import enrich_video_transcript


def collect_niche(
    niche: str,
    *,
    channel_url: str | None = None,
    live: bool = False,
    fixture_path: str | Path | None = "fixtures/sample_niche",
    settings: Settings | None = None,
) -> NicheBundle:
    settings = settings or get_settings()
    if not live:
        if not fixture_path:
            raise ValueError("fixture_path is required when live=False")
        bundle = load_fixture_bundle(fixture_path)
        # Allow override of niche label for CLI demos
        if niche:
            bundle.niche = niche
        if channel_url:
            bundle.channel_url = channel_url
        return bundle

    videos: list[VideoItem] = []
    # Prefer YouTube Data API when keyed; fall back to Agent Reach
    if youtube_api.youtube_api_available(settings):
        videos = youtube_api.search_videos(niche, settings=settings)
    if not videos and agent_reach.agent_reach_available(settings):
        videos = agent_reach.search_youtube(niche, settings=settings)

    for i, video in enumerate(videos):
        videos[i] = enrich_video_transcript(video, settings=settings)

    reddit = agent_reach.search_reddit(niche, settings=settings)
    x_posts = agent_reach.search_x(niche, settings=settings)

    return NicheBundle(
        niche=niche,
        channel_url=channel_url,
        data_mode="live",
        collected_at=datetime.now(timezone.utc).isoformat(),
        videos=videos,
        reddit=reddit,
        x_posts=x_posts,
        meta={
            "data_mode_label": "LIVE",
            "collectors": {
                "youtube_api": youtube_api.youtube_api_available(settings),
                "agent_reach": agent_reach.agent_reach_available(settings),
            },
        },
    )
