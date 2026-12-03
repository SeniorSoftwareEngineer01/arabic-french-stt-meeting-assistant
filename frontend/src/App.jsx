import { useCallback, useEffect, useRef, useState } from "react";
import Sidebar from "./components/Sidebar";
import MainPane from "./components/MainPane";
import BottomBar from "./components/BottomBar";
import {
  createMeeting,
  getMeetings,
  summarizeMeeting,
  transcribeMeeting,
  updateMeeting,
} from "./api";

const WS_BASE = "ws://127.0.0.1:8000";

export default function App() {
  const [meetings, setMeetings] = useState([]);
  const [activeMeeting, setActiveMeeting] = useState(null);
  const [language, setLanguage] = useState("ar");
  const [transcribing, setTranscribing] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const wsRef = useRef(null);
  const [error, setError] = useState(null);
  const loadMeetingsRef = useRef(null);
  const reconnectRef = useRef(null);
  const backoffRef = useRef(0);
  const isClosingRef = useRef(false);

  const closeSocket = useCallback(() => {
    if (reconnectRef.current) {
      clearTimeout(reconnectRef.current);
      reconnectRef.current = null;
    }
    isClosingRef.current = true;
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  const openSocket = useCallback((meetingId) => {
    closeSocket();
    const ws = new WebSocket(`${WS_BASE}/ws/meetings/${meetingId}`);
    ws.onopen = () => {
      backoffRef.current = 0;
    };
    ws.onmessage = (event) => {
      try {
        const updated = JSON.parse(event.data);
        if (!updated || !updated.id) {
          return;
        }
        setMeetings((prev) =>
          prev.map((m) => (m.id === updated.id ? updated : m))
        );
        setActiveMeeting((current) =>
          current && current.id === updated.id ? updated : current
        );
      } catch (err) {
        console.error("WebSocket message parse error", err);
      }
    };
    ws.onclose = () => {
      wsRef.current = null;
      // An intentional close (closeSocket / meeting switch) must not reconnect.
      if (isClosingRef.current) {
        isClosingRef.current = false;
        return;
      }
      // Reconnect with exponential backoff (1s → 2s → 4s … capped at 30s)
      // so broadcast updates resume after a disconnect or backend restart.
      const delay = Math.min(1000 * 2 ** backoffRef.current, 30000);
      backoffRef.current += 1;
      reconnectRef.current = setTimeout(() => {
        reconnectRef.current = null;
        openSocket(meetingId);
      }, delay);
    };
    wsRef.current = ws;
  }, [closeSocket]);

  // Load the meeting list on mount. Failures are surfaced with an error
  // message and a retry button instead of being swallowed (which left the
  // user staring at a blank list / perpetual spinner when the backend is down).
  useEffect(() => {
    let mounted = true;

    const load = async () => {
      setError(null);
      try {
        const list = await getMeetings();
        if (mounted) setMeetings(list);
      } catch (err) {
        if (mounted) {
          setError(
            "Failed to load meetings: " +
              (err.message || "backend unreachable — is it running on 8000?")
          );
        }
      }
    };

    loadMeetingsRef.current = load;
    load();

    return () => {
      mounted = false;
    };
  }, []);

  const retryMeetings = useCallback(() => {
    loadMeetingsRef.current?.();
  }, []);

  // Open / close the WebSocket for the active meeting. When the backend
  // broadcasts an update (new transcript, new summary, title change),
  // onmessage refreshes the meeting without a page reload.
  useEffect(() => {
    if (!activeMeeting) {
      closeSocket();
      return undefined;
    }
    openSocket(activeMeeting.id);
    return () => {
      closeSocket();
    };
  }, [activeMeeting, openSocket, closeSocket]);

  const handleNewMeeting = async () => {
    const title = window.prompt("Meeting title / عنوان الاجتماع");
    if (!title || !title.trim()) {
      return;
    }
    try {
      const created = await createMeeting(title.trim());
      setMeetings((prev) => [created, ...prev]);
      setActiveMeeting(created);
    } catch (err) {
      alert("Failed to create meeting: " + err.message);
    }
  };

  const handleSelectMeeting = (meeting) => {
    setActiveMeeting(meeting);
  };

  const handleTranscribe = async (file) => {
    if (!activeMeeting) {
      return;
    }
    setTranscribing(true);
    try {
      const updated = await transcribeMeeting(
        activeMeeting.id,
        file,
        language
      );
      setMeetings((prev) =>
        prev.map((m) => (m.id === updated.id ? updated : m))
      );
      setActiveMeeting(updated);
    } catch (err) {
      alert("Transcription failed: " + err.message);
    } finally {
      setTranscribing(false);
    }
  };

  const handleSummarize = async () => {
    if (!activeMeeting) {
      return;
    }
    if (!activeMeeting.transcript) {
      alert("No transcript to summarize. Upload an audio file first.");
      return;
    }
    setSummarizing(true);
    try {
      const updated = await summarizeMeeting(activeMeeting.id, language);
      setMeetings((prev) =>
        prev.map((m) => (m.id === updated.id ? updated : m))
      );
      setActiveMeeting(updated);
    } catch (err) {
      alert("Summarization failed: " + err.message);
    } finally {
      setSummarizing(false);
    }
  };

  const handleToggleAction = async (meetingId, itemId) => {
    const meeting = meetings.find((m) => m.id === meetingId);
    if (!meeting?.summary) {
      return;
    }
    const next = {
      ...meeting.summary,
      action_items: meeting.summary.action_items.map((item) =>
        item.id === itemId
          ? { ...item, status: item.status === "done" ? "open" : "done" }
          : item
      ),
    };
    try {
      const updated = await updateMeeting(meetingId, { summary: next });
      setMeetings((prev) =>
        prev.map((m) => (m.id === updated.id ? updated : m))
      );
      setActiveMeeting(updated);
    } catch (err) {
      alert("Failed to update action item: " + err.message);
    }
  };

  const rtl = language === "ar";

  // Backend unavailable: show the error with retry instead of hiding the failure.
  if (error) {
    return (
      <div
        className="flex h-screen flex-col items-center justify-center gap-3 p-6 text-center text-red-400"
        dir={rtl ? "rtl" : "ltr"}
      >
        <h2 className="text-lg font-bold">{error}</h2>
        <button
          onClick={retryMeetings}
          className="btn-brand"
          aria-label={rtl ? "إعادة المحاولة" : "Retry"}
        >
          {rtl ? "إعادة المحاولة" : "Retry"}
        </button>
      </div>
    );
  }

  return (
    <div
      className="dark flex h-screen w-screen flex-col bg-brand-bg text-gray-100 font-sans"
      dir={rtl ? "rtl" : "ltr"}
    >
      <div className="flex-1 flex overflow-hidden">
        <Sidebar
          meetings={meetings}
          activeMeetingId={activeMeeting?.id ?? null}
          onNewMeeting={handleNewMeeting}
          onSelectMeeting={handleSelectMeeting}
        />
        <MainPane
          meeting={activeMeeting}
          language={language}
          transcribing={transcribing}
          onToggleAction={handleToggleAction}
        />
      </div>
      <BottomBar
        meeting={activeMeeting}
        language={language}
        onLanguageChange={setLanguage}
        onTranscribe={handleTranscribe}
        onSummarize={handleSummarize}
        onCreate={handleNewMeeting}
        transcribing={transcribing}
        summarizing={summarizing}
      />
    </div>
  );
}
