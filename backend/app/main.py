"""FastAPI application for the meeting assistant backend.

Exposes a health endpoint, transcription and model-info endpoints (Task 2),
and the meeting CRUD and pipeline endpoints (Task 5): create, list, get and
update meetings, plus transcribe and summarize per meeting.
"""

import os
import tempfile
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel

from app.config import SETTINGS
from app.llm import summarize_meeting
from app.models import Meeting, Summary
from app.storage import get_meeting, list_meetings, save_meeting, update_meeting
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


class CreateMeetingRequest(BaseModel):
    """Request body for POST /meetings."""

    title: str


class UpdateMeetingRequest(BaseModel):
    """Request body for PUT /meetings/{meeting_id}.

    All fields are optional; only fields present in the request body are
    patched onto the stored meeting.
    """

    title: Optional[str] = None
    audio_path: Optional[str] = None
    transcript: Optional[str] = None
    summary: Optional[Summary] = None


class SummarizeMeetingRequest(BaseModel):
    """Request body for POST /meetings/{meeting_id}/summarize."""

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


@app.post("/meetings", status_code=201, response_model=Meeting)
def create_meeting(request: CreateMeetingRequest) -> Meeting:
    """Create a new meeting.

    Accepts a JSON body ``{"title": str}``, persists the meeting via storage
    (generating an id and timestamps) and returns the created ``Meeting``.
    """
    meeting = Meeting(
        id="",
        title=request.title,
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )
    return save_meeting(meeting)


@app.get("/meetings", response_model=List[Meeting])
def list_meetings_endpoint() -> List[Meeting]:
    """Return all meetings sorted by ``updated_at`` descending."""
    return list_meetings()


@app.get("/meetings/{meeting_id}", response_model=Meeting)
def get_meeting_endpoint(meeting_id: str) -> Meeting:
    """Return a single meeting by id, or 404 when it does not exist."""
    meeting = get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")
    return meeting


@app.put("/meetings/{meeting_id}", response_model=Meeting)
def update_meeting_endpoint(meeting_id: str, request: UpdateMeetingRequest) -> Meeting:
    """Patch fields on an existing meeting and refresh ``updated_at``.

    Only fields present in the request body are updated. Returns 404 when the
    meeting does not exist.
    """
    patch = request.model_dump(exclude_unset=True)
    meeting = update_meeting(meeting_id, patch)
    if meeting is None:
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")
    return meeting


@app.post("/meetings/{meeting_id}/transcribe", response_model=Meeting)
def transcribe_meeting(
    meeting_id: str,
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
) -> Meeting:
    """Transcribe an uploaded audio file and attach the transcript to a meeting.

    Accepts multipart form data with a ``file`` field and an optional
    ``language`` form field ("ar", "fr", or omitted for auto-detection). Runs
    STT via :func:`app.stt.transcribe_audio`, saves the transcript through
    :func:`app.storage.update_meeting`, and returns the updated meeting.
    """
    if get_meeting(meeting_id) is None:
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")

    suffix = os.path.splitext(file.filename or ".wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file.file.read())
        tmp_path = tmp.name
    try:
        result = transcribe_audio(tmp_path, language=language)
    finally:
        try:
            os.unlink(tmp_path)
        except FileNotFoundError:
            pass

    meeting = update_meeting(meeting_id, {"transcript": result.text})
    if meeting is None:  # pragma: no cover - existence checked above
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")
    return meeting


@app.post("/meetings/{meeting_id}/summarize", response_model=Meeting)
def summarize_meeting_endpoint(meeting_id: str, request: SummarizeMeetingRequest) -> Meeting:
    """Summarize a meeting's stored transcript via the llama.cpp server.

    Accepts a JSON body ``{"language": str}``. Returns 404 when the meeting is
    missing, 400 when it has no transcript, and 503 when the llama.cpp server
    is unreachable. On success saves the summary and returns the meeting.
    """
    meeting = get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")
    if not meeting.transcript:
        raise HTTPException(status_code=400, detail="Meeting has no transcript to summarize")

    try:
        summary = summarize_meeting(meeting.transcript, request.language)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    updated = update_meeting(meeting_id, {"summary": summary.model_dump()})
    if updated is None:  # pragma: no cover - existence checked above
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")
    return updated
