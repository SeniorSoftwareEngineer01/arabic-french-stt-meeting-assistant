"""FastAPI application for the meeting assistant backend.

Exposes a health endpoint, transcription and model-info endpoints (Task 2),
the meeting CRUD and pipeline endpoints (Task 5): create, list, get and
update meetings, plus transcribe and summarize per meeting, and the WebSocket
hub for real-time meeting updates (Task 6): WS /ws/meetings/{meeting_id}.
"""

import os
import tempfile
from datetime import datetime
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import SETTINGS
from app.llm import summarize_meeting
from app.models import Meeting, Summary
from app.storage import get_meeting, list_meetings, save_meeting, update_meeting
from app.stt import TranscriptResult, faster_whisper_available, transcribe_audio

app = FastAPI(title="Arabic-French STT + Local LLM Meeting Assistant")

# CORS for React frontend dev server (ports 5173/5174) and any local origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ConnectionManager:
    """Tracks active WebSocket connections grouped by meeting ID.

    Used to broadcast meeting updates (new transcript, new summary, title
    changes) to every browser tab subscribed to a given meeting.
    """

    def __init__(self) -> None:
        self.active_connections: dict[str, list[WebSocket]] = {}

    def connect(self, websocket: WebSocket, meeting_id: str) -> None:
        """Add ``websocket`` to the subscriber group for ``meeting_id``."""
        self.active_connections.setdefault(meeting_id, []).append(websocket)

    def disconnect(self, websocket: WebSocket, meeting_id: str) -> None:
        """Remove ``websocket`` from the subscriber group for ``meeting_id``.

        No error when the websocket or meeting group is not tracked. An empty
        group is dropped so memory does not grow forever.
        """
        connections = self.active_connections.get(meeting_id)
        if not connections:
            return
        try:
            connections.remove(websocket)
        except ValueError:
            return
        if not connections:
            del self.active_connections[meeting_id]

    async def broadcast(self, meeting_id: str, message: dict) -> None:
        """Send ``message`` as JSON to every client subscribed to ``meeting_id``.

        A dead connection is dropped silently so it cannot break the broadcast
        for the other subscribers. No error when no clients are connected.
        """
        for websocket in list(self.active_connections.get(meeting_id, [])):
            try:
                await websocket.send_json(message)
            except WebSocketDisconnect:
                # Only genuine transport/disconnect errors drop a subscriber.
                # Serialization or other non-transport failures are allowed to
                # propagate so healthy client connections are never torn down.
                self.disconnect(websocket, meeting_id)


manager = ConnectionManager()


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


@app.websocket("/ws/meetings/{meeting_id}")
async def websocket_meeting(websocket: WebSocket, meeting_id: str):
    """WebSocket endpoint for real-time updates on a single meeting.

    Accepts the connection, registers it with the connection manager for the
    given meeting id, keeps it alive with a receive loop, and removes it when
    the client disconnects.
    """
    await websocket.accept()
    try:
        manager.connect(websocket, meeting_id)
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, meeting_id)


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
async def update_meeting_endpoint(meeting_id: str, request: UpdateMeetingRequest) -> Meeting:
    """Patch fields on an existing meeting and refresh ``updated_at``.

    Only fields present in the request body are updated. Returns 404 when the
    meeting does not exist. Broadcasts the updated meeting to all WebSocket
    subscribers of this meeting.
    """
    patch = request.model_dump(exclude_unset=True)
    meeting = update_meeting(meeting_id, patch)
    if meeting is None:
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")
    await manager.broadcast(meeting_id, meeting.model_dump(mode="json"))
    return meeting


@app.post("/meetings/{meeting_id}/transcribe", response_model=Meeting)
async def transcribe_meeting(
    meeting_id: str,
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
) -> Meeting:
    """Transcribe an uploaded audio file and attach the transcript to a meeting.

    Accepts multipart form data with a ``file`` field and an optional
    ``language`` form field ("ar", "fr", or omitted for auto-detection). Runs
    STT via :func:`app.stt.transcribe_audio`, saves the transcript through
    :func:`app.storage.update_meeting`, and returns the updated meeting.
    Broadcasts the updated meeting to all WebSocket subscribers.
    """
    if get_meeting(meeting_id) is None:
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")

    suffix = os.path.splitext(file.filename or ".wav")[1] or ".wav"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(file.file.read())
        tmp_path = tmp.name
    try:
        try:
            result = transcribe_audio(tmp_path, language=language)
        except ImportError as exc:
            raise HTTPException(
                status_code=503, detail="STT unavailable: faster-whisper is not installed"
            ) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=400, detail="Audio file not found") from exc
        except Exception as exc:  # noqa: BLE001 - translate any STT failure into a clean 500
            raise HTTPException(
                status_code=500, detail=f"Transcription failed: {exc}"
            ) from exc
    finally:
        try:
            os.unlink(tmp_path)
        except FileNotFoundError:
            pass

    meeting = update_meeting(meeting_id, {"transcript": result.text})
    if meeting is None:  # pragma: no cover - existence checked above
        raise HTTPException(status_code=404, detail=f"Meeting {meeting_id} not found")
    await manager.broadcast(meeting_id, meeting.model_dump(mode="json"))
    return meeting


@app.post("/meetings/{meeting_id}/summarize", response_model=Meeting)
async def summarize_meeting_endpoint(meeting_id: str, request: SummarizeMeetingRequest) -> Meeting:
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
    await manager.broadcast(meeting_id, updated.model_dump(mode="json"))
    return updated
