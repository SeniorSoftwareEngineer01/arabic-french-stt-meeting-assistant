"""Minimal FastAPI application for the meeting assistant backend.

Tasks 2-6 add routes to this app. For now it exposes a single health endpoint.
"""

from fastapi import FastAPI

app = FastAPI(title="Arabic-French STT + Local LLM Meeting Assistant")


@app.get("/health")
def health():
    """Health check endpoint."""
    return {"status": "ok"}
