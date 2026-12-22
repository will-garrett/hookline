"""Audience demand clustering, packaging teardown, idea ranking, watch diffs."""

from __future__ import annotations

import hashlib
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Iterable

from hookline.marketing_skills import score_bundle
from hookline.schemas import (
    AudienceCluster,
    Citation,
    GrowthBrief,
    NicheBundle,
    SocialPost,
    VideoIdea,
    WatchDiff,
)

QUESTION_RE = re.compile(
    r"([^.!?\n]*\?|[^.!?\n]*(?:how do i|how can i|why does|what is|anyone know|help with)[^.!?\n]*)",
    re.IGNORECASE,
)

TOPIC_STOPWORDS = {
    "the",
    "a",
    "an",
    "and",
    "or",
    "to",
    "of",
    "in",
    "for",
    "on",
    "is",
    "it",
    "this",
    "that",
    "with",
    "my",
    "your",
    "you",
    "we",
    "i",
    "be",
    "as",
    "at",
    "from",
    "are",
    "was",
    "were",
    "have",
    "has",
    "just",
    "like",
    "about",
}


def _citation_from_social(post: SocialPost, quote: str | None = None) -> Citation:
    return Citation(
        source_id=f"{post.platform}:{post.id}",
        platform=post.platform,
        title=post.title,
        url=post.url,
        quote=(quote or post.body)[:280],
        author=post.author,
    )


def _citation_from_video(video, quote: str | None = None, ts: float | None = None) -> Citation:
    return Citation(
        source_id=f"youtube:{video.id}",
        platform="youtube",
        title=video.title,
        url=video.url,
        quote=(quote or (video.hook.text if video.hook else video.title) or "")[:280],
        timestamp_sec=ts if ts is not None else (0.0 if video.hook else None),
        author=video.channel,
    )


def extract_questions(text: str) -> list[str]:
    found: list[str] = []
    for match in QUESTION_RE.finditer(text):
        q = " ".join(match.group(0).strip().split())
        if len(q) >= 12:
            found.append(q[:240])
    return found


def _normalize_theme(text: str) -> str:
    tokens = [
        t
        for t in re.findall(r"[a-z0-9]+", text.lower())
        if t not in TOPIC_STOPWORDS and len(t) > 2
    ]
    if not tokens:
        return "general discussion"
    # Use top bigram-ish theme from first meaningful tokens
    return " ".join(tokens[:3])


def cluster_audience_demand(bundle: NicheBundle) -> list[AudienceCluster]:
    buckets: dict[str, dict] = defaultdict(
        lambda: {"questions": [], "pain_points": [], "citations": []}
    )

    social: Iterable[SocialPost] = list(bundle.reddit) + list(bundle.x_posts)
    for post in social:
        questions = extract_questions(post.body)
        if post.title:
            questions += extract_questions(post.title)
        cite = _citation_from_social(post)
        if not questions:
            theme = _normalize_theme(post.body or post.title or "discussion")
            buckets[theme]["pain_points"].append((post.body or "")[:180])
            buckets[theme]["citations"].append(cite)
            continue
        for q in questions:
            theme = _normalize_theme(q)
            buckets[theme]["questions"].append(q)
            buckets[theme]["citations"].append(
                _citation_from_social(post, quote=q)
            )

    # Mine unanswered angles from video comments proxies (descriptions)
    for video in bundle.videos:
        for q in extract_questions(video.description or ""):
            theme = _normalize_theme(q)
            buckets[theme]["questions"].append(q)
            buckets[theme]["citations"].append(_citation_from_video(video, quote=q))

    clusters: list[AudienceCluster] = []
    for theme, data in sorted(
        buckets.items(), key=lambda kv: len(kv[1]["questions"]) + len(kv[1]["pain_points"]), reverse=True
    ):
        # Dedupe
        questions = list(dict.fromkeys(data["questions"]))[:8]
        pains = list(dict.fromkeys(data["pain_points"]))[:6]
        cites = data["citations"][:8]
        if not questions and not pains:
            continue
        clusters.append(
            AudienceCluster(
                theme=theme.title(),
                questions=questions,
                pain_points=pains,
                citations=cites,
            )
        )
    return clusters[:8]


