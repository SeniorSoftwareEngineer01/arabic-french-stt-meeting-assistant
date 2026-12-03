import { useState, useEffect, useCallback } from "react";
import Sidebar from "./components/Sidebar";
import MainPane from "./components/MainPane";
import BottomBar from "./components/BottomBar";
import { getMeetings, createMeeting, getMeeting, updateMeeting } from "./api";

const WS_BASE = "ws://127.0.0.1:8000";

export default function App() {
  const [meetings, setMeetings] = useState([]);
  const [activeMeeting, setActiveMeeting] = useState(null);
  const [language, setLanguage] = useState("fr");
  const [loading, setLoading] = useState(true);

  // Load meetings on mount.
  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        const list = await getMeetings();
        if (mounted) {
          setMeetings(list);
          setLoading(false);
        }
      } catch (err) {
        if (mounted) setLoading(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, []);

  const fetchMeeting = useCallback(async (id) => {
    const meeting = await getMeeting(id);
    setActiveMeeting(meeting);
    // Default language: infer from existing transcript/summary or keep current.
    return meeting;
  }, []);

  const handleNewMeeting = async () => {
    const title = prompt("Meeting title", `Meeting ${new Date().toLocaleTimeString()}`);
    if (!title) return;
    try {
      const meeting = await createMeeting(title);
      setMeetings((prev) => [meeting, ...prev]);
      setActiveMeeting(meeting);
      setLanguage("fr");
    } catch (err) {
      alert("Failed to create meeting: " + (err.message || err));
    }
  };

  const handleSelectMeeting = (meeting) => {
    setActiveMeeting(meeting);
    // Infer language from stored summary language if present, default French.
    setLanguage(meeting.summary?.language || "fr");
  };

  const handleTranscribeComplete = (meeting) => {
    setActiveMeeting(meeting);
    setMeetings((prev) =>
      prev.map((m) => (m.id === meeting.id ? meeting : m)),
    );
  };

  const handleSummarizeComplete = (meeting) => {
    setActiveMeeting(meeting);
    if (meeting.summary?.language) {
      setLanguage(meeting.summary.language);
    }
    setMeetings((prev) =>
      prev.map((m) => (m.id === meeting.id ? meeting : m)),
    );
  };

  const handleTextSent = async (text) => {
    if (!activeMeeting) return;
    const updated = await updateMeeting(activeMeeting.id, {
      transcript: (activeMeeting.transcript || "") +
        (activeMeeting.transcript ? "\n" : "") +
        text,
    });
    setActiveMeeting(updated);
    setMeetings((prev) =>
      prev.map((m) => (m.id === updated.id ? updated : m)),
    );
  };

  // WebSocket lifecycle for the active meeting. Keyed on meeting id so a
  // broadcast-driven state update (new object reference) does not reopen the socket.
  useEffect(() => {
    if (!activeMeeting) return;

    const ws = new WebSocket(`${WS_BASE}/ws/meetings/${activeMeeting.id}`);

    ws.onopen = () => {
      console.log(`WebSocket connected for meeting ${activeMeeting.id}`);
    };

    ws.onmessage = (event) => {
      try {
        const updated = JSON.parse(event.data);
        setActiveMeeting(updated);
        setMeetings((prev) =>
          prev.map((m) => (m.id === updated.id ? updated : m)),
        );
        if (updated.summary?.language) {
          setLanguage(updated.summary.language);
        }
        console.log("WebSocket update received:", updated);
      } catch (err) {
        console.error("Failed to parse WebSocket message:", err);
      }
    };

    ws.onerror = (err) => {
      console.error("WebSocket error:", err);
    };

    return () => {
      ws.close();
    };
  }, [activeMeeting?.id]);

  if (loading) {
    return (
      <div className="flex h-screen bg-gray-900 items-center justify-center text-gray-400">
        Loading…
      </div>
    );
  }

  const rtl = language === "ar";

  return (
    <div
      className="flex h-screen bg-gray-900 text-gray-100"
      dir={rtl ? "rtl" : "ltr"}
    >
      <Sidebar
        meetings={meetings}
        activeMeetingId={activeMeeting?.id}
        onNewMeeting={handleNewMeeting}
        onSelectMeeting={handleSelectMeeting}
      />
      <main className="flex-1 flex flex-col overflow-hidden relative">
        <MainPane
          meeting={activeMeeting}
          language={language}
          onToggleAction={() => {}}
        />
      </main>
      <BottomBar
        meetingId={activeMeeting?.id || null}
        language={language}
        onTranscribeComplete={handleTranscribeComplete}
        onSummarizeComplete={handleSummarizeComplete}
        onTextSent={handleTextSent}
      />
    </div>
  );
}
