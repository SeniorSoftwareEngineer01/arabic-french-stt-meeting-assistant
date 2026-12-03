"""Tests for the shared Pydantic data models (models.py)."""

from app.models import ActionItem, Meeting, Summary


def test_meeting_creation():
    m = Meeting(
        id="t",
        title="x",
        created_at="2026-01-01",
        updated_at="2026-01-01",
    )
    assert m.id == "t"
    assert m.title == "x"
    assert m.audio_path is None
    assert m.transcript is None
    assert m.summary is None


def test_action_item_default_status_is_open():
    a = ActionItem(id="a1", task="Review meeting notes")
    assert a.id == "a1"
    assert a.task == "Review meeting notes"
    assert a.owner is None
    assert a.due is None
    assert a.status == "open"


def test_action_item_with_owner_and_due():
    a = ActionItem(id="a2", task="Send summary", owner="Alice", due="2026-01-05", status="done")
    assert a.status == "done"
    assert a.owner == "Alice"
    assert a.due == "2026-01-05"


def test_summary_creation():
    s = Summary(
        goal="Decide next steps",
        action_items=[],
        decisions=["Adopt Whisper base"],
        key_points=["Arabic and French supported"],
        language="fr",
    )
    assert s.goal == "Decide next steps"
    assert s.language == "fr"
    assert s.decisions == ["Adopt Whisper base"]
    assert s.key_points == ["Arabic and French supported"]
