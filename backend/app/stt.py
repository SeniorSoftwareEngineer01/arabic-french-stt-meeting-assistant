"""Speech-to-text transcription using faster-whisper.

Transcribes local audio files (Arabic/French, Darija best-effort) with a
local Whisper model via faster-whisper. The model name comes from
``config.SETTINGS.WHISPER_MODEL``.

Notes
-----
faster-whisper is not installable on every Python version. On Python 3.15.2
its dependency PyAV (``av``) fails to compile from source, so
``faster_whisper`` cannot be imported. When that happens,
:func:`transcribe_audio` raises a clear ``ImportError`` explaining the
situation instead of failing with a bare ``ModuleNotFoundError``. See the
Task 2 report for details.
"""

import os
from typing import List, Optional

from pydantic import BaseModel

from app.config import SETTINGS


class TranscriptResult(BaseModel):
    """Result of transcribing a single audio file."""

    text: str
    segments: List[dict]
    language: str
    duration: float


try:
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]
    _FASTER_WHISPER_AVAILABLE = True
except ImportError:  # pragma: no cover - environment-dependent
    WhisperModel = None  # type: ignore[assignment, misc]
    _FASTER_WHISPER_AVAILABLE = False


_IMPORT_ERROR_MESSAGE = (
    "faster-whisper is not importable in this environment. "
    "Install it with `pip install faster-whisper` and make sure its "
    "dependencies (ctranslate2 and PyAV/``av``) build for your Python "
    "version. On Python 3.15.2, PyAV currently fails to compile, so "
    "faster-whisper cannot be installed; transcribe_audio raises "
    "ImportError until it is available."
)


def faster_whisper_available() -> bool:
    """Return True if faster-whisper can be imported and used."""
    return _FASTER_WHISPER_AVAILABLE


def _load_model() -> "WhisperModel":
    """Construct the WhisperModel from the configured settings."""
    if not _FASTER_WHISPER_AVAILABLE:
        raise ImportError(_IMPORT_ERROR_MESSAGE)
    return WhisperModel(SETTINGS.WHISPER_MODEL, device="cpu", compute_type="int8")


def transcribe_audio(audio_path: str, language: Optional[str] = None) -> TranscriptResult:
    """Transcribe an audio file into text.

    Args:
        audio_path: Path to the audio file to transcribe (WAV and other
            formats supported by faster-whisper/ffmpeg).
        language: Language hint, "ar" for Arabic, "fr" for French, or None
            for automatic language detection.

    Returns:
        A :class:`TranscriptResult` with the transcribed text, the list of
        segments, the detected (or hinted) language and the audio duration.

    Raises:
        FileNotFoundError: if ``audio_path`` does not point to an existing file.
        ImportError: if faster-whisper is not importable in this environment.
    """
    if not os.path.isfile(audio_path):
        raise FileNotFoundError(f"Audio file not found: {audio_path}")

    model = _load_model()
    segment_iterator, info = model.transcribe(audio_path, language=language)

    segments: List[dict] = []
    text_parts: List[str] = []
    for segment in segment_iterator:
        segments.append(
            {
                "id": segment.id,
                "start": segment.start,
                "end": segment.end,
                "text": segment.text,
            }
        )
        text_parts.append(segment.text)

    return TranscriptResult(
        text=" ".join(text_parts),
        segments=segments,
        language=info.language,
        duration=float(info.duration),
    )
