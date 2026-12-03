"""Shared application settings for the Arabic-French STT + Local LLM Meeting Assistant.

All settings are read from environment variables when present, otherwise the
defaults below apply. Everything here is stored locally - no cloud credentials.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    WHISPER_MODEL: str = "base"
    LLAMA_BASE_URL: str = "http://127.0.0.1:8080"
    LLAMA_MODEL_PATH: str = ""
    MEETINGS_DIR: str = "data/meetings"
    BACKEND_PORT: int = 8000
    FRONTEND_PORT: int = 5173
    MAX_AUDIO_DURATION_MINUTES: int = 120

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


SETTINGS = Settings()
