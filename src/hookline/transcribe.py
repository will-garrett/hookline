"""Timestamped local transcription via faster-whisper (optional extra).

Pin: faster-whisper==1.2.1 (SYSTRAN/faster-whisper v1.2.1)
Install: pip install 'hookline[transcribe]'

Gracefully skips / uses cached captions when no audio file is present.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from hookline.config import Settings, get_settings
from hookline.logging_setup import get_logger
from hookline.schemas import HookSlice, TranscriptSegment, VideoItem

log = get_logger("hookline.transcribe")

FASTER_WHISPER_PIN = "faster-whisper==1.2.1"


def faster_whisper_available() -> bool:
    try:
        import faster_whisper  # noqa: F401

        return True
    except ImportError:
        return False


def slice_hook_from_segments(
    segments: list[TranscriptSegment],
    *,
    window_end: float = 30.0,
) -> HookSlice:
    """Return the opening-window hook slice with light structure tags."""
    hook_segs = [s for s in segments if s.start < window_end]
    # Include partial overlap into the window
    for s in segments:
        if s.start < window_end <= s.end and s not in hook_segs:
            hook_segs.append(s)
    hook_segs = sorted(hook_segs, key=lambda s: s.start)
    text = " ".join(s.text.strip() for s in hook_segs).strip()
    structure = _infer_hook_structure(hook_segs, text)
    end = min(window_end, max((s.end for s in hook_segs), default=window_end))
    return HookSlice(start=0.0, end=end, text=text, segments=hook_segs, structure=structure)


def _infer_hook_structure(segments: list[TranscriptSegment], text: str) -> list[str]:
    structure: list[str] = []
    lower = text.lower()
    if any(w in lower for w in ("stop", "wait", "don't", "never", "mistake")):
        structure.append("pattern-interrupt")
    if "?" in text[:120] or any(w in lower for w in ("how", "why", "what if")):
        structure.append("curiosity-gap")
    if any(w in lower for w in ("i", "my", "we")):
        structure.append("personal-stakes")
    if any(w in lower for w in ("tip", "hack", "secret", "framework", "step")):
        structure.append("promise-of-value")
    if not structure and segments:
        structure.append("cold-open")
    # Timeline beats every ~10s
    for beat in (0, 10, 20):
        beat_segs = [s for s in segments if beat <= s.start < beat + 10]
        if beat_segs:
            structure.append(f"beat@{beat}s")
    return structure


def transcribe_audio(
    audio_path: str | Path,
    settings: Settings | None = None,
) -> list[TranscriptSegment]:
    settings = settings or get_settings()
    path = Path(audio_path)
    if not path.exists():
        raise FileNotFoundError(f"Audio file not found: {audio_path}")
    if not faster_whisper_available():
        raise RuntimeError(
            "faster-whisper is not installed. Install with: pip install 'hookline[transcribe]'"
        )
    from faster_whisper import WhisperModel

    model = WhisperModel(settings.whisper_model, device="cpu", compute_type="int8")
    segments_iter, _info = model.transcribe(str(path), word_timestamps=False)
    return [
        TranscriptSegment(start=float(s.start), end=float(s.end), text=s.text.strip())
        for s in segments_iter
    ]


def load_cached_captions(path: str | Path) -> list[TranscriptSegment]:
    import json

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict) and "segments" in data:
        return [TranscriptSegment(**s) for s in data["segments"]]
    if isinstance(data, list):
        return [TranscriptSegment(**s) for s in data]
    raise ValueError(f"Unrecognized captions format: {path}")


def enrich_video_transcript(
    video: VideoItem,
    settings: Settings | None = None,
) -> VideoItem:
    """Attach transcript + hook slice. Prefer audio → captions → existing segments."""
    settings = settings or get_settings()
    segments = list(video.transcript_segments)

    if not segments and video.audio_path and Path(video.audio_path).exists():
        try:
            segments = transcribe_audio(video.audio_path, settings=settings)
        except Exception as exc:  # noqa: BLE001
            log.warning("transcribe_skip", video_id=video.id, error=str(exc))

    if not segments and video.captions_path and Path(video.captions_path).exists():
        try:
            segments = load_cached_captions(video.captions_path)
        except Exception as exc:  # noqa: BLE001
            log.warning("captions_skip", video_id=video.id, error=str(exc))

    hook = slice_hook_from_segments(segments) if segments else video.hook
    return video.model_copy(update={"transcript_segments": segments, "hook": hook})


def status(settings: Settings | None = None) -> dict[str, Any]:
    ready = faster_whisper_available()
    return {
        "name": "faster-whisper",
        "ready": ready,
        "mode": "optional-extra" if ready else "skipped",
        "detail": (
            "Installed — local audio transcription available"
            if ready
            else "Optional [transcribe] extra not installed; fixtures/captions still work"
        ),
        "version_pin": FASTER_WHISPER_PIN,
    }
