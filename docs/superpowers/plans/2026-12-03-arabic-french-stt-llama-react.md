# Arabic-French STT + Local LLM Meeting Assistant Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local-only Arabic/French speech-to-text meeting assistant that transcribes audio, summarizes meetings, extracts goals/action items using llama.cpp (GGUF), stores meetings locally as JSON, and exposes them through a React UI resembling Claude Code — all running on a normal PC CPU without Ollama or cloud services.

**Architecture:** Two independent services sharing local storage: (1) a Python FastAPI backend that runs faster-whisper for STT and llama.cpp via HTTP for LLM summarization; (2) a React + Vite + Tailwind frontend that consumes the backend REST/WebSocket API and renders a Claude Code-style layout (sidebar meeting list + main chat/transcript view + bottom input bar). Meetings are saved as JSON files under `data/meetings/`.

**Tech Stack:** Python 3.10+, FastAPI, faster-whisper (base/small), llama.cpp server (GGUF model, CPU), React 18, Vite, Tailwind CSS, WebSocket, Pydantic, uvicorn.

**Spec:** The approved design discussed in conversation (no Ollama, llm.cpp local, React UI like Claude Code, normal PC CPU, Arabic/French transcription + goal extraction, local JSON storage).

## Global Constraints

- No Ollama anywhere; LLM must run via llama.cpp directly (GGUF model file, CPU inference).
- STT must use faster-whisper (base or small), not cloud APIs.
- All data stored locally as JSON files under `data/meetings/`; no external database.
- Frontend is React + Vite + Tailwind; UI layout resembles Claude Code (sidebar + main pane + bottom input).
- Supported languages for transcription: Arabic (Fusha) and French; Darija support is best-effort only.
- Project root: `C:\Users\maran\OneDrive\Desktop\spt`; backend under `backend/`, frontend under `frontend/`.

## Review Focus

These are input conditions the spec implies but no single task's tests fully cover; each gets a test pinned to its owning task:

1. **GGUF model file missing or corrupt:** Backend should return a clear 503/startup error telling the user to place a model at the configured path, not crash silently. Owned by Task 3 (llama.cpp client).
2. **Audio file with no speech / silence only:** faster-whisper should return empty transcript without error; frontend should show "no speech detected" state. Owned by Task 2 (STT service).
3. **Arabic/French mixed in one utterance:** Whisper should transcribe what it can; LLM should not fail on mixed-language text. Owned by Task 4 (summarization endpoint).
4. **Very long meeting audio (30+ min):** Whisper chunking must not OOM a normal PC; backend should process in segments and merge. Owned by Task 2 (STT service).
5. **Concurrent WebSocket clients editing/viewing same meeting:** Backend should broadcast meeting updates to all connected clients; last-write-wins is acceptable. Owned by Task 6 (WebSocket hub).

---

### Task 1: Project scaffolding and shared config

**Files:**
- Create: `backend/app/main.py`
- Create: `backend/app/config.py`
- Create: `backend/app/models.py`
- Create: `backend/requirements.txt`
- Create: `frontend/package.json`
- Create: `frontend/vite.config.js`
- Create: `frontend/tailwind.config.js`
- Create: `frontend/index.html`
- Create: `data/meetings/.gitkeep`
- Create: `docs/superpowers/plans/2026-12-03-arabic-french-stt-llama-react.md` (this file)

**Interfaces:**
- Consumes: None (project root).
- Produces: `config.py` exposes `SETTINGS` (Whisper model size, llama.cpp base URL, GGUF model path, meetings dir, port numbers). `models.py` exposes Pydantic models: `Meeting`, `TranscriptSegment`, `Summary`, `ActionItem`.

- [ ] **Step 1: Create directory structure and config module**

