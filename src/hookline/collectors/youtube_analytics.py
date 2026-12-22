"""YouTube Analytics OAuth — documented abstract interface & stub.

Not required to run Hookline. CTR, retention, and impressions will plug in here
once OAuth credentials are provided. Status is exposed via /api/v1/status and
the Integrations UI.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from hookline.config import Settings, get_settings

YOUTUBE_ANALYTICS_PIN = "Google YouTube Analytics API v2 (OAuth stub)"


class YouTubeAnalyticsClient(ABC):
    """Future interface for channel-owner analytics."""

    @abstractmethod
    def get_video_metrics(self, video_ids: list[str]) -> list[dict[str, Any]]:
        """Return CTR, average view percentage, impressions per video."""

    @abstractmethod
    def get_traffic_sources(self, video_id: str) -> list[dict[str, Any]]:
        """Return traffic source breakdown for a video."""


class StubYouTubeAnalyticsClient(YouTubeAnalyticsClient):
    """Transparent stub — always empty until OAuth is wired."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @property
    def configured(self) -> bool:
        return bool(
            self.settings.youtube_analytics_client_id
            and self.settings.youtube_analytics_client_secret
            and self.settings.youtube_analytics_refresh_token
        )

    def get_video_metrics(self, video_ids: list[str]) -> list[dict[str, Any]]:
        return []

    def get_traffic_sources(self, video_id: str) -> list[dict[str, Any]]:
        return []


def status(settings: Settings | None = None) -> dict[str, Any]:
    client = StubYouTubeAnalyticsClient(settings)
    return {
        "name": "YouTube Analytics OAuth",
        "ready": False,
        "mode": "stub",
        "detail": (
            "OAuth credentials present but Analytics client is a stub "
            "(CTR/retention/impressions not yet implemented)"
            if client.configured
            else "Not required to run — abstract stub only. Set YOUTUBE_ANALYTICS_* for future use."
        ),
        "version_pin": YOUTUBE_ANALYTICS_PIN,
    }
