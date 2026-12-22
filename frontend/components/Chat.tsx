import { useEffect, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { PaperPlaneIcon } from "@radix-ui/react-icons";
import { ask, errorMessage } from "@/lib/api";
import ChatMessage, { type Message } from "./ChatMessage";

interface Props {
  docIds: string[];
  hasDocuments: boolean;
  useAgents: boolean;
}

export default function Chat({ docIds, hasDocuments, useAgents }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  const addMessage = (message: Message) => setMessages((previous) => [...previous, message]);

  const question = useMutation({
    mutationFn: ask,
    onSuccess: (answer) => {
      setSessionId(answer.session_id);
      addMessage({ role: "assistant", answer });
    },
    onError: (error) => addMessage({ role: "error", content: errorMessage(error) }),
  });

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages, question.isPending]);

  const canSend = docIds.length > 0 && input.trim() !== "" && !question.isPending;

  const send = () => {
    if (!canSend) return;
    addMessage({ role: "user", content: input.trim() });
    question.mutate({
      question: input.trim(),
      doc_ids: docIds,
      session_id: sessionId,
      use_agents: useAgents,
    });
    setInput("");
  };

  let hint = "Ask something about your documents.";
  if (!hasDocuments) hint = "Add a document to start asking questions.";
  else if (docIds.length === 0) hint = "Select at least one document to search in.";

  return (
    <section
      aria-label="Conversation"
      className="flex h-[70dvh] flex-col rounded-lg border border-stone-200 bg-white lg:h-full"
    >
      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto p-5" aria-live="polite">
        {messages.length === 0 && <p className="text-sm text-stone-600">{hint}</p>}
        {messages.map((message, index) => (
          <ChatMessage key={index} message={message} />
        ))}
        {question.isPending && (
          <p className="animate-pulse text-sm text-stone-600">
            {useAgents ? "The agents are working on it…" : "Writing an answer…"}
          </p>
        )}
        <div ref={endRef} />
      </div>
      <form
        className="flex items-end gap-2 border-t border-stone-200 p-3"
        onSubmit={(event) => {
          event.preventDefault();
          send();
        }}
      >
        <textarea
          aria-label="Your question"
          className="field-sizing-content max-h-40 min-h-10 flex-1 resize-none rounded-md border border-stone-300 px-3 py-2 text-sm"
          rows={1}
          maxLength={4000}
          placeholder={messages.length > 0 && docIds.length === 0 ? hint : "Type your question"}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              send();
            }
          }}
        />
        <button
          type="submit"
          disabled={!canSend}
          className="flex h-10 items-center gap-2 rounded-md bg-accent px-4 text-sm font-medium text-white hover:bg-accent-strong disabled:bg-stone-200 disabled:text-stone-500"
        >
          <PaperPlaneIcon aria-hidden />
          Send
        </button>
      </form>
    </section>
  );
}