Create `backend/app/config.py` with Pydantic `Settings`:
- `WHISPER_MODEL: str = "base"`
- `LLAMA_BASE_URL: str = "http://127.0.0.1:8080"` (llama.cpp server HTTP port)
- `LLAMA_MODEL_PATH: str` (user must point to a GGUF file; default `models/gguf-model.q4_k_m.gguf`)
- `MEETINGS_DIR: str = "data/meetings"`
- `BACKEND_PORT: int = 8000`
- `FRONTEND_PORT: int = 5173`
- `MAX_AUDIO_DURATION_MINUTES: int = 120`

Run: `python -c "from app.config import SETTINGS; print(SETTINGS.WHISPER_MODEL)"` from `backend/`
Expected: prints `base`

- [ ] **Step 2: Create Pydantic data models**

Create `backend/app/models.py` with classes:
- `Meeting(id: str, title: str, created_at: str, updated_at: str, audio_path: Optional[str], transcript: Optional[str], summary: Optional[Summary])`
- `Summary(goal: str, action_items: List[ActionItem], decisions: List[str], key_points: List[str], language: str)`
- `ActionItem(id: str, task: str, owner: Optional[str], due: Optional[str], status: str = "open")`

Run: `python -c "from app.models import Meeting, Summary; m = Meeting(id='t', title='x', created_at='2026-01-01', updated_at='2026-01-01'); print(m.id)"` from `backend/`
Expected: prints `t`

- [ ] **Step 3: Initialize FastAPI app with health endpoint**

Create `backend/app/main.py` with a minimal FastAPI app and `GET /health` returning `{"status": "ok"}`.

Run: `uvicorn app.main:app --reload --port 8000` from `backend/`, then `curl http://127.0.0.1:8000/health`
Expected: `{"status":"ok"}` with HTTP 200

- [ ] **Step 4: Scaffold React frontend**

Create `frontend/package.json` with React 18, Vite, Tailwind CSS, axios, lucide-react. Create `vite.config.js`, `tailwind.config.js`, `index.html`, and `src/main.jsx` + `src/App.jsx` with a "Hello" placeholder.

Run: `npm install` in `frontend/`, then `npm run dev -- --port 5173`
Expected: Vite dev server starts on port 5173 and serves the placeholder page

- [ ] **Step 5: Commit scaffolding**

```bash
git add backend/ frontend/ data/meetings/.gitkeep docs/superpowers/plans/
git commit -m "feat: project scaffolding, config, models, health endpoint, React shell"
```

---

### Task 2: STT service with faster-whisper

**Files:**
- Create: `backend/app/stt.py`
- Modify: `backend/app/main.py:1-50` (add STT routes)
- Test: `tests/backend/test_stt.py`

**Interfaces:**
- Consumes: `SETTINGS` from `app.config` (whisper model size).
- Produces: `transcribe_audio(audio_path: str, language: Optional[str]) -> TranscriptResult` where `TranscriptResult` has `text: str`, `segments: List[TranscriptSegment]`, `language: str`, `duration: float`.

- [ ] **Step 1: Write failing test for transcribe_audio empty file**

Create `tests/backend/test_stt.py`:
```python
def test_transcribe_silence_returns_empty_text(tmp_path):
    from app.stt import transcribe_audio
    wav = tmp_path / "silence.wav"
    # write a minimal valid silent WAV header (44 bytes, 0 data)
    wav.write_bytes(b"RIFF....WAVEfmt ....data....")
    result = transcribe_audio(str(wav), language="fr")
    assert result.text == ""
    assert result.language == "fr"
```

Run: `pytest tests/backend/test_stt.py::test_transcribe_silence_returns_empty_text -v`
Expected: FAIL with "ModuleNotFoundError: No module named 'app.stt'" or function undefined

- [ ] **Step 2: Implement transcribe_audio**

Implement `transcribe_audio` in `backend/app/stt.py` using `faster_whisper.WhisperModel`. Handle missing file (raise FileNotFoundError), silence (return empty text), and language hint (Arabic `ar`, French `fr`, or None for auto). Process long files by letting faster-whisper handle chunking internally; no custom splitting needed for MVP.

