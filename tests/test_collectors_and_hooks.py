"""Collectors, hook slicing, Marketing Skills, citations."""

from __future__ import annotations

from hookline.analyze import build_brief, diff_snapshots
from hookline.collectors.fixtures import load_fixture_bundle
from hookline.marketing_skills import score_video_packaging
from hookline.schemas import TranscriptSegment
from hookline.transcribe import slice_hook_from_segments


def test_fixture_loader(fixture_niche):
    bundle = load_fixture_bundle(fixture_niche)
    assert bundle.data_mode == "fixture"
    assert bundle.meta.get("data_mode_label") == "FIXTURE / OFFLINE"
    assert len(bundle.videos) >= 5
    assert bundle.reddit and bundle.x_posts
    assert bundle.videos[0].hook is not None
    assert bundle.videos[0].hook.end <= 31


def test_hook_slicing_window():
    segments = [
        TranscriptSegment(start=0, end=3, text="Stop doing that."),
        TranscriptSegment(start=3, end=12, text="Why does this keep failing?"),
        TranscriptSegment(start=12, end=28, text="Here is the tip checklist."),
        TranscriptSegment(start=40, end=50, text="Later content outside hook."),
    ]
    hook = slice_hook_from_segments(segments)
    assert "Later content" not in hook.text
    assert hook.end <= 30
    assert "pattern-interrupt" in hook.structure or "curiosity-gap" in hook.structure


def test_marketing_skills_scores(fixture_niche):
    bundle = load_fixture_bundle(fixture_niche)
    pack = score_video_packaging(bundle.videos[0])
    assert 0 <= pack.overall <= 1
    rule_ids = {r.rule_id for r in pack.rules}
    assert "title_specificity" in rule_ids
    assert "hook_density" in rule_ids
    for r in pack.rules:
        assert r.skill
        assert 0 <= r.score <= 1


def test_brief_citations_integrity(fixture_niche):
    bundle = load_fixture_bundle(fixture_niche)
    brief = build_brief(bundle)
    assert brief.data_mode == "fixture"
    assert len(brief.ideas) >= 5
    assert brief.sources
    for idea in brief.ideas:
        assert idea.citations, f"idea missing citations: {idea.title}"
        for c in idea.citations:
            assert c.source_id
            assert c.platform
    for cluster in brief.audience_demand:
        for c in cluster.citations:
            assert c.source_id.startswith(("reddit:", "x:", "youtube:", "twitter:", "web:"))


def test_watch_diff_emerging(fixture_niche, fixture_delta):
    prev = load_fixture_bundle(fixture_niche)
    curr = load_fixture_bundle(fixture_delta)
    diff = diff_snapshots(prev, curr, previous_id="a", current_id="b")
    assert diff.data_mode == "fixture"
    assert diff.new_source_ids
    assert any("sf_ap_006" in s or "sf_ap_007" in s for s in diff.new_source_ids)
    assert diff.emerging_topics or diff.new_questions
    assert any(
        "light" in q.lower() or "patreon" in q.lower() or "foundry" in q.lower()
        for q in diff.new_questions
    ) or any(
        "light" in t.lower() or "patreon" in t.lower() or "foundry" in t.lower() or "vtt" in t.lower()
        for t in diff.emerging_topics
    )
