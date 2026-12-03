"""TDD tests for the STT service (app.stt.transcribe_audio).

These tests exercise the transcription function without requiring a real
faster-whisper model. In this environment (Python 3.15.2) faster-whisper
cannot be installed because its dependency PyAV/``av`` fails to build from
source, so:

* a missing audio file raises ``FileNotFoundError`` (checked before the model
  is loaded, so this passes regardless of the library),
* when faster-whisper is not importable, ``transcribe_audio`` raises a clear
  ``ImportError`` (the documented fallback),
* silence (no segments) returns empty text without error, verified with a
  monkeypatched ``WhisperModel``.

Once faster-whisper is installable, the real-model path is exercised by the
same code path.
"""

import pytest

from app.stt import TranscriptResult, transcribe_audio


def test_transcribe_audio_missing_file_raises_file_not_found():
    """A missing audio file must raise FileNotFoundError before any model load."""
    with pytest.raises(FileNotFoundError):
        transcribe_audio("does_not_exist.wav", language="fr")


def test_transcribe_audio_raises_import_error_when_library_missing(tmp_path, monkeypatch):
    """If faster-whisper is not importable, transcribe_audio raises a clear ImportError."""
    audio_file = tmp_path / "exists.wav"
    audio_file.write_bytes(b"")

    import app.stt as stt

    monkeypatch.setattr(stt, "WhisperModel", None)
    monkeypatch.setattr(stt, "_FASTER_WHISPER_AVAILABLE", False)

    with pytest.raises(ImportError, match="faster-whisper"):
        transcribe_audio(str(audio_file))


class _FakeSegment:
    def __init__(self, start, end, text):
        self.id = 0
        self.start = start
        self.end = end
        self.text = text


class _FakeInfo:
    def __init__(self, language, duration):
        self.language = language
        self.duration = duration


class _FakeModel:
    def __init__(self, *args, **kwargs):
        self.calls = []

    def transcribe(self, audio_path, language=None):
        self.calls.append((audio_path, language))
        return iter([]), _FakeInfo(language="ar", duration=0.0)


def test_transcribe_audio_silence_returns_empty_text(tmp_path, monkeypatch):
    """Silence (no segments) must yield empty text without error."""
    audio_file = tmp_path / "silence.wav"
    audio_file.write_bytes(b"")

    import app.stt as stt

    monkeypatch.setattr(stt, "WhisperModel", _FakeModel)
    monkeypatch.setattr(stt, "_FASTER_WHISPER_AVAILABLE", True)

    result = transcribe_audio(str(audio_file), language="ar")

    assert isinstance(result, TranscriptResult)
    assert result.text == ""
    assert result.segments == []
    assert result.language == "ar"
    assert result.duration == 0.0


def test_transcribe_audio_language_hint_is_passed_through(tmp_path, monkeypatch):
    """The language hint (None for auto-detect, or "ar"/"fr") is forwarded to the model."""
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"")

    import app.stt as stt

    model = _FakeModel()
    monkeypatch.setattr(stt, "WhisperModel", lambda *args, **kwargs: model)
    monkeypatch.setattr(stt, "_FASTER_WHISPER_AVAILABLE", True)

    transcribe_audio(str(audio_file), language=None)
    assert model.calls[-1][1] is None

    transcribe_audio(str(audio_file), language="fr")
    assert model.calls[-1][1] == "fr"


def test_transcribe_audio_returns_segments_and_text(tmp_path, monkeypatch):
    """Segments are collected into the result with text, language and duration."""
    audio_file = tmp_path / "audio.wav"
    audio_file.write_bytes(b"")

    import app.stt as stt

    segments = [
        _FakeSegment(0.0, 1.5, "Bonjour"),
        _FakeSegment(1.5, 3.0, "ça va"),
    ]
    info = _FakeInfo(language="fr", duration=3.0)

    class _FakeModelWithSegments:
        def __init__(self, *args, **kwargs):
            pass

        def transcribe(self, audio_path, language=None):
            return iter(segments), info

    monkeypatch.setattr(stt, "WhisperModel", _FakeModelWithSegments)
    monkeypatch.setattr(stt, "_FASTER_WHISPER_AVAILABLE", True)

    result = transcribe_audio(str(audio_file), language="fr")

    assert result.text == "Bonjour ça va"
    assert len(result.segments) == 2
    assert result.segments[0] == {"id": 0, "start": 0.0, "end": 1.5, "text": "Bonjour"}
    assert result.segments[1] == {"id": 0, "start": 1.5, "end": 3.0, "text": "ça va"}
    assert result.language == "fr"
    assert result.duration == 3.0
