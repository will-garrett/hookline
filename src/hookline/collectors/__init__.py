"""Data collectors for YouTube, Reddit, X, and fixtures."""

from hookline.collectors.fixtures import load_fixture_bundle
from hookline.collectors.pipeline import collect_niche

__all__ = ["collect_niche", "load_fixture_bundle"]
