"""Export growth briefs to Markdown, JSON, and HTML."""

from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Template

from hookline.schemas import GrowthBrief, WatchDiff

MD_TEMPLATE = Template(
    """# Hookline Growth Brief

> **Data mode:** `{{ brief.meta.get('data_mode_label', brief.data_mode | upper) }}`  
> **Niche:** {{ brief.niche }}  
> **Generated:** {{ brief.generated_at }}

{{ brief.summary }}

## 1. Audience Demand Summary

{% for cluster in brief.audience_demand %}
### {{ cluster.theme }}

{% if cluster.questions %}
**Recurring questions**
{% for q in cluster.questions %}
- {{ q }}
{% endfor %}
{% endif %}

{% if cluster.pain_points %}
**Pain points**
{% for p in cluster.pain_points %}
- {{ p }}
{% endfor %}
{% endif %}

**Citations**
{% for c in cluster.citations %}
- [{{ c.platform }}] {{ c.title or c.source_id }}{% if c.url %} — {{ c.url }}{% endif %}{% if c.quote %}  
  > {{ c.quote }}{% endif %}{% if c.timestamp_sec is not none %} _(t={{ c.timestamp_sec }}s)_{% endif %}
{% endfor %}

{% endfor %}

## 2. Competitor Packaging Teardown

{% for pack in brief.packaging %}
### {{ pack.title }}

- **Video ID:** `{{ pack.video_id }}`
- **Duration:** {{ pack.duration_sec or 'n/a' }}s
- **Overall Marketing Skills score:** {{ '%.2f'|format(pack.overall) }} / 1.00
- **Hook structure:** {{ pack.hook_structure | join(', ') or 'n/a' }}

| Rule | Skill | Score | Evidence |
|------|-------|------:|----------|
{% for r in pack.rules %}| {{ r.label }} | {{ r.skill }} | {{ '%.2f'|format(r.score) }} | {{ r.evidence or '' }} |
{% endfor %}

{% endfor %}

## 3. Ranked Video Ideas

{% for idea in brief.ideas %}
### #{{ idea.rank }} — {{ idea.title }} _(score {{ '%.2f'|format(idea.score) }})_

- **Thumbnail:** {{ idea.thumbnail_concept }}
- **Hook outline:** {{ idea.hook_outline }}
- **Rationale:** {{ idea.rationale }}
- **Citations:**
{% for c in idea.citations %}
  - [{{ c.platform }}] {{ c.title or c.source_id }}{% if c.url %} — {{ c.url }}{% endif %}
{% endfor %}

{% endfor %}

## Sources

{% for c in brief.sources %}
- `{{ c.source_id }}` [{{ c.platform }}] {{ c.title or '' }}{% if c.url %} — {{ c.url }}{% endif %}
{% endfor %}
"""
)

