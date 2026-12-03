"""TDD tests for the meeting CRUD and pipeline API endpoints (app.main).

Endpoints under test:
- POST /meetings, GET /meetings, GET /meetings/{id}, PUT /meetings/{id}
- POST /meetings/{id}/transcribe (STT mocked)
- POST /meetings/{id}/summarize (LLM mocked)

Storage is isolated per test by pointing SETTINGS.MEETINGS_DIR at a per-test
tmp_path, and the STT/LLM calls are mocked so no faster-whisper model or
llama.cpp server is required to run these tests.
"""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.config import SETTINGS
from app.main import app
from app.models import ActionItem, Meeting, Summary
from app.stt import TranscriptResult


@pytest.fixture(autouse=True)
def _isolate_storage(monkeypatch, tmp_path):
    """Point the meetings directory at a per-test tmp dir for isolation."""
    monkeypatch.setattr("app.config.SETTINGS.MEETINGS_DIR", str(tmp_path / "meetings"))


def _create_meeting(client: TestClient, title: str = "Team sync") -> str:
    response = client.post("/meetings", json={"title": title})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _make_summary() -> Summary:
    return Summary(
        goal="Decide next steps",
        action_items=[ActionItem(id="a1", task="Write report", owner="Sam", status="open")],
        decisions=["Adopt Whisper base"],
        key_points=["Arabic and French supported"],
        language="fr",
    )


# --- POST /meetings + GET /meetings/{id} ---


def test_create_meeting_returns_201_and_persists():
    client = TestClient(app)
    response = client.post("/meetings", json={"title": "Team sync"})
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Team sync"
    assert body["id"]
    assert body["created_at"]
    assert body["updated_at"]

    meeting_id = body["id"]
    get_response = client.get(f"/meetings/{meeting_id}")
    assert get_response.status_code == 200
    assert get_response.json()["id"] == meeting_id
    assert get_response.json()["title"] == "Team sync"


def test_create_meeting_missing_title_is_422():
    client = TestClient(app)
    response = client.post("/meetings", json={})
    assert response.status_code == 422


def test_get_meeting_missing_returns_404():
    client = TestClient(app)
    response = client.get("/meetings/does-not-exist")
    assert response.status_code == 404


# --- GET /meetings ---


def test_list_meetings_sorted_by_updated_at_descending():
    client = TestClient(app)
    id_first = _create_meeting(client, "First")
    id_second = _create_meeting(client, "Second")
    # Bump the first meeting so it is the most recently updated.
    client.put(f"/meetings/{id_first}", json={"title": "First (updated)"})

    response = client.get("/meetings")
    assert response.status_code == 200
    titles = [m["title"] for m in response.json()]
    assert titles == ["First (updated)", "Second"]
    assert response.json()[0]["updated_at"] >= response.json()[1]["updated_at"]


# --- PUT /meetings/{id} ---


def test_update_meeting_patch_and_refreshes_updated_at():
    client = TestClient(app)
    meeting_id = _create_meeting(client, "Original")
    response = client.put(f"/meetings/{meeting_id}", json={"title": "Renamed"})
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Renamed"
    assert body["id"] == meeting_id
    assert body["updated_at"] >= body["created_at"]

    get_response = client.get(f"/meetings/{meeting_id}")
    assert get_response.json()["title"] == "Renamed"

    missing = client.put("/meetings/no-such-id", json={"title": "x"})
    assert missing.status_code == 404


# --- POST /meetings/{id}/transcribe ---


@patch("app.main.transcribe_audio")
def test_transcribe_meeting_saves_transcript(mock_transcribe):
    mock_transcribe.return_value = TranscriptResult(
        text="Bonjour le monde",
        segments=[],
        language="fr",
        duration=2.0,
    )
    client = TestClient(app)
    meeting_id = _create_meeting(client, "To transcribe")

    response = client.post(
        f"/meetings/{meeting_id}/transcribe",
        files={"file": ("meeting.wav", b"fake-audio-bytes", "audio/wav")},
        data={"language": "fr"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == meeting_id
    assert body["transcript"] == "Bonjour le monde"

    mock_transcribe.assert_called_once()
    _, kwargs = mock_transcribe.call_args
    assert kwargs.get("language") == "fr"

    missing = client.post(
        "/meetings/no-such-id/transcribe",
        files={"file": ("meeting.wav", b"x", "audio/wav")},
    )
    assert missing.status_code == 404


# --- POST /meetings/{id}/summarize ---


@patch("app.main.summarize_meeting")
def test_summarize_meeting_saves_summary(mock_summarize):
    mock_summarize.return_value = _make_summary()
    client = TestClient(app)
    meeting_id = _create_meeting(client, "To summarize")
    client.put(f"/meetings/{meeting_id}", json={"transcript": "Quarterly review discussion."})

    response = client.post(f"/meetings/{meeting_id}/summarize", json={"language": "fr"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["id"] == meeting_id
    assert body["summary"]["goal"] == "Decide next steps"
    assert body["summary"]["language"] == "fr"
    assert body["summary"]["decisions"] == ["Adopt Whisper base"]

    mock_summarize.assert_called_once()
    args, _ = mock_summarize.call_args
    assert args[0] == "Quarterly review discussion."
    assert args[1] == "fr"


@patch("app.main.summarize_meeting")
def test_summarize_meeting_missing_meeting_returns_404(mock_summarize):
    client = TestClient(app)
    response = client.post("/meetings/no-such-id/summarize", json={"language": "fr"})
    assert response.status_code == 404


def test_summarize_meeting_no_transcript_returns_400():
    client = TestClient(app)
    meeting_id = _create_meeting(client, "No transcript yet")
    response = client.post(f"/meetings/{meeting_id}/summarize", json={"language": "fr"})
    assert response.status_code == 400
    assert "transcript" in response.json()["detail"].lower()


@patch("app.main.summarize_meeting")
def test_summarize_meeting_llama_unreachable_returns_503(mock_summarize):
    mock_summarize.side_effect = RuntimeError(
        "llama.cpp server not reachable at http://127.0.0.1:8080/completion"
    )
    client = TestClient(app)
    meeting_id = _create_meeting(client, "Has transcript")
    client.put(f"/meetings/{meeting_id}", json={"transcript": "some meeting transcript"})

    response = client.post(f"/meetings/{meeting_id}/summarize", json={"language": "fr"})
    assert response.status_code == 503
    assert "llama.cpp" in response.json()["detail"]