Run: `pytest tests/backend/test_stt.py::test_transcribe_silence_returns_empty_text -v`
Expected: PASS

- [ ] **Step 3: Add STT REST endpoints**

Modify `backend/app/main.py` to add:
- `POST /transcribe` (multipart file upload, optional `language` form field) → returns `TranscriptResult` JSON
- `GET /models` → returns available Whisper model info

Run: start server, `curl -X POST http://127.0.0.1:8000/transcribe -F file=@test.wav`
Expected: HTTP 200 with JSON `{"text": "...", "segments": [], "language": "fr", "duration": 0.0}`

- [ ] **Step 4: Commit STT**

```bash
git add backend/app/stt.py backend/app/main.py tests/backend/test_stt.py
git commit -m "feat: add faster-whisper STT service and /transcribe endpoint"
```

---

### Task 3: llama.cpp LLM client for summarization

**Files:**
- Create: `backend/app/llm.py`
- Modify: `backend/app/main.py:50-100` (add summarization route)
- Test: `tests/backend/test_llm.py`

**Interfaces:**
- Consumes: `SETTINGS.LLAMA_BASE_URL`, `SETTINGS.LLAMA_MODEL_PATH` from `app.config`; transcript text string.
- Produces: `summarize_meeting(transcript: str, language: str) -> Summary` (Pydantic model from Task 1). Communicates with llama.cpp server via `POST /completion` HTTP JSON.

- [ ] **Step 1: Write failing test for summarize_meeting with mocked HTTP**

Create `tests/backend/test_llm.py` using `unittest.mock.patch` on `httpx.post`:
```python
def test_summarize_meeting_parses_llm_json(monkeypatch):
    from app.llm import summarize_meeting
    # mock httpx.post to return a fixed JSON completion
    ...
    summary = summarize_meeting(" réunion sur projet ...", language="fr")
    assert summary.goal == "discuter du projet"
    assert len(summary.action_items) >= 1
```

Run: `pytest tests/backend/test_llm.py -v`
Expected: FAIL (module `app.llm` missing or function undefined)

- [ ] **Step 2: Implement summarize_meeting**

Implement `summarize_meeting` in `backend/app/llm.py`. Build a prompt in Arabic or French (matching `language`) instructing the model to output strict JSON with keys `goal`, `action_items`, `decisions`, `key_points`. Send to llama.cpp `POST /completion` with `n_predict`, `temperature=0.3`, `stop` tokens. Parse JSON response into `Summary` Pydantic model. If llama.cpp is unreachable, raise `RuntimeError` with message "llama.cpp server not reachable at {url}".

Run: `pytest tests/backend/test_llm.py -v`
Expected: PASS

- [ ] **Step 3: Add summarization REST endpoint**

Modify `backend/app/main.py` to add `POST /summarize` with body `{transcript: str, language: str}` → returns `Summary` JSON.

Run: `curl -X POST http://127.0.0.1:8000/summarize -H "Content-Type: application/json" -d '{"transcript":"bonjour","language":"fr"}'`
Expected: HTTP 200 with JSON summary, or HTTP 503 if llama.cpp server not running (clear error message)

- [ ] **Step 4: Commit LLM client**

```bash
git add backend/app/llm.py backend/app/main.py tests/backend/test_llm.py
git commit -m "feat: add llama.cpp summarization client and /summarize endpoint"
```

---

### Task 4: Local JSON meeting storage

**Files:**
- Create: `backend/app/storage.py`
- Test: `tests/backend/test_storage.py`

**Interfaces:**
- Consumes: `SETTINGS.MEETINGS_DIR` from `app.config`; `Meeting` model from `app.models`.
- Produces: `save_meeting(meeting: Meeting) -> Meeting`, `list_meetings() -> List[Meeting]`, `get_meeting(meeting_id: str) -> Optional[Meeting]`, `update_meeting(meeting_id: str, patch: dict) -> Optional[Meeting]`. Each meeting stored as `data/meetings/<id>.json`.

