import { useState } from "react";
import { Mic, Paperclip, RefreshCw } from "lucide-react";

const LANGUAGES = [
  { value: "ar", label: "العربية (فصحى)" },
  { value: "fr", label: "Français" },
];

export default function BottomBar({
  meeting,
  language,
  onLanguageChange,
  onTranscribe,
  onSummarize,
  onCreate,
  transcribing,
  summarizing,
}) {
  const [title, setTitle] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!title.trim()) {
      return;
    }
    await onCreate(title.trim());
    setTitle("");
  };

  const handleFileChange = (e) => {
    setSelectedFile(e.target.files?.[0] ?? null);
    // Reset the input so the same file can be selected again.
    e.target.value = "";
  };

  const handleTranscribe = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      alert("Please select an audio file first.");
      return;
    }
    await onTranscribe(selectedFile);
    setSelectedFile(null);
  };

  const handleSummarize = async (e) => {
    e.preventDefault();
    await onSummarize();
  };

  return (
    <footer className="flex flex-col gap-3 p-4 border-t border-brand-border bg-brand-panel shrink-0">
      <div className="flex flex-col lg:flex-row gap-3 items-end">
        <div className="flex items-center gap-2">
          <span className="text-xs font-medium text-gray-500">Language</span>
          <select
            value={language}
            onChange={(e) => onLanguageChange(e.target.value)}
            className="rounded bg-gray-800 border border-gray-700 text-gray-200 text-sm px-2 py-1.5 focus:ring-2 focus:ring-blue-500 outline-none shrink-0"
          >
            {LANGUAGES.map((lng) => (
              <option key={lng.value} value={lng.value}>{lng.label}</option>
            ))}
          </select>
        </div>
        <form onSubmit={handleCreate} className="flex-1 flex gap-2 min-w-0">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder={
              language === "ar"
                ? "عنوان الاجتماع الجديد…"
                : "New meeting title…"
            }
            className="flex-1 min-w-0 rounded bg-gray-800 border border-gray-700 text-gray-200 text-sm px-3 py-1.5 focus:ring-2 focus:ring-blue-500 outline-none"
          />
          <button
            type="submit"
            disabled={!title.trim()}
            className="btn-brand"
          >
            {language === "ar" ? "إنشاء" : "Create"}
          </button>
        </form>
      </div>

      <div className="flex flex-col lg:flex-row gap-3 items-center">
        <div className="flex items-center gap-2 flex-1 min-w-0">
          <label
            className="flex items-center gap-2 rounded bg-gray-800 border border-gray-700 text-gray-300 hover:bg-gray-800/80 text-sm px-3 py-1.5 cursor-pointer transition-colors"
          >
            <Paperclip className="w-4 h-4" />
            <span>{language === "ar" ? "ملف صوتي" : "Audio file"}</span>
            <input
              type="file"
              accept="audio/*"
              onChange={handleFileChange}
              className="hidden"
              aria-label="Audio file"
            />
          </label>
          {selectedFile && (
            <span className="text-xs text-gray-400 truncate max-w-[40%]">
              {selectedFile.name}
            </span>
          )}
        </div>
        <button
          onClick={handleTranscribe}
          disabled={!meeting || !selectedFile || transcribing}
          className="btn-brand flex items-center gap-2"
        >
          {transcribing ? (
            <RefreshCw className="w-4 h-4 animate-spin" />
          ) : (
            <>
              <Mic className="w-4 h-4" />
              <span>
                {language === "ar" ? "نسخ الصوت إلى نص" : "Transcribe"}
              </span>
            </>
          )}
        </button>
        <button
          onClick={handleSummarize}
          disabled={!meeting || !meeting.transcript || summarizing}
          className="ml-auto rounded bg-blue-600/20 hover:bg-blue-600/30 disabled:opacity-50 disabled:cursor-not-allowed text-blue-300 px-4 py-1.5 text-sm flex items-center gap-2 border border-blue-500/40 transition-colors"
        >
          {summarizing ? (
            <RefreshCw className="w-4 h-4 animate-spin" />
          ) : (
            <span>{language === "ar" ? "ملخص" : "Summarize"}</span>
          )}
        </button>
      </div>
    </footer>
  );
}