def generate_ideas(
    bundle: NicheBundle,
    clusters: list[AudienceCluster],
    packaging_scores: list,
) -> list[VideoIdea]:
    ideas: list[VideoIdea] = []
    avg_pack = (
        sum(p.overall for p in packaging_scores) / len(packaging_scores) if packaging_scores else 0.5
    )

    templates = [
        (
            "The {theme} Mistakes Killing Your {niche} Sessions",
            "Bold text overlay: '{theme} mistakes' with table clutter B-roll",
            "0–3s pattern interrupt naming the mistake → 3–10s stakes → 10–30s preview of the fix framework",
        ),
        (
            "How I Fixed {theme} in 30 Minutes (Starfinder AP)",
            "Split face + rules book; arrow pointing to the 'before/after'",
            "Cold open with failed take → curiosity gap question → promise the exact checklist",
        ),
        (
            "{theme}: What Top Channels Never Explain",
            "Thumbnail of competitor-style title with red 'MISSING' stamp",
            "Call out the packaging gap → show unanswered Reddit quote → outline the fill",
        ),
        (
            "Stop Doing {theme} Wrong — Do This Instead",
            "Stop-hand gesture + large contrasting keyword",
            "Pattern interrupt 'stop' → social proof cite → 3-beat fix outline",
        ),
        (
            "Unanswered: {theme} Questions From This Week's Thread",
            "Screenshot crop of Reddit/X quote with highlighter",
            "Read verbatim audience quote → reframe as episode promise → tip teaser",
        ),
        (
            "Packaging Audit: Why {theme} Titles Underperform",
            "Side-by-side title cards with score badges",
            "Show Marketing Skills score gap → rebuild title live → hook rewrite",
        ),
    ]

    niche_short = bundle.niche.split()[0].title() if bundle.niche else "Niche"
    for idx, cluster in enumerate(clusters[:6]):
        template = templates[idx % len(templates)]
        theme = cluster.theme
        title = template[0].format(theme=theme, niche=niche_short)
        citations = cluster.citations[:3]
        if not citations and bundle.videos:
            citations = [_citation_from_video(bundle.videos[0])]
        demand = len(cluster.questions) + len(cluster.pain_points)
        score = round(min(0.99, 0.45 + 0.08 * demand + 0.2 * (1 - abs(0.7 - avg_pack))), 3)
        ideas.append(
            VideoIdea(
                rank=idx + 1,
                title=title,
                thumbnail_concept=template[1].format(theme=theme),
                hook_outline=template[2],
                rationale=(
                    f"Addresses recurring demand around '{theme}' "
                    f"({len(cluster.questions)} questions) with packaging lift vs avg score {avg_pack:.2f}."
                ),
                score=score,
                citations=citations,
            )
        )

    # Ensure at least 5 ideas even with sparse clusters
    while len(ideas) < 5:
        n = len(ideas) + 1
        cite = (
            [_citation_from_video(bundle.videos[0])]
            if bundle.videos
            else [
                Citation(
                    source_id="fixture:meta",
                    platform="web",
                    title=bundle.niche,
                    quote=f"Niche query: {bundle.niche}",
                )
            ]
        )
        ideas.append(
            VideoIdea(
                rank=n,
                title=f"{bundle.niche}: Field Guide Part {n}",
                thumbnail_concept="Clean series card with part number and niche keyword",
                hook_outline="Series cold-open → what changed since last episode → one actionable tip",
                rationale="Series continuity idea to cover residual niche demand.",
                score=round(0.55 - 0.02 * n, 3),
                citations=cite,
            )
        )

    ideas.sort(key=lambda i: i.score, reverse=True)
    for i, idea in enumerate(ideas, start=1):
        idea.rank = i
    return ideas


