import { Mic, FileText, Clock, Layout } from "lucide-react";

export default function App() {
  return (
    <div className="flex h-screen bg-gray-900 text-gray-100">
      {/* Sidebar */}
      <aside className="w-72 border-r border-gray-800 flex flex-col">
        <div className="h-16 border-b border-gray-800 flex items-center px-6">
          <Layout className="w-6 h-6 mr-3 text-blue-400" />
          <span className="font-semibold text-lg">Meeting Assistant</span>
        </div>
        <nav className="flex-1 overflow-y-auto p-4 space-y-2">
          <button className="w-full flex items-center gap-3 px-3 py-2 rounded bg-blue-600/20 hover:bg-blue-600/30 transition">
            <Mic className="w-5 h-5" />
            <span>New Meeting</span>
          </button>
          <div className="mt-4 text-xs font-semibold text-gray-500 uppercase tracking-wider">Recent</div>
          <div className="space-y-1">
            {[1, 2, 3].map((i) => (
              <div key={i} className="flex items-center gap-3 px-3 py-2 rounded hover:bg-gray-800/50 cursor-pointer transition">
                <FileText className="w-4 h-4 text-gray-400" />
                <span className="text-sm truncate">Meeting {i}</span>
                <Clock className="w-3 h-3 text-gray-600 ml-auto" />
              </div>
            ))}
          </div>
        </nav>
      </aside>

      {/* Main pane */}
      <main className="flex-1 flex flex-col overflow-hidden relative">
        <div className="absolute inset-0 p-8 pointer-events-none">
          <h1 className="text-2xl font-bold text-center">Meeting Transcription &amp; Summary</h1>
          <p className="mt-2 text-center text-gray-400">
            Arabic (Fusha) and French support via local faster-whisper + llama.cpp
          </p>
        </div>
      </main>
    </div>
  );
}
