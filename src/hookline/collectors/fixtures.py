"""Deterministic offline fixture loader."""

from __future__ import annotations

import json
from pathlib import Path

from hookline.schemas import HookSlice, NicheBundle, SocialPost, TranscriptSegment, VideoItem
from hookline.transcribe import slice_hook_from_segments


def _resolve_fixture_dir(path: str | Path) -> Path:
    p = Path(path)
    if not p.is_absolute():
        # Prefer CWD, then repo root relative to this file
        candidates = [
            Path.cwd() / p,
            Path(__file__).resolve().parents[3] / p,
        ]
        for c in candidates:
            if c.exists():
                return c
    if not p.exists():
        raise FileNotFoundError(f"Fixture path not found: {path}")
    return p


def load_fixture_bundle(fixture_path: str | Path) -> NicheBundle:
    root = _resolve_fixture_dir(fixture_path)
    meta_path = root / "meta.json"
    videos_path = root / "videos.json"
    reddit_path = root / "reddit.json"
    x_path = root / "x_posts.json"
    transcripts_dir = root / "transcripts"

    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    videos_raw = json.loads(videos_path.read_text(encoding="utf-8")) if videos_path.exists() else []
    reddit_raw = json.loads(reddit_path.read_text(encoding="utf-8")) if reddit_path.exists() else []
    x_raw = json.loads(x_path.read_text(encoding="utf-8")) if x_path.exists() else []

    videos: list[VideoItem] = []
    for v in videos_raw:
        segments: list[TranscriptSegment] = []
        tx_file = transcripts_dir / f"{v['id']}.json"
        if tx_file.exists():
            tx = json.loads(tx_file.read_text(encoding="utf-8"))
            segments = [TranscriptSegment(**s) for s in tx.get("segments", [])]
        elif v.get("transcript_segments"):
            segments = [TranscriptSegment(**s) for s in v["transcript_segments"]]

        hook = None
        if segments:
            hook = slice_hook_from_segments(segments)
        elif v.get("hook"):
            hook = HookSlice(**v["hook"])

        videos.append(
            VideoItem(
                id=v["id"],
                title=v["title"],
                url=v["url"],
                channel=v.get("channel"),
                channel_url=v.get("channel_url"),
                published_at=v.get("published_at"),
                duration_sec=v.get("duration_sec"),
                views=v.get("views"),
                likes=v.get("likes"),
                comments=v.get("comments"),
                description=v.get("description"),
                transcript_segments=segments,
                hook=hook,
                audio_path=v.get("audio_path"),
                captions_path=str(tx_file) if tx_file.exists() else v.get("captions_path"),
            )
        )

    reddit = [SocialPost(**{**p, "platform": p.get("platform", "reddit")}) for p in reddit_raw]
    x_posts = [
        SocialPost(**{**p, "platform": p.get("platform", "x")}) for p in x_raw
    ]

    return NicheBundle(
        niche=meta.get("niche", "unknown niche"),
        channel_url=meta.get("channel_url"),
        data_mode="fixture",
        collected_at=meta.get("collected_at", "1970-01-01T00:00:00Z"),
        videos=videos,
        reddit=reddit,
        x_posts=x_posts,
        meta={
            **meta,
            "fixture_path": str(root),
            "data_mode_label": "FIXTURE / OFFLINE",
        },
    )
