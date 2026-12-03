"""Shared Pydantic data models for the meeting assistant.

- Meeting: a recorded meeting with an optional transcript and summary.
- Summary: structured output of a meeting summary.
- ActionItem: a single actionable item extracted from a meeting.
"""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ActionItem(BaseModel):
    id: str
    task: str
    owner: Optional[str] = None
    due: Optional[str] = None
    status: str = "open"


class Summary(BaseModel):
    goal: str
    action_items: List[ActionItem] = Field(default_factory=list)
    decisions: List[str] = Field(default_factory=list)
    key_points: List[str] = Field(default_factory=list)
    language: str


class Meeting(BaseModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    audio_path: Optional[str] = None
    transcript: Optional[str] = None
    summary: Optional[Summary] = None
