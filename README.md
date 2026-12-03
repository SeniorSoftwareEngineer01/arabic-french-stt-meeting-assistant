# Arabic-French STT + Local LLM Meeting Assistant

A local-first meeting assistant that transcribes Arabic and French audio and
summarizes meetings using a local LLM — **no Ollama, no cloud, everything runs
on your CPU**. All meeting data is stored locally as JSON files under
`data/meetings/`.

## Purpose

Record (or upload) a meeting audio file, transcribe it with faster-whisper
(Arabic `ar` and French `fr` supported), then generate a structured summary
(goal, action items, decisions, key points) with a llama.cpp GGUF model running
locally. A React frontend lets you create meetings, upload audio, view
transcripts and summaries, and get real-time updates over WebSocket.

## Architecture

Text diagram of the request flow:

```
Orchestrator → Transcriber → Summarizer → Storage → UI
```

More detailed view:

```
Browser (UI, http://localhost:5173)
        │  HTTP (REST) + WebSocket
        ▼
┌───────────────┐        HTTP        ┌─────────────────────┐
│   React UI    │ ◄─────────────────►│ FastAPI backend     │
│ (meetings, WS │   on port 8000     │ (Orchestrator, port │
│  updates)     │                    │  8000, /docs)       │
└───────┬───────┘                    └──────────┬──────────┘
        │                                       │
        │ transcript/audio                      │ summary request
        ▼                                       ▼
┌─────────────────┐                     ┌──────────────────┐
│   Transcriber   │                     │   Summarizer     │
│ faster-whisper  │                     │ llama.cpp server │
│   (ar / fr)     │   HTTP /completion│   (GGUF, CPU)    │
└────────┬────────┘                     └────────┬─────────┘
         │                                       │
         └───────────────┬───────────────────────┘
                         ▼
              ┌──────────────────┐
              │   Storage        │
              │ JSON under       │
              │ data/meetings/   │
              └──────────────────┘
```

The FastAPI backend orchestrates everything: it transcribes audio via
faster-whisper, summarizes transcripts via a llama.cpp HTTP server
(`POST /completion`), and persists meetings as JSON files in `data/meetings/`.

## Prerequisites

- Python 3.10+
- Node.js 18+
- A local llama.cpp server binary (CPU) running with a GGUF model
  (see below). No GPU required.

## 1. Download a GGUF model for llama.cpp

The backend calls a llama.cpp HTTP server directly (no Ollama). Download a
quantized GGUF model from Hugging Face, for example:

- `Qwen2.5-3B-Q4_K_M.gguf`
- `Llama-3.2-3B-Q4_K_M.gguf`

Search Hugging Face for "Qwen2.5-3B-Q4_K_M GGUF" or
"Llama-3.2-3B-Q4_K_M GGUF" and pick a GGUF file (e.g. from a `QuantFactory`
or similar GGUF repository), then place it somewhere on your PC, e.g.:

```
C:\Users\<you>\models\Qwen2.5-3B-Q4_K_M.gguf
```

Run the llama.cpp server with your model (example, adjust the path):

```
.\llama-server.exe -m C:\Users\<you>\models\Qwen2.5-3B-Q4_K_M.gguf --host 127.0.0.1 --port 8000
```

## 2. Configure `backend/.env`

Create `backend/.env` (it is git-ignored) and point it at your GGUF model and
the llama.cpp server:

```
LLAMA_BASE_URL=http://127.0.0.1:8000
LLAMA_MODEL_PATH=C:\Users\<you>\models\Qwen2.5-3B-Q4_K_M.gguf
```

- `LLAMA_BASE_URL` — address of the llama.cpp HTTP server the backend calls
  for summarization (example above uses `http://127.0.0.1:8000`; the FastAPI
  backend itself also runs on port 8000, so if both are local, run llama.cpp
  on another port such as 8080 and set `LLAMA_BASE_URL` to match).
- `LLAMA_MODEL_PATH` — path to your downloaded GGUF model file, passed as the
  `model` field in each completion request.

Other settings (`WHISPER_MODEL`, `MEETINGS_DIR`, ports) have sensible defaults
in `backend/app/config.py`.

## 3. Run backend and frontend

Use the PowerShell run scripts in `scripts/`:

### Backend

```powershell
.\scripts\run_backend.ps1
```

Creates `backend/.venv` if missing, installs `backend/requirements.txt`, then
starts `uvicorn app.main:app --reload --port 8000` from `backend/`.

Backend URL: `http://127.0.0.1:8000` (interactive API docs at
`http://127.0.0.1:8000/docs`).

### Frontend

```powershell
.\scripts\run_frontend.ps1
```

Runs `npm install` if `frontend/node_modules` is missing, then starts
`npm run dev -- --port 5173` from `frontend/`.

Frontend URL: `http://localhost:5173`. Make sure the backend is running first.

## 4. Transcribe a meeting and summarize it

1. Open the frontend at `http://localhost:5173`.
2. Create a new meeting (give it a title).
3. Upload the meeting audio (WAV and other faster-whisper-supported formats)
   and choose the language: `ar` (Arabic), `fr` (French), or leave it blank
   for auto-detection.
4. Wait for the transcript to appear (broadcast live over WebSocket).
5. Click "Summarize" to generate the structured summary via the local llama.cpp
   model.

The same flow is available through the backend HTTP API:
`POST /transcribe`, `POST /meetings`, `POST /meetings/{id}/transcribe`,
`POST /meetings/{id}/summarize`. Meetings are persisted as JSON under
`data/meetings/`.

## Known limitations

- **Darija:** Whisper has limited Darija (Moroccan Arabic) support; Darija
  transcription is best-effort. Summarization falls back to the French prompt
  for Darija.
- Summarization requires a running llama.cpp server; without it, the summarize
  endpoints return an error (503) instead of failing silently.

## Local-only statement

No Ollama, no cloud services, and no external database are used. The LLM runs
through llama.cpp directly (GGUF, CPU), all audio and transcripts are processed
locally, and every meeting is stored as a JSON file under `data/meetings/`.
