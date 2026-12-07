"use client";
// The passages an answer cites ("DR-012#2"), as chips. Clicking one opens the source
// preview of the whole document the passage belongs to.
import { FileText } from "lucide-react";
import { useState } from "react";
import { SourcePreview } from "@/components/source-preview";

export function Citations({ ids, answer }: { ids: string[]; answer: string }) {
  const [open, setOpen] = useState<string | null>(null);
  if (ids.length === 0) return <span className="text-xs text-muted-foreground">No sources cited</span>;
  return (
    <span className="inline-flex flex-wrap gap-1">
      {ids.map((id) => (
        <button key={id} onClick={() => setOpen(id)} title={`Open ${id}`}
          className="inline-flex items-center gap-1 rounded border bg-muted px-1.5 font-mono text-xs text-accent hover:border-accent">
          <FileText className="size-3" />{id}
        </button>
      ))}
      <SourcePreview documentId={open && documentOf(open)} passageId={open} answer={answer} onClose={() => setOpen(null)} />
    </span>
  );
}

/** "DR-012#2" -> "DR-012". Older answers cite the document id itself, which is kept. */
export function documentOf(citation: string): string {
  return citation.split("#")[0];
}
