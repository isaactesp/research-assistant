import { useMutation, useQueryClient } from "@tanstack/react-query";
import { TrashIcon } from "@radix-ui/react-icons";
import { deleteDocument, errorMessage, type DocumentInfo } from "@/lib/api";

interface Props {
  documents: DocumentInfo[];
  excluded: Set<string>;
  onExcludedChange: (excluded: Set<string>) => void;
}

export default function DocumentsPanel({ documents, excluded, onExcludedChange }: Props) {
  const queryClient = useQueryClient();
  const remove = useMutation({
    mutationFn: deleteDocument,
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["documents"] }),
  });

  const selectedCount = documents.filter((doc) => !excluded.has(doc.doc_id)).length;
  const allSelected = selectedCount === documents.length;

  const toggle = (docId: string) => {
    const next = new Set(excluded);
    if (!next.delete(docId)) next.add(docId);
    onExcludedChange(next);
  };

  return (
    <section className="panel">
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="panel-title">
          Search in {selectedCount} of {documents.length}
        </h2>
        <button
          type="button"
          className="text-xs font-medium text-accent hover:underline"
          onClick={() =>
            onExcludedChange(new Set(allSelected ? documents.map((doc) => doc.doc_id) : []))
          }
        >
          {allSelected ? "Clear all" : "Select all"}
        </button>
      </div>
      <ul className="mt-2 max-h-72 divide-y divide-stone-100 overflow-y-auto">
        {documents.map((doc) => (
          <li key={doc.doc_id} className="flex items-center gap-2 py-2">
            <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-3">
              <input
                type="checkbox"
                className="size-4 shrink-0 accent-accent"
                checked={!excluded.has(doc.doc_id)}
                onChange={() => toggle(doc.doc_id)}
              />
              <span className="min-w-0">
                <span className="block truncate text-sm" title={doc.filename}>
                  {doc.filename}
                </span>
                <span className="block text-xs text-stone-500">
                  {doc.file_type}, {doc.chunks} {doc.chunks === 1 ? "chunk" : "chunks"}
                </span>
              </span>
            </label>
            <button
              type="button"
              aria-label={`Delete ${doc.filename}`}
              className="rounded p-1.5 text-stone-500 hover:bg-red-50 hover:text-red-700"
              disabled={remove.isPending}
              onClick={() => {
                if (window.confirm(`Delete ${doc.filename}?`)) remove.mutate(doc.doc_id);
              }}
            >
              <TrashIcon aria-hidden />
            </button>
          </li>
        ))}
      </ul>
      {remove.isError && <p className="mt-2 text-sm text-red-700">{errorMessage(remove.error)}</p>}
    </section>
  );
}