HTML_TEMPLATE = Template(
    """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>Hookline Brief — {{ brief.niche }}</title>
  <style>
    :root { --ink:#14213d; --accent:#fca311; --bg:#f8f5f0; --card:#fff; --muted:#5c6b7a; }
    body { font-family: "Iowan Old Style", "Palatino Linotype", Palatino, serif; margin:0; background:linear-gradient(160deg,#f8f5f0,#e8eef5 50%,#f3ebe3); color:var(--ink); }
    header { padding:2.5rem 1.5rem 1.5rem; border-bottom:3px solid var(--accent); background:rgba(255,255,255,.7); }
    .badge { display:inline-block; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size:.75rem; letter-spacing:.04em; background:var(--ink); color:#fff; padding:.35rem .65rem; }
    .badge.live { background:#0b6e4f; }
    main { max-width:920px; margin:0 auto; padding:1.5rem; }
    h1 { font-size:2rem; margin:.6rem 0; }
    h2 { margin-top:2rem; border-bottom:1px solid #d7dde5; padding-bottom:.4rem; }
    .meta { color:var(--muted); }
    .quote { border-left:3px solid var(--accent); padding:.4rem .8rem; margin:.4rem 0; color:#333; background:rgba(252,163,17,.08); }
    table { width:100%; border-collapse:collapse; font-size:.9rem; }
    th, td { border:1px solid #dde3ea; padding:.4rem .5rem; text-align:left; }
    th { background:#eef2f6; }
    .idea { padding:1rem 0; border-bottom:1px dashed #ccd5e0; }
  </style>
</head>
<body>
  <header>
    <span class="badge {{ 'live' if brief.data_mode == 'live' else '' }}">{{ brief.meta.get('data_mode_label', brief.data_mode|upper) }}</span>
    <h1>{{ brief.niche }}</h1>
    <p class="meta">Generated {{ brief.generated_at }} · Hookline Growth Brief</p>
    <p>{{ brief.summary }}</p>
  </header>
  <main>
    <h2>Audience Demand</h2>
    {% for cluster in brief.audience_demand %}
      <h3>{{ cluster.theme }}</h3>
      <ul>{% for q in cluster.questions %}<li>{{ q }}</li>{% endfor %}</ul>
      {% for c in cluster.citations %}
        <div class="quote">{{ c.quote }} <small>— {{ c.platform }}{% if c.url %} · <a href="{{ c.url }}">source</a>{% endif %}</small></div>
      {% endfor %}
    {% endfor %}

    <h2>Packaging &amp; Hook Teardown</h2>
    {% for pack in brief.packaging %}
      <h3>{{ pack.title }} <small>({{ '%.2f'|format(pack.overall) }})</small></h3>
      <p>Hook: {{ pack.hook_structure | join(' → ') or 'n/a' }} · Duration {{ pack.duration_sec or 'n/a' }}s</p>
      <table>
        <tr><th>Rule</th><th>Skill</th><th>Score</th><th>Evidence</th></tr>
        {% for r in pack.rules %}
        <tr><td>{{ r.label }}</td><td>{{ r.skill }}</td><td>{{ '%.2f'|format(r.score) }}</td><td>{{ r.evidence or '' }}</td></tr>
        {% endfor %}
      </table>
    {% endfor %}

    <h2>Ranked Video Ideas</h2>
    {% for idea in brief.ideas %}
      <div class="idea">
        <h3>#{{ idea.rank }} {{ idea.title }}</h3>
        <p><strong>Thumbnail:</strong> {{ idea.thumbnail_concept }}</p>
        <p><strong>Hook:</strong> {{ idea.hook_outline }}</p>
        <p>{{ idea.rationale }}</p>
      </div>
    {% endfor %}
  </main>
</body>
</html>
"""
)


def brief_to_markdown(brief: GrowthBrief) -> str:
    return MD_TEMPLATE.render(brief=brief).strip() + "\n"


def brief_to_html(brief: GrowthBrief) -> str:
    return HTML_TEMPLATE.render(brief=brief)


def brief_to_json(brief: GrowthBrief) -> str:
    return json.dumps(brief.model_dump(), indent=2, ensure_ascii=False) + "\n"


def write_brief_exports(brief: GrowthBrief, out_dir: str | Path) -> dict[str, Path]:
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    paths = {
        "json": dest / "brief.json",
        "md": dest / "brief.md",
        "html": dest / "brief.html",
    }
    paths["json"].write_text(brief_to_json(brief), encoding="utf-8")
    paths["md"].write_text(brief_to_markdown(brief), encoding="utf-8")
    paths["html"].write_text(brief_to_html(brief), encoding="utf-8")
    return paths


def watch_diff_to_markdown(diff: WatchDiff) -> str:
    lines = [
        f"# Watch Diff — {diff.niche}",
        "",
        f"> **Data mode:** `{diff.data_mode.upper()}`",
        "",
        "## Emerging Topics",
    ]
    lines += [f"- {t}" for t in diff.emerging_topics] or ["- (none)"]
    lines += ["", "## New Questions"]
    lines += [f"- {q}" for q in diff.new_questions] or ["- (none)"]
    lines += ["", "## New Sources"]
    lines += [f"- `{s}`" for s in diff.new_source_ids] or ["- (none)"]
    return "\n".join(lines) + "\n"
