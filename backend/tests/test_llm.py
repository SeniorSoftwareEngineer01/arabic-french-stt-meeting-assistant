"""TDD tests for the llama.cpp LLM client (app.llm.summarize_meeting) and the
POST /summarize endpoint.

httpx.post is mocked so no real llama.cpp server (and no GGUF model) is
required to run these tests.
"""

import json
from unittest.mock import Mock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import SETTINGS
from app.main import app
from app.models import ActionItem, Summary
from app.llm import summarize_meeting


def _fake_completion(content: str) -> Mock:
    """Return a mock httpx.Response whose .json() yields a llama.cpp body."""
    response = Mock()
    response.json.return_value = {"content": content}
    return response


@patch("app.llm.httpx.post")
def test_summarize_meeting_posts_to_completion_endpoint(mock_post):
    """summarize_meeting calls httpx.post at {LLAMA_BASE_URL}/completion with a
    proper JSON payload (model, prompt, n_predict, temperature, stop)."""
    mock_post.return_value = _fake_completion(
        json.dumps(
            {
                "goal": "Decide next steps",
                "action_items": [],
                "decisions": [],
                "key_points": [],
            }
        )
    )

    summarize_meeting("Review the transcript.", "fr")

    mock_post.assert_called_once()
    url = mock_post.call_args.args[0]
    payload = mock_post.call_args.kwargs["json"]
    assert url == f"{SETTINGS.LLAMA_BASE_URL}/completion"
    assert payload["model"] == SETTINGS.LLAMA_MODEL_PATH
    assert "Review the transcript." in payload["prompt"]
    assert payload["n_predict"] == 512
    assert payload["temperature"] == 0.3
    assert payload["stop"] == ["\n\n", "```"]


@patch("app.llm.httpx.post")
def test_summarize_meeting_parses_completion_into_summary(mock_post):
    """The JSON completion is parsed into a Summary Pydantic model."""
    mock_post.return_value = _fake_completion(
        json.dumps(
            {
                "goal": "Launch the project",
                "action_items": [
                    {
                        "id": "a1",
                        "task": "Write report",
                        "owner": "Sam",
                        "due": "2026-12-10",
                        "status": "open",
                    }
                ],
                "decisions": ["Use Whisper base"],
                "key_points": ["Arabic and French supported"],
            }
        )
    )

    summary = summarize_meeting("Transcript text.", "fr")

    assert isinstance(summary, Summary)
    assert summary.goal == "Launch the project"
    assert summary.language == "fr"
    assert summary.action_items == [
        ActionItem(id="a1", task="Write report", owner="Sam", due="2026-12-10", status="open")
    ]
    assert summary.decisions == ["Use Whisper base"]
    assert summary.key_points == ["Arabic and French supported"]


@patch("app.llm.httpx.post")
def test_summarize_meeting_arabic_prompt(mock_post):
    """language "ar" builds an Arabic (Fusha) prompt."""
    mock_post.return_value = _fake_completion(
        json.dumps({"goal": "g", "action_items": [], "decisions": [], "key_points": []})
    )

    summarize_meeting("نص الاجتماع", "ar")

    prompt = mock_post.call_args.kwargs["json"]["prompt"]
    assert "العربية الفصحى" in prompt or "مساعد" in prompt
    assert "JSON" in prompt


@patch("app.llm.httpx.post")
def test_summarize_meeting_french_prompt(mock_post):
    """language "fr" builds a French prompt."""
    mock_post.return_value = _fake_completion(
        json.dumps({"goal": "g", "action_items": [], "decisions": [], "key_points": []})
    )

    summarize_meeting("Transcription de la réunion", "fr")

    prompt = mock_post.call_args.kwargs["json"]["prompt"]
    assert "français" in prompt.lower()
    assert "JSON" in prompt


@patch("app.llm.httpx.post")
def test_summarize_meeting_invalid_json_raises_clear_error(mock_post):
    """Missing/invalid JSON from llama.cpp raises a clear error, not a crash."""
    mock_post.return_value = _fake_completion("this is not json {")

    with pytest.raises(ValueError, match="not valid JSON"):
        summarize_meeting("Transcript text.", "fr")


@patch("app.llm.httpx.post")
def test_summarize_meeting_missing_content_raises_clear_error(mock_post):
    """A llama.cpp body without completion content raises a clear error."""
    response = Mock()
    response.json.return_value = {}
    mock_post.return_value = response

    with pytest.raises(ValueError, match="no completion content"):
        summarize_meeting("Transcript text.", "fr")


@patch("app.llm.httpx.post")
def test_summarize_meeting_non_dict_body_raises_clear_error(mock_post):
    """A non-dict llama.cpp response body raises a clear error, not a crash."""
    response = Mock()
    response.json.return_value = ["a", "list", "body"]
    mock_post.return_value = response

    with pytest.raises(ValueError, match="unexpected response body"):
        summarize_meeting("Transcript text.", "fr")


@patch("app.llm.httpx.post")
def test_summarize_meeting_non_dict_completion_raises_clear_error(mock_post):
    """A llama.cpp completion that is valid JSON but not an object raises a clear error."""
    mock_post.return_value = _fake_completion(json.dumps([1, 2, 3]))

    with pytest.raises(ValueError, match="is not a JSON object"):
        summarize_meeting("Transcript text.", "fr")


@patch("app.llm.httpx.post")
def test_summarize_meeting_unreachable_raises_runtime_error(mock_post):
    """llama.cpp unreachable raises RuntimeError 'llama.cpp server not reachable at {url}'."""
    mock_post.side_effect = httpx.ConnectError("Connection refused")

    url = f"{SETTINGS.LLAMA_BASE_URL}/completion"
    with pytest.raises(RuntimeError, match=f"llama.cpp server not reachable at {url}"):
        summarize_meeting("Transcript text.", "fr")


def test_summarize_endpoint_success_returns_summary_json():
    """POST /summarize returns Summary JSON (200) when llama.cpp responds."""
    with patch("app.llm.httpx.post") as mock_post:
        mock_post.return_value = _fake_completion(
            json.dumps(
                {
                    "goal": "Decide next steps",
                    "action_items": [],
                    "decisions": ["Adopt Whisper"],
                    "key_points": ["Arabic and French"],
                }
            )
        )
        client = TestClient(app)
        response = client.post(
            "/summarize",
            json={"transcript": "Meeting transcript text.", "language": "fr"},
        )
        assert response.status_code == 200
        body = response.json()
        assert body["goal"] == "Decide next steps"
        assert body["language"] == "fr"
        assert body["decisions"] == ["Adopt Whisper"]


def test_summarize_endpoint_unreachable_returns_503():
    """POST /summarize returns HTTP 503 when llama.cpp is unreachable."""
    with patch("app.llm.httpx.post") as mock_post:
        mock_post.side_effect = httpx.ConnectError("Connection refused")
        client = TestClient(app)
        response = client.post(
            "/summarize",
            json={"transcript": "Meeting transcript text.", "language": "fr"},
        )
        assert response.status_code == 503
        assert "llama.cpp server not reachable" in response.json()["detail"]
