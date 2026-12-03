"""Local JSON meeting storage.

Meetings are stored as individual JSON files under ``SETTINGS.MEETINGS_DIR``
(one file per meeting, named ``<id>.json``). Writes are atomic: the payload is
written to a temp file in the same directory and then renamed over the target,
so a crash mid-write can never leave a corrupted meeting file behind.

No external database is used; everything lives on the local filesystem.
"""

import os
import tempfile
import uuid
from datetime import datetime
from typing import List, Optional

from app.config import SETTINGS
from app.models import Meeting


def _meetings_dir() -> str:
    """Resolve the meetings directory (read at call time so it can be overridden)."""
    return SETTINGS.MEETINGS_DIR


def _ensure_dir() -> None:
    os.makedirs(_meetings_dir(), exist_ok=True)


def _meeting_path(meeting_id: str) -> str:
    return os.path.join(_meetings_dir(), f"{meeting_id}.json")


def _now() -> datetime:
    return datetime.now()


def save_meeting(meeting: Meeting) -> Meeting:
    """Persist a meeting, generating a UUID4 id and timestamps when needed.

    The meeting is written atomically (temp file + rename) to
    ``<MEETINGS_DIR>/<id>.json``. Returns the persisted meeting (with id and
    timestamps populated).
    """
    if not meeting.id:
        meeting.id = str(uuid.uuid4())

    now = _now()
    if meeting.created_at is None:
        meeting.created_at = now
    meeting.updated_at = now

    _ensure_dir()
    path = _meeting_path(meeting.id)

    # Atomic write: temp file in the same directory, then rename.
    payload = meeting.model_dump_json()
    fd, tmp_path = tempfile.mkstemp(dir=_meetings_dir(), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            tmp_file.write(payload)
        os.replace(tmp_path, path)
    except BaseException:
        # Clean up the temp file if anything went wrong before the rename.
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise

    return meeting


def list_meetings() -> List[Meeting]:
    """Return all meetings sorted by ``updated_at`` descending."""
    directory = _meetings_dir()
    if not os.path.isdir(directory):
        return []

    meetings: List[Meeting] = []
    for name in os.listdir(directory):
        if not name.endswith(".json"):
            continue
        path = os.path.join(directory, name)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                meetings.append(Meeting.model_validate_json(fh.read()))
        except (OSError, ValueError):
            # Skip unreadable or malformed files so a single bad file doesn't
            # break listing every meeting.
            continue

    meetings.sort(key=lambda m: m.updated_at, reverse=True)
    return meetings


def get_meeting(meeting_id: str) -> Optional[Meeting]:
    """Read a single meeting by id; ``None`` when it does not exist."""
    path = _meeting_path(meeting_id)
    if not os.path.isfile(path):
        return None
    with open(path, "r", encoding="utf-8") as fh:
        return Meeting.model_validate_json(fh.read())


def update_meeting(meeting_id: str, patch: dict) -> Optional[Meeting]:
    """Merge ``patch`` fields into an existing meeting and save it.

    ``updated_at`` is refreshed to now. Returns the updated meeting, or ``None``
    when no meeting exists for ``meeting_id``.

    The patch is validated through Pydantic (strict) before saving, so an
    invalid patch (e.g. ``{"transcript": 123}``) raises ``ValidationError``
    instead of silently corrupting the meeting file. ``id`` is the storage key
    (the file name) and must not be changed by a patch.
    """
    existing = get_meeting(meeting_id)
    if existing is None:
        return None

    # ``id`` is the storage key (the file name); it must not be changed by a patch.
    update_data = {k: v for k, v in patch.items() if k != "id"}

    # Validate the merged values through Pydantic before saving so an invalid
    # patch raises ``ValidationError`` rather than corrupting the stored file.
    merged = existing.model_dump()
    merged.update(update_data)
    existing = Meeting.model_validate(merged, strict=True)

    existing.updated_at = _now()
    return save_meeting(existing)
