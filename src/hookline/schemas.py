"""Shared Pydantic schemas for briefs, sources, and API DTOs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

DataMode = Literal["fixture", "live"]
IdeaStage = Literal["backlog", "scripted", "filming", "published", "archived"]
ExportFormat = Literal["md", "json", "html"]


class Citation(BaseModel):
    source_id: str
    platform: str
    title: str | None = None
    url: str | None = None
    quote: str | None = None
    timestamp_sec: float | None = None
    author: str | None = None


class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str


class HookSlice(BaseModel):
    start: float = 0.0
    end: float = 30.0
    text: str
    segments: list[TranscriptSegment] = Field(default_factory=list)
    structure: list[str] = Field(default_factory=list)


class VideoItem(BaseModel):
    id: str
    title: str
    url: str
    channel: str | None = None
    channel_url: str | None = None
    published_at: str | None = None
    duration_sec: int | None = None
    views: int | None = None
    likes: int | None = None
    comments: int | None = None
    description: str | None = None
    transcript_segments: list[TranscriptSegment] = Field(default_factory=list)
    hook: HookSlice | None = None
    audio_path: str | None = None
    captions_path: str | None = None


class SocialPost(BaseModel):
    id: str
    platform: Literal["reddit", "x", "twitter", "web"]
    title: str | None = None
    url: str | None = None
    author: str | None = None
    published_at: str | None = None
    body: str
    score: int | None = None
    comments: int | None = None
    subreddit: str | None = None


class NicheBundle(BaseModel):
    niche: str
    channel_url: str | None = None
    data_mode: DataMode = "fixture"
    collected_at: str
    videos: list[VideoItem] = Field(default_factory=list)
    reddit: list[SocialPost] = Field(default_factory=list)
    x_posts: list[SocialPost] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)


class RuleScore(BaseModel):
    rule_id: str
    label: str
    score: float
    max_score: float = 1.0
    evidence: str | None = None
    skill: str


class PackagingScore(BaseModel):
    video_id: str
    title: str
    overall: float
    rules: list[RuleScore]
    duration_sec: int | None = None
    hook_structure: list[str] = Field(default_factory=list)


class AudienceCluster(BaseModel):
    theme: str
    questions: list[str]
    pain_points: list[str]
    citations: list[Citation]


class VideoIdea(BaseModel):
    rank: int
    title: str
    thumbnail_concept: str
    hook_outline: str
    rationale: str
    score: float
    citations: list[Citation]


class GrowthBrief(BaseModel):
    id: str | None = None
    niche: str
    channel_url: str | None = None
    data_mode: DataMode
    generated_at: str
    audience_demand: list[AudienceCluster]
    packaging: list[PackagingScore]
    ideas: list[VideoIdea]
    sources: list[Citation]
    summary: str
    meta: dict[str, Any] = Field(default_factory=dict)


class WatchDiff(BaseModel):
    niche: str
    data_mode: DataMode
    previous_snapshot_id: str | None
    current_snapshot_id: str | None
    emerging_topics: list[str]
    new_questions: list[str]
    new_source_ids: list[str]
    removed_source_ids: list[str]
    citations: list[Citation] = Field(default_factory=list)


# --- API DTOs ---


class WorkspaceCreate(BaseModel):
    name: str
    description: str | None = None


class WorkspaceOut(BaseModel):
    id: str
    name: str
    description: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class WatchlistCreate(BaseModel):
    name: str
    niche_query: str
    channel_url: str | None = None
    fixture_path: str | None = None
    live: bool = False


class WatchlistOut(BaseModel):
    id: str
    workspace_id: str
    name: str
    niche_query: str
    channel_url: str | None
    fixture_path: str | None
    live: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class BriefCreateRequest(BaseModel):
    workspace_id: str
    niche: str
    channel_url: str | None = None
    live: bool = False
    fixture_path: str | None = "fixtures/sample_niche"


class IdeaCreate(BaseModel):
    workspace_id: str
    brief_id: str | None = None
    title: str
    thumbnail_concept: str | None = None
    hook_outline: str | None = None
    notes: str | None = None
    rank_score: float | None = None
    citations: list[dict[str, Any]] = Field(default_factory=list)
    stage: IdeaStage = "backlog"


class IdeaUpdate(BaseModel):
    title: str | None = None
    thumbnail_concept: str | None = None
    hook_outline: str | None = None
    notes: str | None = None
    stage: IdeaStage | None = None
    rank_score: float | None = None
    citations: list[dict[str, Any]] | None = None


class IdeaOut(BaseModel):
    id: str
    workspace_id: str
    brief_id: str | None
    stage: str
    title: str
    thumbnail_concept: str | None
    hook_outline: str | None
    notes: str | None
    rank_score: float | None
    citations: list
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class JobOut(BaseModel):
    id: str
    job_type: str
    status: str
    progress: int
    payload: dict
    result: dict | None
    error: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class IntegrationStatus(BaseModel):
    name: str
    ready: bool
    mode: str
    detail: str
    version_pin: str | None = None
