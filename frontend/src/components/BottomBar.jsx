import { useState } from "react";
import { Upload, Mic, Send, Sparkles } from "lucide-react";
import { transcribeMeeting, summarizeMeeting } from "../api";

export default function BottomBar({
  meetingId,
  language,
  onTranscribeComplete,
  onSummarizeComplete,
  onTextSent,
}) {
  const [transcribing, setTranscribing] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [text, setText] = useState("");

  const handleAudioUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file || !meetingId) return;
    setTranscribing(true);
    try {
      const meeting = await transcribeMeeting(meetingId, file, language);
      onTranscribeComplete?.(meeting);
    } catch (err) {
      alert("Transcription failed: " + (err.message || err));
    } finally {
      setTranscribing(false);
      e.target.value = "";
    }
  };

  const handleSummarize = async () => {
    if (!meetingId) return;
    setSummarizing(true);
    try {
      const meeting = await summarizeMeeting(meetingId, language);
      onSummarizeComplete?.(meeting);
    } catch (err) {
      alert("Summarization failed: " + (err.message || err));
    } finally {
      setSummarizing(false);
    }
  };

  const handleSendText = () => {
    if (!text.trim() || !meetingId) return;
    onTextSent?.(text);
    setText("");
  };

  return (
    <div className="h-16 border-t border-gray-800 flex items-center gap-4 px-6 bg-gray-900/80 backdrop-blur z-20">
      {/* Text input + send */}
      <div className="flex-1 max-w-xl">
        <div className="relative">
          <input
            type="text"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Add a note…"
            className="w-full px-4 py-2 rounded-full bg-gray-800 border border-gray-700 text-gray-100 focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none placeholder-gray-500"
          />
          <button
            onClick={handleSendText}
            disabled={!text.trim() || !meetingId}
            className="absolute right-2 top-2 px-3 py-1.5 text-xs font-medium text-blue-400 hover:text-blue-300 disabled:opacity-50"
          >
            Send
          </button>
        </div>
      </div>

      <div className="h-6 w-px bg-gray-800 mx-2" />

      {/* Audio upload */}
      <label
        className="flex items-center gap-2 px-3 py-2 rounded-full bg-gray-800 hover:bg-gray-700/50 cursor-pointer transition text-gray-300 hover:text-white"
        title="Upload audio"
      >
        <input
          type="file"
          accept="audio/*"
          onChange={handleAudioUpload}
          className="sr-only"
        />
        <Upload className="w-4 h-4" />
        <span className="text-xs">Audio</span>
      </label>

      <div className="h-6 w-px bg-gray-800 mx-2" />

      {/* Summarize */}
      <button
        onClick={handleSummarize}
        disabled={!meetingId || summarizing}
        className={`px-4 py-2 rounded-full text-sm font-medium transition-colors ${
          summarizing
            ? "bg-gray-700 text-gray-500 cursor-not-allowed"
            : "bg-blue-600 hover:bg-blue-500 text-white"
        }`}
      >
        {summarizing ? (
          <span className="flex items-center gap-1">
            <Sparkles className="w-4 h-4 animate-spin" />
            Summarizing…
          </span>
        ) : (
          <span className="flex items-center gap-1">
            <Sparkles className="w-4 h-4" />
            <span className="hidden sm:inline">Summarize</span>
            <span className="sm:hidden">ملخص</span>
          </span>
        )}
      </button>

      {transcribing && (
        <span className="text-xs text-blue-400 flex items-center gap-1">
          <Mic className="w-3 h-3 animate-pulse" />
          Transcribing…
        </span>
      )}
    </div>
  );
}