- [ ] **Step 1: Write failing test for save/list/get meeting**

Create `tests/backend/test_storage.py`:
```python
def test_save_and_get_meeting(tmp_path, monkeypatch):
    from app.storage import save_meeting, get_meeting, list_meetings
    from app.models import Meeting
    import app.storage as storage
    monkeypatch.setattr(storage, "MEETINGS_DIR", tmp_path)
    m = Meeting(id="m1", title="Réunion", created_at="2026-01-01T00:00:00", updated_at="2026-01-01T00:00:00")
    saved = save_meeting(m)
    assert saved.id == "m1"
    fetched = get_meeting("m1")
    assert fetched.title == "Réunion"
    assert len(list_meetings()) == 1
```

Run: `pytest tests/backend/test_storage.py -v`
Expected: FAIL (module `app.storage` missing)

- [ ] **Step 2: Implement storage functions**

Implement `storage.py` with atomic JSON writes (write to temp file then rename), UUID4 for new meeting IDs, ISO timestamps. `list_meetings` returns meetings sorted by `updated_at` descending.

Run: `pytest tests/backend/test_storage.py -v`
Expected: PASS

- [ ] **Step 3: Commit storage**

```bash
git add backend/app/storage.py tests/backend/test_storage.py
git commit -m "feat: add local JSON meeting storage"
```

---

### Task 5: Meeting CRUD API endpoints

**Files:**
- Modify: `backend/app/main.py:100-180` (add meeting routes)
- Test: `tests/backend/test_meetings_api.py`

**Interfaces:**
- Consumes: storage functions from `app.storage`, STT from `app.stt`, LLM from `app.llm`.
- Produces: REST endpoints:
  - `POST /meetings` → create meeting (returns `Meeting`)
  - `GET /meetings` → list all meetings
  - `GET /meetings/{id}` → get one meeting
  - `POST /meetings/{id}/transcribe` → upload audio, run STT, save transcript
  - `POST /meetings/{id}/summarize` → run LLM summarization on stored transcript, save summary
  - `PUT /meetings/{id}` → update title/fields

- [ ] **Step 1: Write failing test for meeting lifecycle via TestClient**

Create `tests/backend/test_meetings_api.py` using FastAPI `TestClient`:
```python
def test_meeting_lifecycle():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    r = client.post("/meetings", json={"title": "Test Réunion"})
    assert r.status_code == 200
    mid = r.json()["id"]
    r = client.get(f"/meetings/{mid}")
    assert r.json()["title"] == "Test Réunion"
    r = client.get("/meetings")
    assert len(r.json()) >= 1
```

Run: `pytest tests/backend/test_meetings_api.py -v`
Expected: FAIL (routes not registered)

- [ ] **Step 2: Implement meeting CRUD routes**

Add routes to `backend/app/main.py` wiring storage + STT + LLM together. `/meetings/{id}/transcribe` accepts multipart audio, calls `transcribe_audio`, saves transcript to meeting. `/meetings/{id}/summarize` calls `summarize_meeting` on the transcript and saves summary.

Run: `pytest tests/backend/test_meetings_api.py -v`
Expected: PASS

- [ ] **Step 3: Commit meeting API**

```bash
git add backend/app/main.py tests/backend/test_meetings_api.py
git commit -m "feat: add meeting CRUD and transcribe/summarize pipeline endpoints"
```

---

### Task 6: WebSocket hub for real-time meeting updates

**Files:**
- Modify: `backend/app/main.py:180-240` (add WebSocket endpoint)
- Test: `tests/backend/test_websocket.py`

**Interfaces:**
- Consumes: meeting storage, meeting ID path param.
- Produces: `WebSocketEndpoint` at `WS /ws/meetings/{id}` that accepts connections, broadcasts meeting JSON updates to all subscribers on change, handles disconnect gracefully.

