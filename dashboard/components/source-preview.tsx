"use client";
// Side panel that shows a cited document, with the cited passage highlighted (or, for
// older answers that cite only the document, the lines that share a figure with it). Built on the native <dialog> element: showModal() gives the backdrop,
// focus trapping and Escape-to-close without a UI library.
//
// The document text is data from the data room. It is rendered as plain text (React
// escapes it), never as HTML, so nothing inside a document can run in the page.
import { FileText, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { loadDocument } from "@/app/actions";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { highlightedLines, passageLines } from "@/lib/highlight";
import type { DocumentView } from "@/lib/types";
import { cn } from "@/lib/utils";

type State = { status: "loading" } | { status: "error"; error: string } | { status: "ready"; document: DocumentView };

const LEVEL = {
  buyer_visible: { label: "Buyer visible", variant: "success" },
  summary_only: { label: "Summary only", variant: "warning" },
  never_share: { label: "Never share", variant: "danger" },
} as const;

type Props = { documentId: string | null; passageId?: string | null; answer: string; onClose: () => void };

export function SourcePreview({ documentId, passageId, answer, onClose }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [state, setState] = useState<State>({ status: "loading" });

  useEffect(() => {
    if (!documentId) return;
    dialog.current?.showModal();
    setState({ status: "loading" });
    let current = true; // ignore a late answer if another chip was clicked meanwhile
    loadDocument(documentId).then((result) => {
      if (!current) return;
      setState(result.ok ? { status: "ready", document: result.document } : { status: "error", error: result.error });
    });
    return () => { current = false; };
  }, [documentId]);

  return (
    <dialog ref={dialog} onClose={onClose}
      onClick={(e) => e.target === dialog.current && dialog.current?.close()} // click on the backdrop
      className="fixed inset-y-0 left-auto right-0 m-0 h-full max-h-none w-full max-w-xl border-l bg-card p-0 text-card-foreground backdrop:bg-black/40">
      <div className="flex h-full flex-col gap-4 overflow-y-auto p-6">
        <div className="flex items-start justify-between gap-4">
          <p className="inline-flex items-center gap-2 font-mono text-sm text-muted-foreground">
            <FileText className="size-4" />{passageId ?? documentId}
          </p>
          <button onClick={() => dialog.current?.close()} aria-label="Close" className="rounded p-1 text-muted-foreground hover:bg-muted">
            <X className="size-4" />
          </button>
        </div>
        {state.status === "loading" && <div className="space-y-3"><Skeleton className="h-6 w-2/3" /><Skeleton className="h-64" /></div>}
        {state.status === "error" && <p role="alert" className="rounded-md border border-danger/40 bg-danger-muted p-3 text-sm text-danger">{state.error}</p>}
        {state.status === "ready" && <DocumentBody document={state.document} passageId={passageId} answer={answer} />}
      </div>
    </dialog>
  );
}

function DocumentBody({ document, passageId, answer }: { document: DocumentView; passageId?: string | null; answer: string }) {
  const lines = document.content.split("\n");
  const passage = document.passages.find((p) => p.id === passageId);
  const hits = passage ? passageLines(document.content, passage.content) : highlightedLines(document.content, answer);
  const level = LEVEL[document.access_level];
  return (
    <>
      <div className="space-y-2">
        <div className="flex flex-wrap gap-2">
          <Badge variant={level.variant}>{level.label}</Badge>
          <Badge>{document.category}</Badge>
          {document.content_kind === "summary" && <Badge>Summary, not the full text</Badge>}
        </div>
        <h2 className="text-lg font-semibold leading-snug">{document.title}</h2>
        <p className="text-xs text-muted-foreground">
          {passage
            ? `Highlighted: the cited passage, ${passage.location}.`
            : hits.size > 0
              ? "Highlighted: lines containing a figure from the answer."
              : "No line shares a figure with the answer, so nothing is highlighted."}
        </p>
      </div>
      <div className="rounded-lg border p-4 text-sm leading-relaxed">
        {lines.map((line, index) => <DocumentLine key={index} line={line} highlighted={hits.has(index)} />)}
      </div>
    </>
  );
}

/** Just enough Markdown for the data-room files: headings, table rows, plain lines. */
function DocumentLine({ line, highlighted }: { line: string; highlighted: boolean }) {
  const mark = cn("rounded px-1", highlighted && "bg-warning-muted font-medium text-foreground ring-1 ring-warning/40");
  if (/^\|?\s*-{3,}/.test(line)) return null; // the |---|---| separator under a table header
  if (line.startsWith("#")) return <p className="mb-2 mt-1 font-semibold">{line.replace(/^#+\s*/, "")}</p>;
  if (line.startsWith("|")) {
    const cells = line.split("|").slice(1, -1).map((cell) => cell.trim());
    return (
      <div className={cn("flex justify-between gap-4 border-b py-1 last:border-0", mark)}>
        {cells.map((cell, i) => <span key={i} className={i > 0 ? "tabular-nums" : ""}>{cell}</span>)}
      </div>
    );
  }
  if (!line.trim()) return <div className="h-3" />;
  return <p className={mark}>{line}</p>;
}
