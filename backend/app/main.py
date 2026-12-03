"""Minimal FastAPI application for the meeting assistant backend.

Tasks 2-6 add routes to this app. It exposes a health endpoint, a
transcription endpoint (Task 2) and a model-info endpoint (Task 2).
"""

import os
import tempfile
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.config import SETTINGS
from app.llm import summarize_meeting
from app.models import Summary
from app.stt import TranscriptResult, faster_whisper_available, transcribe_audio

app = FastAPI(title="Arabic-French STT + Local LLM Meeting Assistant")


@app.get("/health")
def health():
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/transcribe")
def transcribe(
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
) -> TranscriptResult:
    """Transcribe an uploaded audio file.

    Accepts an audio file (WAV and other faster-whisper-supported formats)
    as multipart form data with an optional ``language`` form field ("ar" for
    Arabic, "fr" for French, or omitted for auto-detection). Returns a
    :class:`TranscriptResult` as JSON.
    """
    suffix = os.path.splitext(file.filename or ".wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file.file.read())
        tmp_path = tmp.name
    try:
        return transcribe_audio(tmp_path, language=language)
    finally:
        try:
            os.unlink(tmp_path)
        except FileNotFoundError:
            pass


@app.get("/models")
def models():
    """Return information about the configured Whisper model."""
    return {
        "provider": "faster-whisper",
        "model": SETTINGS.WHISPER_MODEL,
        "languages": ["ar", "fr"],
        "available": faster_whisper_available(),
    }


class SummarizeRequest(BaseModel):
    """Request body for POST /summarize."""

    transcript: str
    language: str


@app.post("/summarize")
def summarize(request: SummarizeRequest) -> Summary:
    """Summarize a meeting transcript via the llama.cpp server.

    Accepts a JSON body ``{"transcript": str, "language": str}`` and returns
    the :class:`Summary` as JSON. Returns HTTP 503 when the llama.cpp server
    is not reachable.
    """
    try:
        return summarize_meeting(request.transcript, request.language)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