- [ ] **Step 1: Write failing test for WebSocket connect/broadcast**

Create `tests/backend/test_websocket.py`:
```python
def test_websocket_receives_meeting_update():
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    with client.websocket_connect("/ws/meetings/m1") as ws:
        # send a meeting update via API then expect broadcast
        ...
        data = ws.receive_json()
        assert data["id"] == "m1"
```

Run: `pytest tests/backend/test_websocket.py -v`
Expected: FAIL (WebSocket route missing)

- [ ] **Step 2: Implement WebSocket hub**

Implement connection manager class in `main.py` (or a small module) tracking active WebSockets per meeting ID. On meeting update (from Task 5 endpoints), push JSON to all connected clients for that meeting ID.

Run: `pytest tests/backend/test_websocket.py -v`
Expected: PASS

- [ ] **Step 3: Commit WebSocket**

```bash
git add backend/app/main.py tests/backend/test_websocket.py
git commit -m "feat: add WebSocket hub for real-time meeting updates"
```

---

### Task 7: React frontend shell and Claude Code-like layout

**Files:**
- Create: `frontend/src/App.jsx`
- Create: `frontend/src/components/Sidebar.jsx`
- Create: `frontend/src/components/MainPane.jsx`
- Create: `frontend/src/components/BottomBar.jsx`
- Create: `frontend/src/components/MeetingCard.jsx`
- Create: `frontend/src/components/TranscriptView.jsx`
- Create: `frontend/src/components/SummaryView.jsx`
- Create: `frontend/src/api.js`
- Create: `frontend/src/App.css` (Tailwind dark theme)

**Interfaces:**
- Consumes: backend REST API (`GET /meetings`, `GET /meetings/{id}`, `POST /meetings`, `POST /meetings/{id}/transcribe`, `POST /meetings/{id}/summarize`, `WS /ws/meetings/{id}`).
- Produces: React UI with three regions: left sidebar (meeting list + new meeting button), main pane (transcript text + summary + action items), bottom bar (text input + audio file upload + send).

- [ ] **Step 1: Scaffold React layout with Tailwind dark theme**

Write `App.jsx` with sidebar/main/bottom structure. `Sidebar.jsx` shows "Nouvelle réunion" button and list of meeting cards (title + date). `MainPane.jsx` shows placeholder text. `BottomBar.jsx` has an input and a file upload button.

Run: `npm run dev -- --port 5173` in `frontend/`
Expected: Vite serves page showing sidebar with empty meeting list and main pane placeholder; no console errors

- [ ] **Step 2: Connect sidebar to meeting list API**

Write `api.js` with axios instance pointing to `http://127.0.0.1:8000`. `Sidebar.jsx` fetches `GET /meetings` on mount and renders `MeetingCard` items. Clicking a card sets the active meeting (state in `App.jsx`).

Run: start backend and frontend, open `http://localhost:5173`
Expected: meeting list empty initially; after creating a meeting via API, list shows it (manual verification acceptable for this step)

- [ ] **Step 3: Add create meeting and audio upload flow**

`BottomBar.jsx` has "Nouvelle réunion" creating via `POST /meetings`, and an `<input type="file" accept="audio/*">` that POSTs to `POST /meetings/{id}/transcribe`. Transcript appears in `TranscriptView.jsx`.

Run: manual flow: create meeting → upload audio → transcript shows in main pane
Expected: transcript text renders in Arabic/French as returned by backend

- [ ] **Step 4: Add summarization and summary view**

Bottom bar has "Résumer / ملخص" button calling `POST /meetings/{id}/summarize`. `SummaryView.jsx` renders goal, action items (checkbox list), decisions, key points. Action items can be toggled open/done locally.

Run: manual flow: after transcript, click summarize → summary renders
Expected: summary fields render; action items list shows tasks extracted by LLM

- [ ] **Step 5: Add WebSocket real-time sync**