def build_brief(bundle: NicheBundle) -> GrowthBrief:
    clusters = cluster_audience_demand(bundle)
    packaging = score_bundle(bundle.videos)
    ideas = generate_ideas(bundle, clusters, packaging)
    sources: list[Citation] = []
    for v in bundle.videos:
        sources.append(_citation_from_video(v))
    for p in bundle.reddit + bundle.x_posts:
        sources.append(_citation_from_social(p))

    # Deduplicate sources by source_id
    seen: set[str] = set()
    uniq_sources: list[Citation] = []
    for c in sources:
        if c.source_id in seen:
            continue
        seen.add(c.source_id)
        uniq_sources.append(c)

    summary = (
        f"{'FIXTURE / OFFLINE' if bundle.data_mode == 'fixture' else 'LIVE'} brief for "
        f"“{bundle.niche}”: {len(clusters)} audience clusters, {len(packaging)} packaging "
        f"teardowns, {len(ideas)} ranked ideas, {len(uniq_sources)} cited sources."
    )
    brief_id = hashlib.sha1(
        f"{bundle.niche}:{bundle.collected_at}:{bundle.data_mode}".encode()
    ).hexdigest()[:12]

    return GrowthBrief(
        id=brief_id,
        niche=bundle.niche,
        channel_url=bundle.channel_url,
        data_mode=bundle.data_mode,
        generated_at=datetime.now(timezone.utc).isoformat(),
        audience_demand=clusters,
        packaging=packaging,
        ideas=ideas,
        sources=uniq_sources,
        summary=summary,
        meta={
            "data_mode_label": bundle.meta.get(
                "data_mode_label",
                "FIXTURE / OFFLINE" if bundle.data_mode == "fixture" else "LIVE",
            ),
            "video_count": len(bundle.videos),
            "reddit_count": len(bundle.reddit),
            "x_count": len(bundle.x_posts),
        },
    )


def _source_ids(bundle: NicheBundle) -> set[str]:
    ids = {f"youtube:{v.id}" for v in bundle.videos}
    ids |= {f"{p.platform}:{p.id}" for p in bundle.reddit}
    ids |= {f"{p.platform}:{p.id}" for p in bundle.x_posts}
    return ids


def _topics(bundle: NicheBundle) -> Counter[str]:
    counter: Counter[str] = Counter()
    for cluster in cluster_audience_demand(bundle):
        counter[cluster.theme.lower()] += len(cluster.questions) + 1
    for v in bundle.videos:
        for token in re.findall(r"[a-z0-9]+", v.title.lower()):
            if token not in TOPIC_STOPWORDS and len(token) > 3:
                counter[token] += 1
    return counter


def diff_snapshots(
    previous: NicheBundle,
    current: NicheBundle,
    *,
    previous_id: str | None = None,
    current_id: str | None = None,
) -> WatchDiff:
    prev_ids = _source_ids(previous)
    curr_ids = _source_ids(current)
    new_ids = sorted(curr_ids - prev_ids)
    removed = sorted(prev_ids - curr_ids)

    prev_topics = _topics(previous)
    curr_topics = _topics(current)
    emerging = [
        topic
        for topic, count in curr_topics.most_common(20)
        if count >= 1 and curr_topics[topic] > prev_topics.get(topic, 0)
    ][:10]

    prev_qs = {
        q.lower()
        for c in cluster_audience_demand(previous)
        for q in c.questions
    }
    new_questions: list[str] = []
    citations: list[Citation] = []
    for cluster in cluster_audience_demand(current):
        for q in cluster.questions:
            if q.lower() not in prev_qs:
                new_questions.append(q)
                citations.extend(cluster.citations[:1])
    new_questions = list(dict.fromkeys(new_questions))[:15]

    return WatchDiff(
        niche=current.niche,
        data_mode=current.data_mode,
        previous_snapshot_id=previous_id,
        current_snapshot_id=current_id,
        emerging_topics=emerging,
        new_questions=new_questions,
        new_source_ids=new_ids,
        removed_source_ids=removed,
        citations=citations[:10],
    )
