"""Tests for the shared application settings (config.py)."""

from app.config import SETTINGS


def test_whisper_model_default():
    assert SETTINGS.WHISPER_MODEL == "base"


def test_settings_field_defaults():
    assert SETTINGS.LLAMA_BASE_URL == "http://127.0.0.1:8080"
    assert SETTINGS.LLAMA_MODEL_PATH == ""
    assert SETTINGS.MEETINGS_DIR == "data/meetings"
    assert SETTINGS.BACKEND_PORT == 8000
    assert SETTINGS.FRONTEND_PORT == 5173
    assert SETTINGS.MAX_AUDIO_DURATION_MINUTES == 120
