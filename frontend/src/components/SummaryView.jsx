import { CheckCircle2, Flag, Lightbulb, List } from "lucide-react";

export default function SummaryView({ summary, language, onToggleAction }) {
  if (!summary) {
    return (
      <div className="p-8 text-center text-gray-500 text-sm italic">
        No summary yet. Click "Summarize / ملخص" to generate one.
      </div>
    );
  }

  return (
    <div className="p-8 overflow-y-auto space-y-6">
      <section>
        <div className="flex items-center gap-2 mb-3">
          <List className="w-5 h-5 text-blue-400" />
          <h3 className="text-sm font-semibold text-blue-400 uppercase tracking-wider">
            Summary
          </h3>
        </div>
        <p className="text-lg text-gray-200 leading-relaxed">{summary.goal}</p>
        <p className="mt-2 text-xs text-gray-500">Language: {language}</p>
      </section>

      <section className="pt-4 border-t border-gray-800">
        <div className="flex items-center gap-2 mb-3">
          <Lightbulb className="w-5 h-5 text-amber-400" />
          <h3 className="text-sm font-semibold text-amber-400 uppercase tracking-wider">
            Key Points
          </h3>
        </div>
        <ul className="space-y-2">
          {summary.key_points.length === 0 ? (
            <li className="text-sm text-gray-500 italic">No key points.</li>
          ) : (
            summary.key_points.map((point, i) => (
              <li key={i} className="flex gap-2">
                <span className="text-gray-500">•</span>
                <p className="text-sm text-gray-300">{point}</p>
              </li>
            ))
          )}
        </ul>
      </section>

      <section className="pt-4 border-t border-gray-800">
        <div className="flex items-center gap-2 mb-3">
          <Flag className="w-5 h-5 text-purple-400" />
          <h3 className="text-sm font-semibold text-purple-400 uppercase tracking-wider">
            Decisions
          </h3>
        </div>
        <ul className="space-y-2">
          {summary.decisions.length === 0 ? (
            <li className="text-sm text-gray-500 italic">No decisions recorded.</li>
          ) : (
            summary.decisions.map((decision, i) => (
              <li key={i} className="flex gap-2">
                <span className="text-gray-500">•</span>
                <p className="text-sm text-gray-300">{decision}</p>
              </li>
            ))
          )}
        </ul>
      </section>

      <section className="pt-4 border-t border-gray-800">
        <div className="flex items-center gap-2 mb-3">
          <CheckCircle2 className="w-5 h-5 text-emerald-400" />
          <h3 className="text-sm font-semibold text-emerald-400 uppercase tracking-wider">
            Action Items
          </h3>
        </div>
        <ul className="space-y-2">
          {summary.action_items.length === 0 ? (
            <li className="text-sm text-gray-500 italic">No action items.</li>
          ) : (
            summary.action_items.map((item) => (
              <li key={item.id} className="flex items-start gap-3">
                <input
                  type="checkbox"
                  checked={item.status === "done"}
                  onChange={() => onToggleAction(item.id)}
                  className="mt-1 w-4 h-4 rounded border-gray-700 bg-gray-800 text-emerald-500 focus:ring-emerald-500"
                />
                <div className="min-w-0">
                  <p className={`text-sm ${item.status === "done" ? "line-through text-gray-500" : "text-gray-300"}`}>
                    {item.task}
                  </p>
                  {item.owner && (
                    <p className="text-xs text-gray-500 mt-0.5">
                      {item.owner}{item.due ? ` · due ${item.due}` : ""}
                    </p>
                  )}
                </div>
              </li>
            ))
          )}
        </ul>
      </section>
    </div>
  );
}
