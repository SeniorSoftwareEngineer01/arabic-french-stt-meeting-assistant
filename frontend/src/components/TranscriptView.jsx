export default function TranscriptView({ transcript, loading, error, rtl }) {
  const dir = rtl ? "rtl" : "ltr";

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-full p-8 text-gray-500">
        Transcribing audio…
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-8 text-center text-red-400 text-sm">
        {error}
      </div>
    );
  }

  if (!transcript || transcript.trim() === "") {
    return (
      <div className="p-8 text-center text-gray-500 text-sm italic">
        No transcript yet. Upload an audio file to transcribe.
      </div>
    );
  }

  return (
    <div
      className="p-8 overflow-y-auto text-pretty break-words text-gray-300"
      dir={dir}
      lang={rtl ? "ar" : "fr"}
    >
      {transcript}
    </div>
  );
}
