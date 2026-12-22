import Head from "next/head";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { PlusIcon } from "@radix-ui/react-icons";
import Chat from "@/components/Chat";
import DocumentsPanel from "@/components/DocumentsPanel";
import UploadPanel from "@/components/UploadPanel";
import { errorMessage, listDocuments } from "@/lib/api";

export default function Home() {
  const documents = useQuery({ queryKey: ["documents"], queryFn: listDocuments });
  // storing what is excluded means new uploads are selected by default
  const [excluded, setExcluded] = useState<Set<string>>(new Set());
  const [useAgents, setUseAgents] = useState(true);
  const [chatKey, setChatKey] = useState(0); // a new key starts a new conversation

  const all = documents.data ?? [];
  const selected = all.filter((doc) => !excluded.has(doc.doc_id)).map((doc) => doc.doc_id);

  return (
    <>
      <Head>
        <title>Research Assistant</title>
        <meta name="viewport" content="width=device-width, initial-scale=1" />
      </Head>
      <div className="mx-auto flex min-h-dvh max-w-6xl flex-col gap-4 p-4 lg:h-dvh">
        <header className="flex items-center justify-between gap-4">
          <h1 className="text-lg font-semibold">Research Assistant</h1>
          <button
            type="button"
            className="flex items-center gap-1.5 rounded-md border border-stone-300 bg-white px-3 py-1.5 text-sm hover:bg-stone-100"
            onClick={() => setChatKey((key) => key + 1)}
          >
            <PlusIcon aria-hidden />
            New chat
          </button>
        </header>
        <main className="grid min-h-0 flex-1 gap-4 lg:grid-cols-[19rem_1fr] lg:grid-rows-[minmax(0,1fr)]">
          <div className="min-w-0 space-y-4 lg:overflow-y-auto">
            <UploadPanel />
            {documents.isError && (
              <p role="alert" className="panel text-sm text-red-700">
                {errorMessage(documents.error)}
              </p>
            )}
            {all.length > 0 && (
              <DocumentsPanel
                documents={all}
                excluded={excluded}
                onExcludedChange={setExcluded}
              />
            )}
            <label className="panel flex cursor-pointer items-start gap-3">
              <input
                type="checkbox"
                className="mt-0.5 size-4 shrink-0 accent-accent"
                checked={useAgents}
                onChange={(event) => setUseAgents(event.target.checked)}
              />
              <span>
                <span className="panel-title block">Review answers</span>
                <span className="block text-xs text-stone-600">
                  A critic checks each answer and an editor corrects it. Slower, more reliable.
                </span>
              </span>
            </label>
          </div>
          <Chat
            key={chatKey}
            docIds={selected}
            hasDocuments={all.length > 0}
            useAgents={useAgents}
          />
        </main>
      </div>
    </>
  );
}