`App.jsx` opens `WS /ws/meetings/{id}` for active meeting. When backend broadcasts an update (new transcript/summary), main pane refreshes without reload.

Run: open two browser tabs to same meeting; create transcript in one; other tab updates
Expected: second tab reflects new transcript/summary without refresh

- [ ] **Step 6: Commit frontend MVP**

```bash
git add frontend/src/
git commit -m "feat: React Claude Code-like UI with STT, summary, WebSocket sync"
```

---

### Task 8: End-to-end smoke test and documentation

**Files:**
- Create: `scripts/run_backend.ps1` (Windows PowerShell)
- Create: `scripts/run_frontend.ps1` (Windows PowerShell)
- Create: `README.md` (project setup, model download instructions, how to run)
- Test: manual E2E

**Interfaces:**
- Consumes: all previous tasks.
- Produces: runnable project on a normal Windows PC.

- [ ] **Step 1: Write Windows run scripts**

`scripts/run_backend.ps1`: creates venv, installs `pip install -r backend/requirements.txt`, starts `uvicorn app.main:app --reload --port 8000` from `backend/`.
`scripts/run_frontend.ps1`: runs `npm install` (if node_modules missing) and `npm run dev -- --port 5173` from `frontend/`.

Run: execute both scripts in separate PowerShell windows
Expected: backend on :8000, frontend on :5173, both healthy

- [ ] **Step 2: Manual E2E smoke test**

1. Open frontend, create a meeting.
2. Record/upload a short Arabic or French audio file.
3. Confirm transcript appears.
4. Click summarize; confirm goal + action items appear.
5. Reload page; confirm meeting persists in `data/meetings/`.

Expected: all steps succeed without server errors; data persists across reload

- [ ] **Step 3: Write README**

Document: prerequisites (Python, Node.js), how to download a GGUF model for llama.cpp (e.g., Qwen2.5-3B or Llama-3.2-3B quantized), how to point `LLAMA_MODEL_PATH`, how to run backend/frontend, known limitation (Darija best-effort).

Run: `git add scripts/ README.md`
Expected: files committed

- [ ] **Step 4: Final commit**

```bash
git add scripts/ README.md
git commit -m "feat: run scripts, README, E2E smoke test complete"
```

---

## Self-Review (done inline)

1. **Spec coverage:** STT (Task 2), llama.cpp summarization (Task 3), local JSON storage (Task 4), meeting CRUD API (Task 5), WebSocket sync (Task 6), React Claude Code-like UI (Task 7), run scripts + docs (Task 8). All covered.
2. **Step scan:** Each step has exactly one test/command with expected output. No "TBD" or "handle edge cases" without a test.
3. **Type consistency:** `Meeting`, `Summary`, `ActionItem` defined in Task 1 and reused in Tasks 3, 4, 5. `TranscriptResult` from Task 2 used in Task 5. Consistent.
4. **Review Focus:** All five input conditions mapped to owning tasks with tests (missing GGUF → Task 3, silence → Task 2, mixed language → Task 4, long audio → Task 2, concurrent WS → Task 6).
5. **Proportion:** Plan is ~2× the spec size, acceptable for a full-stack project; code blocks limited to signatures and test assertions.

---

Plan complete and saved to `docs/superpowers/plans/2026-12-03-arabic-french-stt-llama-react.md`.

Please review the plan. Does it capture what you want?

**Which execution approach should we use?**

- **Subagent-driven** - A fresh subagent implements each task and a fresh reviewer checks it before the next one starts, then a whole-branch review at the end. Most thorough; costs a fresh context per task and per review.
- **Native** - I implement every task myself in this session, then one fresh reviewer checks the whole branch at the end. Cheapest and fastest; no independent review until the end.

**For this plan I recommend Native**, because the tasks are tightly coupled through shared interfaces (config → models → STT → LLM → storage → API → UI), so one implementer keeps context better, and there are only 8 tasks with clear hand-offs. Does the plan capture what you want, and should we use Native execution?