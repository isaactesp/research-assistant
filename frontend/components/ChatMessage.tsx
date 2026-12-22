import type { Answer } from "@/lib/api";

export type Message =
  | { role: "user"; content: string }
  | { role: "assistant"; answer: Answer }
  | { role: "error"; content: string };

export default function ChatMessage({ message }: { message: Message }) {
  if (message.role === "user") {
    return (
      <p className="ml-auto w-fit max-w-[80%] rounded-lg bg-accent px-4 py-2.5 text-sm break-words whitespace-pre-wrap text-white">
        {message.content}
      </p>
    );
  }
  if (message.role === "error") {
    return (
      <p
        role="alert"
        className="w-fit max-w-[90%] rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-800"
      >
        {message.content}
      </p>
    );
  }

  const { answer, sources, workflow_log } = message.answer;
  return (
    <article className="max-w-[90%] text-sm">
      <p className="leading-relaxed break-words whitespace-pre-wrap">{answer}</p>
      <div className="mt-3 space-y-1 text-xs text-stone-600">
        {sources.length > 0 && (
          <details>
            <summary className="w-fit hover:text-stone-900">Sources ({sources.length})</summary>
            <ol className="mt-2 mb-3 space-y-2">
              {sources.map((source, index) => (
                <li key={index} className="rounded-md border border-stone-200 bg-stone-50 p-3">
                  <p className="flex justify-between gap-3 font-medium text-stone-800">
                    <span className="truncate">{source.filename}</span>
                    <span className="shrink-0 tabular-nums">
                      {source.score.toFixed(2)} similarity
                    </span>
                  </p>
                  <p className="mt-1 break-words whitespace-pre-wrap">{source.text}</p>
                </li>
              ))}
            </ol>
          </details>
        )}
        <details>
          <summary className="w-fit hover:text-stone-900">What the agents did</summary>
          <ol className="mt-2 space-y-1">
            {workflow_log.map((line, index) => (
              <li key={index}>{line}</li>
            ))}
          </ol>
        </details>
      </div>
    </article>
  );
}
