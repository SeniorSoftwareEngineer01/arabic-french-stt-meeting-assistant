# Arabic-French STT + Local LLM Meeting Assistant

A local, offline-first meeting assistant that transcribes Arabic and French
audio meetings and summarizes them with a local LLM via llama.cpp (GGUF, CPU).
Everything runs on a normal PC - no Ollama, no cloud services, no external
database. All meeting data is stored locally as JSON files under
`data/meetings/`.

## Purpose

Record or upload a meeting audio file, transcribe it (Arabic / French, with
Darija best-effort), generate a summary using a local GGUF model served by
llama.cpp, and view/edit meetings through a React frontend. The backend is a
FastAPI service; the frontend is a Vite + React app.

## Architecture

```text
Client (browser, React + Vite, :5173)
        |
        | HTTP / WebSocket
        v
+-----------------------------------------------+
|              Backend (FastAPI, :8000)         |
|                                               |
|  Orchestrator  -->  Transcriber  -->  Summarizer
|    (meeting       (faster-whisper    (llama.cpp /
|     CRUD/pipeline)   STT)              GGUF model)
|        |                 |                 |
|        |  local JSON     |                 |
|        v  storage         v                 |
|  Storage  <-------------+-------------------+
|  (data/meetings/*.JSON)        llama.cpp server
+-----------------------------------------------+  (LLAMA_BASE_URL)
        |
        | serves GGUF model (CPU only)
        v
   llama.cpp (local, GGUF)
```

Data flow: **Orchestrator → Transcriber → Summarizer → Storage → UI**

- **Orchestrator** (FastAPI): meeting CRUD, transcribe/summarize pipeline,
  WebSocket hub for real-time updates.
- **Transcriber** (faster-whisper / Whisper): converts meeting audio to text
  (Arabic, French; Darija best-effort).
- **Summarizer** (llama.cpp GGUF): produces a meeting summary from the
  transcript via the local llama.cpp server.
- **Storage**: JSON files under `data/meetings/` (no external database).
- **UI** (React + Vite): create meetings, upload audio, view transcripts and
  summaries.

## Prerequisites

- Python 3.10+
- Node.js 18+
- A local GGUF model for llama.cpp (see below)
- llama.cpp server running locally (CPU only)

No GPU is required.

## 1. Download a GGUF model for llama.cpp

Download a quantized GGUF model from Hugging Face, for example:

- Qwen2.5-3B-Q4_K_M
- Llama-3.2-3B-Q4_K_M

Example (using `curl` or your browser):

```text
curl -L -o models/Qwen2.5-3B-Q4_K_M.gguf \
  https://huggingface.co/Qwen/Qwen2.5-3B-GGUF/resolve/main/Qwen2.5-3B-Q4_K_M.gguf
```

Place the `.gguf` file somewhere on your machine (e.g. `backend/models/` or
any folder) and note its absolute path.

Start the llama.cpp server locally (CPU) so the backend can reach it:

```text
./llama-server -m path/to/Qwen2.5-3B-Q4_K_M.gguf --host 127.0.0.1 --port 8000
```

## 2. Set `LLAMA_MODEL_PATH` in backend `.env`

Create `backend/.env` (based on `backend/app/config.py`, which reads `.env`):

```env
# Local llama.cpp server that powers summarization
LLAMA_BASE_URL=http://127.0.0.1:8000
LLAMA_MODEL_PATH=/absolute/path/to/Qwen2.5-3B-Q4_K_M.gguf
```

- `LLAMA_BASE_URL` — URL of the running llama.cpp server (default
  `http://127.0.0.1:8000` in code; override via `.env` if needed).
- `LLAMA_MODEL_PATH` — absolute path to your downloaded GGUF model file.

The backend reads these from `backend/.env` at startup.

## 3. Run backend and frontend

Use the PowerShell run scripts in `scripts/`. Open two PowerShell terminals
(in the repository root).

### Backend

```powershell
.\scripts\run_backend.ps1
```

This creates `backend/.venv` if missing, installs
`backend/requirements.txt`, and starts

```text
uvicorn app.main:app --reload --port 8000
```

from `backend/`.

Backend URL: `http://127.0.0.1:8000` (API docs at `/docs`).

### Frontend

```powershell
.\scripts\run_frontend.ps1
```

This ensures `frontend/node_modules` exists (running `npm install` if missing)
and starts

```text
npm run dev -- --port 5173
```

from `frontend/`.

Frontend URL: `http://localhost:5173`.

> Make sure the backend is running before opening the frontend.

## 4. Transcribe a meeting and summarize it

1. Start the backend and frontend (see section 3).
2. Open `http://localhost:5173` in your browser.
3. Create a new meeting (give it a title and language: Arabic or French).
4. Upload the meeting audio file (or record it).
5. The backend transcribes the audio via faster-whisper and stores the
   transcript under `data/meetings/`.
6. Request a summary — the backend calls the local llama.cpp server (GGUF,
   CPU) and stores the summary with the meeting.
7. View the transcript and summary in the UI; updates stream over WebSocket.

All data stays local as JSON files under `data/meetings/`.

## Known limitation

**Darija is best-effort.** Whisper has limited Darija (Moroccan Arabic)
support, so Darija transcripts may be less accurate than Modern Standard
Arabic or French. For best results, use Modern Standard Arabic or French
audio.

## No Ollama, no cloud, all local

- LLM inference runs through llama.cpp directly (GGUF, CPU) — **no Ollama**.
- No cloud services are used.
- All data is stored locally as JSON under `data/meetings/`.
- Works on a normal PC (CPU only, no GPU required).
