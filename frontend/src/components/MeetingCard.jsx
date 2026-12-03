import { FileText, Clock } from "lucide-react";

export default function MeetingCard({ meeting, isActive, onClick }) {
  const updated = new Date(meeting.updated_at || meeting.created_at).toLocaleString(
    undefined,
    { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" },
  );

  return (
    <button
      onClick={onClick}
      className={`flex items-center gap-3 px-3 py-2.5 rounded-lg transition-colors ${
        isActive
          ? "bg-blue-600/20 text-blue-300 border border-blue-500/40"
          : "bg-gray-800/50 hover:bg-gray-800/80 text-gray-300"
      }`}
      aria-pressed={isActive}
    >
      <FileText className="w-4 h-4 shrink-0" />
      <div className="min-w-0 flex-1">
        <div className="text-sm font-medium truncate">{meeting.title}</div>
        <div className="text-xs text-gray-500">{updated}</div>
      </div>
      <Clock className="w-3 h-3 shrink-0 text-gray-600 ml-auto" />
    </button>
  );
}
