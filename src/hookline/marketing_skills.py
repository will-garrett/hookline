"""Marketing Skills rubric scoring for packaging, titles, and hooks.

Upstream: coreyhaines31/marketingskills @ 52e78c716af7
These are Agent Skills (markdown), not a Python package. Hookline vendors
rule-level extracts under skills/reference/ and scores transparently.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from hookline.schemas import PackagingScore, RuleScore, VideoItem

MARKETING_SKILLS_PIN = "coreyhaines31/marketingskills@52e78c716af7"

# Rule rubrics derived from copywriting, ad-creative/hook-system, social, and video skills.
TITLE_RULES = [
    {
        "rule_id": "title_specificity",
        "label": "Specificity over vagueness",
        "skill": "copywriting",
        "weight": 1.0,
    },
    {
        "rule_id": "title_curiosity",
        "label": "Curiosity / open loop",
        "skill": "ad-creative/hook-system",
        "weight": 1.0,
    },
    {
        "rule_id": "title_benefit",
        "label": "Clear audience benefit",
        "skill": "copywriting",
        "weight": 1.0,
    },
    {
        "rule_id": "title_length",
        "label": "Scannable length (40–70 chars)",
        "skill": "social",
        "weight": 0.8,
    },
]

HOOK_RULES = [
    {
        "rule_id": "hook_pattern_interrupt",
        "label": "Pattern interrupt in first 3s",
        "skill": "ad-creative/hook-system",
        "weight": 1.0,
    },
    {
        "rule_id": "hook_curiosity_gap",
        "label": "Curiosity gap / question",
        "skill": "ad-creative/hook-system",
        "weight": 1.0,
    },
    {
        "rule_id": "hook_promise",
        "label": "Promise of value",
        "skill": "ad-creative/hook-system",
        "weight": 1.0,
    },
    {
        "rule_id": "hook_stakes",
        "label": "Personal stakes / voice-of-customer",
        "skill": "copywriting",
        "weight": 0.9,
    },
    {
        "rule_id": "hook_density",
        "label": "Spoken density in opening 30s",
        "skill": "video",
        "weight": 0.8,
    },
]


def reference_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "skills" / "reference"


def score_title(title: str) -> list[RuleScore]:
    scores: list[RuleScore] = []
    length = len(title)
    has_number = bool(re.search(r"\d", title))
    has_question = "?" in title
    benefit_words = ("how", "tip", "guide", "fix", "avoid", "master", "learn", "stop")
    vague = ("things", "stuff", "amazing", "incredible", "best ever")

    # specificity
    spec = 0.4
    if has_number:
        spec += 0.3
    if not any(v in title.lower() for v in vague):
        spec += 0.2
    if len(title.split()) >= 5:
        spec += 0.1
    scores.append(
        RuleScore(
            rule_id="title_specificity",
            label="Specificity over vagueness",
            score=min(spec, 1.0),
            evidence=f"length={length}, has_number={has_number}",
            skill="copywriting",
        )
    )

    curiosity = 0.3
    if has_question:
        curiosity += 0.4
    if any(w in title.lower() for w in ("secret", "mistake", "why", "nobody", "actually")):
        curiosity += 0.3
    scores.append(
        RuleScore(
            rule_id="title_curiosity",
            label="Curiosity / open loop",
            score=min(curiosity, 1.0),
            evidence="question" if has_question else "declarative",
            skill="ad-creative/hook-system",
        )
    )

    benefit = 0.3
    if any(w in title.lower() for w in benefit_words):
        benefit += 0.5
    if "for" in title.lower() or "to" in title.lower():
        benefit += 0.2
    scores.append(
        RuleScore(
            rule_id="title_benefit",
            label="Clear audience benefit",
            score=min(benefit, 1.0),
            evidence=title[:80],
            skill="copywriting",
        )
    )

    length_score = 1.0 if 40 <= length <= 70 else (0.6 if 25 <= length <= 90 else 0.3)
    scores.append(
        RuleScore(
            rule_id="title_length",
            label="Scannable length (40–70 chars)",
            score=length_score,
            evidence=f"{length} chars",
            skill="social",
        )
    )
    return scores


def score_hook(video: VideoItem) -> list[RuleScore]:
    hook = video.hook
    text = (hook.text if hook else "") or ""
    structure = hook.structure if hook else []
    lower = text.lower()
    word_count = len(text.split())

    scores: list[RuleScore] = []
    scores.append(
        RuleScore(
            rule_id="hook_pattern_interrupt",
            label="Pattern interrupt in first 3s",
            score=1.0 if "pattern-interrupt" in structure else (0.4 if text else 0.0),
            evidence=", ".join(structure) or "no hook text",
            skill="ad-creative/hook-system",
        )
    )
    scores.append(
        RuleScore(
            rule_id="hook_curiosity_gap",
            label="Curiosity gap / question",
            score=1.0 if "curiosity-gap" in structure or "?" in text[:160] else 0.3,
            evidence=text[:120] or "empty",
            skill="ad-creative/hook-system",
        )
    )
    scores.append(
        RuleScore(
            rule_id="hook_promise",
            label="Promise of value",
            score=1.0 if "promise-of-value" in structure else 0.35,
            evidence=", ".join(structure),
            skill="ad-creative/hook-system",
        )
    )
    scores.append(
        RuleScore(
            rule_id="hook_stakes",
            label="Personal stakes / voice-of-customer",
            score=1.0 if "personal-stakes" in structure else (0.5 if "i " in lower else 0.2),
            evidence=text[:100] or "empty",
            skill="copywriting",
        )
    )
    density = min(1.0, word_count / 60.0) if text else 0.0
    scores.append(
        RuleScore(
            rule_id="hook_density",
            label="Spoken density in opening 30s",
            score=round(density, 2),
            evidence=f"{word_count} words in hook window",
            skill="video",
        )
    )
    return scores


def score_video_packaging(video: VideoItem) -> PackagingScore:
    rules = score_title(video.title) + score_hook(video)
    overall = sum(r.score for r in rules) / len(rules) if rules else 0.0
    return PackagingScore(
        video_id=video.id,
        title=video.title,
        overall=round(overall, 3),
        rules=rules,
        duration_sec=video.duration_sec,
        hook_structure=list(video.hook.structure) if video.hook else [],
    )


def score_bundle(videos: list[VideoItem]) -> list[PackagingScore]:
    return [score_video_packaging(v) for v in videos]


def status() -> dict[str, Any]:
    ref = reference_dir()
    ready = ref.exists() and any(ref.glob("*.md"))
    return {
        "name": "Marketing Skills",
        "ready": ready,
        "mode": "vendored-rubrics",
        "detail": (
            f"Reference rubrics present at {ref}"
            if ready
            else "Missing skills/reference — scoring still uses built-in rule tables"
        ),
        "version_pin": MARKETING_SKILLS_PIN,
    }
