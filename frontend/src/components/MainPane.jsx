import TranscriptView from "./TranscriptView";
import SummaryView from "./SummaryView";

export default function MainPane({ meeting, language, onToggleAction }) {
  if (!meeting) {
    return (
      <div className="flex flex-col items-center justify-center h-full p-8 text-gray-500">
        <div className="text-center">
          <p className="text-lg font-medium mb-1">No meeting selected</p>
          <p className="text-sm">Select a meeting from the sidebar or create a new one.</p>
        </div>
      </div>
    );
  }

  // Detect RTL for Arabic/Fusha content
  const rtl = language === "ar";

  return (
    <div className="flex-1 overflow-hidden flex flex-col bg-gray-900 text-gray-100">
      <div className="flex-1 overflow-y-auto p-8 space-y-8">
        <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <h1 className="text-xl font-bold text-white">{meeting.title}</h1>
            <p className="text-sm text-gray-500 mt-1">
              {new Date(meeting.created_at).toLocaleString()} · {language.toUpperCase()}
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs text-gray-500">
            <span
              className={`px-2 py-0.5 rounded-full border ${
                rtl ? "border-gray-600 text-gray-400" : "border-gray-600 text-gray-400"
              }`}
            >
              {rtl ? "العربية" : "Français"}
            </span>
          </div>
        </header>

        <section>
          <h2 className="text-sm font-semibold text-blue-400 uppercase tracking-wider mb-3">
            Transcript
          </h2>
          <div className="rounded-xl border border-gray-800 bg-gray-800/50">
            <TranscriptView
              transcript={meeting.transcript || null}
              language={language}
              rtl={rtl}
            />
          </div>
        </section>

        <section className="pt-4 border-t border-gray-800">
          <h2 className="text-sm font-semibold text-blue-400 uppercase tracking-wider mb-3">
            Summary
          </h2>
          <div className="rounded-xl border border-gray-800 bg-gray-800/50">
            <SummaryView
              summary={meeting.summary || null}
              language={language}
              onToggleAction={onToggleAction}
            />
          </div>
        </section>
      </div>
    </div>
  );
}
