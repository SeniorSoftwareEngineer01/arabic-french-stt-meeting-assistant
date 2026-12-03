"""Tests for local JSON meeting storage (storage.py)."""

import json
from datetime import datetime

import pytest
from pydantic import ValidationError

from app.config import SETTINGS
from app.models import Meeting
from app.storage import (
    get_meeting,
    list_meetings,
    save_meeting,
    update_meeting,
)


def _new_meeting(title: str, meeting_id: str | None = None) -> Meeting:
    return Meeting(
        id=meeting_id or "",
        title=title,
        created_at="2026-01-01T00:00:00",
        updated_at="2026-01-01T00:00:00",
    )


def test_save_and_get_meeting_round_trip(monkeypatch, tmp_path):
    monkeypatch.setattr("app.config.SETTINGS.MEETINGS_DIR", str(tmp_path / "meetings"))

    meeting = _new_meeting("Team sync")
    saved = save_meeting(meeting)

    # UUID4 id generated when id is empty
    assert saved.id
    # created_at is preserved when provided; updated_at is refreshed to now
    assert saved.created_at == datetime(2026, 1, 1, 0, 0)
    assert saved.updated_at >= saved.created_at
    file_path = tmp_path / "meetings" / f"{saved.id}.json"
    assert file_path.exists()
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    assert raw["title"] == "Team sync"
    assert raw["created_at"] == "2026-01-01T00:00:00"
    # updated_at is stored as an ISO timestamp string
    assert raw["updated_at"] >= "2026-01-01T00:00:00"

    fetched = get_meeting(saved.id)
    assert fetched is not None
    assert fetched.id == saved.id
    assert fetched.title == "Team sync"

    # Missing id returns None
    assert get_meeting("does-not-exist") is None


def test_save_meeting_preserves_provided_id_and_created_at(monkeypatch, tmp_path):
    monkeypatch.setattr("app.config.SETTINGS.MEETINGS_DIR", str(tmp_path / "meetings"))

    meeting = _new_meeting("Kept id", meeting_id="fixed-id-123")
    saved = save_meeting(meeting)

    assert saved.id == "fixed-id-123"
    assert get_meeting("fixed-id-123") is not None


def test_list_meetings_sorted_by_updated_at_descending(monkeypatch, tmp_path):
    monkeypatch.setattr("app.config.SETTINGS.MEETINGS_DIR", str(tmp_path / "meetings"))

    m1 = save_meeting(_new_meeting("First", meeting_id="id-1"))
    m2 = save_meeting(_new_meeting("Second", meeting_id="id-2"))

    listed = list_meetings()
    titles = [m.title for m in listed]
    assert titles == ["Second", "First"]
    assert listed[0].updated_at >= listed[1].updated_at


def test_update_meeting_merges_patch_and_touches_updated_at(monkeypatch, tmp_path):
    monkeypatch.setattr("app.config.SETTINGS.MEETINGS_DIR", str(tmp_path / "meetings"))

    meeting = save_meeting(_new_meeting("Original", meeting_id="upd-1"))
    original_updated = meeting.updated_at

    updated = update_meeting("upd-1", {"title": "Renamed", "transcript": "bonjour"})

    assert updated is not None
    assert updated.title == "Renamed"
    assert updated.transcript == "bonjour"
    assert updated.updated_at > original_updated

    persisted = get_meeting("upd-1")
    assert persisted.title == "Renamed"
    assert persisted.transcript == "bonjour"

    # Missing id returns None
    assert update_meeting("no-such-id", {"title": "x"}) is None


def test_update_meeting_rejects_invalid_patch(monkeypatch, tmp_path):
    monkeypatch.setattr("app.config.SETTINGS.MEETINGS_DIR", str(tmp_path / "meetings"))

    meeting = save_meeting(_new_meeting("Original", meeting_id="upd-bad"))
    file_path = tmp_path / "meetings" / "upd-bad.json"

    # A patch with a wrongly typed value must raise ValidationError and must
    # not corrupt the stored meeting file.
    with pytest.raises(ValidationError):
        update_meeting("upd-bad", {"transcript": 123})

    persisted = get_meeting("upd-bad")
    assert persisted is not None
    assert persisted.title == "Original"
    assert persisted.transcript is None
    assert file_path.exists()
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    assert raw["title"] == "Original"


def test_list_meetings_skips_corrupt_file(monkeypatch, tmp_path):
    monkeypatch.setattr("app.config.SETTINGS.MEETINGS_DIR", str(tmp_path / "meetings"))

    save_meeting(_new_meeting("Valid meeting", meeting_id="good-1"))

    # Plant a malformed JSON file next to the valid meeting.
    corrupt_path = tmp_path / "meetings" / "bad-2.json"
    corrupt_path.write_text("{not valid json", encoding="utf-8")

    # Listing must not crash and must return only the valid meeting.
    listed = list_meetings()
    assert [m.id for m in listed] == ["good-1"]
    assert listed[0].title == "Valid meeting"
