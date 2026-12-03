"""TDD tests for the WebSocket hub (app.main).

Covers the ``ConnectionManager`` and the ``WS /ws/meetings/{meeting_id}``
endpoint, including broadcast wiring from the transcribe/summarize/update
endpoints.

Storage is isolated per test by pointing SETTINGS.MEETINGS_DIR at a per-test
tmp_path, and the STT/LLM calls are mocked so no faster-whisper model or
llama.cpp server is required to run these tests.
"""

import asyncio
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.config import SETTINGS
from app.main import ConnectionManager, app, manager
from app.models import ActionItem, Summary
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


class _FakeWebSocket:
    """Stand-in WebSocket that records every JSON message it is sent."""

    def __init__(self) -> None:
        self.sent: list = []

    async def send_json(self, message: dict) -> None:
        self.sent.append(message)


# --- ConnectionManager unit tests ---


def test_connect_adds_websocket_to_correct_meeting_group():
    manager = ConnectionManager()
    alice = _FakeWebSocket()
    bob = _FakeWebSocket()
    manager.connect(alice, "m1")
    manager.connect(bob, "m1")
    manager.connect(alice, "m2")
    assert manager.active_connections["m1"] == [alice, bob]
    assert manager.active_connections["m2"] == [alice]


def test_disconnect_removes_websocket_and_cleans_empty_group():
    manager = ConnectionManager()
    alice = _FakeWebSocket()
    bob = _FakeWebSocket()
    manager.connect(alice, "m1")
    manager.connect(bob, "m1")
    manager.disconnect(alice, "m1")
    assert manager.active_connections["m1"] == [bob]
    manager.disconnect(bob, "m1")
    assert "m1" not in manager.active_connections


def test_disconnect_unknown_websocket_does_not_crash():
    manager = ConnectionManager()
    manager.disconnect(_FakeWebSocket(), "m1")  # never connected
    assert manager.active_connections == {}


def test_broadcast_sends_to_all_subscribers_of_meeting_only():
    manager = ConnectionManager()
    alice = _FakeWebSocket()
    bob = _FakeWebSocket()
    carol = _FakeWebSocket()  # subscribed to a different meeting
    manager.connect(alice, "m1")
    manager.connect(bob, "m1")
    manager.connect(carol, "m2")
    message = {"type": "meeting.updated", "meeting_id": "m1"}
    asyncio.run(manager.broadcast("m1", message))
    assert alice.sent == [message]
    assert bob.sent == [message]
    assert carol.sent == []


def test_broadcast_with_no_subscribers_does_not_raise():
    manager = ConnectionManager()
    asyncio.run(manager.broadcast("empty", {"type": "meeting.updated"}))
    assert manager.active_connections == {}


def test_broadcast_drops_dead_connections():
    manager = ConnectionManager()
    alive = _FakeWebSocket()
    dead = _FakeWebSocket()

    async def gone(_message: dict) -> None:
        raise WebSocketDisconnect()

    dead.send_json = gone
    manager.connect(alive, "m1")
    manager.connect(dead, "m1")
    asyncio.run(manager.broadcast("m1", {"type": "x"}))
    assert alive.sent == [{"type": "x"}]
    assert manager.active_connections["m1"] == [alive]


def test_broadcast_does_not_disconnect_healthy_clients_on_non_transport_failure():
    manager = ConnectionManager()
    alive = _FakeWebSocket()
    failing = _FakeWebSocket()

    async def not_serializable(_message: dict) -> None:
        raise TypeError("Object of type set is not JSON serializable")

    failing.send_json = not_serializable
    manager.connect(alive, "m1")
    manager.connect(failing, "m1")
    message = {"type": "meeting.updated", "meeting_id": "m1"}
    with pytest.raises(TypeError):
        asyncio.run(manager.broadcast("m1", message))
    # A non-transport (serialization) failure must not tear down any client
    # connection: both the healthy subscriber and the failing subscriber stay
    # registered, and the healthy client still received the broadcast.
    assert manager.active_connections["m1"] == [alive, failing]
    assert alive.sent == [message]


# --- WebSocket endpoint tests ---


def test_websocket_accepts_and_releases_connection():
    client = TestClient(app)
    with client.websocket_connect("/ws/meetings/m1") as websocket:
        websocket.send_text("ping")
    # Client disconnected cleanly; no exception raised.


def test_websocket_disconnect_removes_from_manager():
    client = TestClient(app)
    with client.websocket_connect("/ws/meetings/m1"):
        pass
    assert "m1" not in manager.active_connections


def test_websocket_unknown_meeting_still_accepts():
    client = TestClient(app)
    with client.websocket_connect("/ws/meetings/does-not-exist") as websocket:
        websocket.send_text("anything")


# --- Concurrent clients receive the same broadcast ---


def test_concurrent_websocket_clients_receive_same_broadcast():
    client = TestClient(app)
    meeting_id = _create_meeting(client, "Standup")
    with client.websocket_connect(f"/ws/meetings/{meeting_id}") as ws_a, \
            client.websocket_connect(f"/ws/meetings/{meeting_id}") as ws_b:
        response = client.put(f"/meetings/{meeting_id}", json={"title": "Standup (updated)"})
        assert response.status_code == 200
        first = ws_a.receive_json()
        second = ws_b.receive_json()
        assert first["id"] == meeting_id
        assert first["title"] == "Standup (updated)"
        assert second["id"] == meeting_id
        assert second["title"] == "Standup (updated)"
        assert first == second  # both clients received the identical broadcast


# --- Broadcast wiring from Task 5 endpoints ---


@patch("app.main.transcribe_audio")
def test_transcribe_broadcasts_updated_meeting(mock_transcribe):
    mock_transcribe.return_value = TranscriptResult(
        text="Bonjour le monde", segments=[], language="fr", duration=2.0
    )
    client = TestClient(app)
    meeting_id = _create_meeting(client, "To transcribe")
    with client.websocket_connect(f"/ws/meetings/{meeting_id}") as ws:
        response = client.post(
            f"/meetings/{meeting_id}/transcribe",
            files={"file": ("meeting.wav", b"fake-audio-bytes", "audio/wav")},
            data={"language": "fr"},
        )
        assert response.status_code == 200, response.text
        data = ws.receive_json()
        assert data["id"] == meeting_id
        assert data["transcript"] == "Bonjour le monde"


@patch("app.main.summarize_meeting")
def test_summarize_broadcasts_updated_meeting(mock_summarize):
    mock_summarize.return_value = _make_summary()
    client = TestClient(app)
    meeting_id = _create_meeting(client, "To summarize")
    client.put(f"/meetings/{meeting_id}", json={"transcript": "Quarterly review discussion."})
    with client.websocket_connect(f"/ws/meetings/{meeting_id}") as ws:
        response = client.post(f"/meetings/{meeting_id}/summarize", json={"language": "fr"})
        assert response.status_code == 200, response.text
        data = ws.receive_json()
        assert data["id"] == meeting_id
        assert data["summary"]["goal"] == "Decide next steps"


def test_update_broadcasts_updated_meeting():
    client = TestClient(app)
    meeting_id = _create_meeting(client, "Original")
    with client.websocket_connect(f"/ws/meetings/{meeting_id}") as ws:
        response = client.put(f"/meetings/{meeting_id}", json={"title": "Renamed"})
        assert response.status_code == 200
        data = ws.receive_json()
        assert data["id"] == meeting_id
        assert data["title"] == "Renamed"
