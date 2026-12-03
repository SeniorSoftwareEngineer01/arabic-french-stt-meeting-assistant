import { Mic, Plus } from "lucide-react";
import MeetingCard from "./MeetingCard";

export default function Sidebar({ meetings, activeMeetingId, onNewMeeting, onSelectMeeting }) {
  return (
    <aside className="w-72 border-r border-gray-800 flex flex-col bg-gray-900 text-gray-100">
      <div className="h-16 border-b border-gray-800 flex items-center px-6">
        <span className="font-semibold text-lg flex items-center gap-2">
          <Mic className="w-5 h-5 text-blue-400" />
          Meeting Assistant
        </span>
      </div>
      <nav className="flex-1 overflow-y-auto p-4 space-y-2">
        <button
          onClick={onNewMeeting}
          className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg bg-blue-600/20 hover:bg-blue-600/30 text-blue-300 transition-colors"
        >
          <Plus className="w-5 h-5" />
          <span>New Meeting</span>
        </button>
        <div className="mt-4">
          <div className="text-xs font-semibold text-gray-500 uppercase tracking-wider mb-2 px-2">
            Meetings
          </div>
          <div className="space-y-1">
            {meetings.map((meeting) => (
              <MeetingCard
                key={meeting.id}
                meeting={meeting}
                isActive={meeting.id === activeMeetingId}
                onClick={() => onSelectMeeting(meeting)}
              />
            ))}
            {meetings.length === 0 && (
              <div className="px-3 py-2 text-xs text-gray-500 italic">No meetings yet</div>
            )}
          </div>
        </div>
      </nav>
    </aside>
  );
}
