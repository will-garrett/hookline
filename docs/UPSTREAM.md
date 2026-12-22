# Upstream inspection notes (2026-12-22)

## Agent Reach — v1.6.3 (`aa2aaa64a202`)

- Python CLI (`agent-reach`) with JSON envelope `{ok, channel, action, items, meta, error}`.
- Channels used by Hookline: `youtube`, `reddit`, `twitter` (X).
- **Install from GitHub tag only.** Upstream states the PyPI project named `agent-reach` is a different package.
- Recommended: `uv tool install https://github.com/Panniantong/Agent-Reach/archive/refs/tags/v1.6.3.zip` then `agent-reach setup`.

## faster-whisper — v1.2.1

- PyPI `faster-whisper==1.2.1` (`WhisperModel`, `transcribe` → timestamped segments).
- Heavy ML deps → Hookline optional extra `[transcribe]`.

## Marketing Skills — tag/HEAD `52e78c716af7` (v2.14.65)

- Markdown Agent Skills library (not a Python package).
- Hookline vendors rubric extracts under `skills/reference/` and scores in `marketing_skills.py`.

## Quivr — v2.29.1 / HEAD `f3db60624456`

- Go search/ingestion engine with HTTP API + Docker.
- PyPI name `quivr` is unrelated; `quivr-plugin-sdk` is for writing plugins.
- Hookline: optional `QUIVR_BASE_URL` HTTP client + always-on local FTS (`data/knowledge.db` or Postgres).

## YouTube Data API v3

- Client: `google-api-python-client` (pinned range includes **2.204.1**).
- Pattern: `build("youtube", "v3", developerKey=...)` → `search().list` + `videos().list`.

## YouTube Analytics OAuth

- Documented stub only (`youtube_analytics.py`). Not required to run.
