import { useMutation, useQueryClient } from "@tanstack/react-query";
import { UploadIcon } from "@radix-ui/react-icons";
import { errorMessage, uploadDocument } from "@/lib/api";

export default function UploadPanel() {
  const queryClient = useQueryClient();
  const upload = useMutation({
    mutationFn: uploadDocument,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["documents"] }),
  });

  return (
    <section className="panel">
      <h2 className="panel-title">Add a document</h2>
      <label
        className={`mt-3 flex flex-col items-center gap-1 rounded-md border border-dashed px-4 py-6 text-center text-sm focus-within:outline-2 focus-within:outline-accent ${
          upload.isPending
            ? "border-stone-300 bg-stone-50 text-stone-500"
            : "cursor-pointer border-stone-400 hover:border-accent hover:bg-accent-soft"
        }`}
      >
        <UploadIcon className="size-5" aria-hidden />
        <span className="font-medium">{upload.isPending ? "Indexing…" : "Choose a file"}</span>
        <span className="text-xs text-stone-500">PDF, DOCX, HTML or TXT</span>
        <input
          type="file"
          accept=".pdf,.docx,.html,.htm,.txt"
          className="sr-only"
          disabled={upload.isPending}
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) upload.mutate(file);
            event.target.value = ""; // lets the same file be chosen again
          }}
        />
      </label>
      <p role="status" className="text-sm break-words">
        {upload.isSuccess && (
          <span className="mt-3 block text-accent-strong">
            {upload.data.filename} is ready ({upload.data.chunks} chunks).
          </span>
        )}
        {upload.isError && (
          <span className="mt-3 block text-red-700">{errorMessage(upload.error)}</span>
        )}
      </p>
    </section>
  );
}
