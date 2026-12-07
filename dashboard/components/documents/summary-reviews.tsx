"use client";
// summary_only documents waiting for the lawyer. Buyers see nothing of such a document
// until its summary is approved here; after that they see only the summary.
// The draft comes from a model allowed to read confidential text, or is empty when no
// such model is configured, in which case the lawyer writes it.
import { Check, FileText, X } from "lucide-react";
import { useState, useTransition } from "react";
import { toast } from "sonner";
import { decideSummaryAction } from "@/app/actions";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type { SummaryReview } from "@/lib/types";

export function SummaryReviews({ items }: { items: SummaryReview[] }) {
  return (
    <ul className="space-y-4">
      {items.map((item) => <ReviewCard key={item.document_id} item={item} />)}
    </ul>
  );
}

function ReviewCard({ item }: { item: SummaryReview }) {
  const [text, setText] = useState(item.draft);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [pending, startTransition] = useTransition();
  const edited = text.trim() !== item.draft.trim();

  function submit(approve: boolean) {
    startTransition(async () => {
      const result = await decideSummaryAction({
        documentId: item.document_id,
        approve,
        summary: approve && edited ? text.trim() : undefined, // only sent when changed
        reason: approve ? undefined : reason.trim(),
      });
      if (result.ok) toast.success(`${item.document_id} ${approve ? "summary approved: buyers can now see it" : "summary rejected"}`);
      else toast.error(`Could not ${approve ? "approve" : "reject"} ${item.document_id}`, { description: result.error });
    });
  }

  return (
    <li className="space-y-3 rounded-lg border p-4">
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <FileText className="size-4 text-muted-foreground" />
        <span className="font-mono text-xs">{item.document_id}</span>
        <span className="font-medium">{item.title}</span>
        <Badge variant="warning" className="ml-auto">
          {item.drafted_by === "none" ? "No draft" : `Drafted by ${item.drafted_by}`}
        </Badge>
      </div>
      {item.note && <p className="text-xs text-muted-foreground">{item.note}</p>}
      <label htmlFor={`summary-${item.document_id}`} className="sr-only">Summary for buyers</label>
      <textarea id={`summary-${item.document_id}`} value={text} onChange={(e) => setText(e.target.value)}
        rows={3} maxLength={1200} placeholder="Write what buyers may know about this document, without figures or names."
        className="w-full resize-y rounded-md border bg-background p-3 text-sm leading-relaxed focus:outline-none focus:ring-2 focus:ring-accent/50" />
      {rejecting ? (
        <div className="flex flex-wrap gap-2">
          <input value={reason} onChange={(e) => setReason(e.target.value)} autoFocus maxLength={500}
            placeholder="Why? For example: should stay never_share"
            className="min-w-64 flex-1 rounded-md border bg-background px-3 py-2 text-sm" />
          <Button variant="danger" disabled={pending || !reason.trim()} onClick={() => submit(false)}><X />Reject</Button>
          <Button variant="ghost" disabled={pending} onClick={() => setRejecting(false)}>Cancel</Button>
        </div>
      ) : (
        <div className="flex gap-2">
          <Button disabled={pending || !text.trim()} onClick={() => submit(true)}>
            <Check />{edited ? "Approve my version" : "Approve summary"}
          </Button>
          <Button variant="danger" disabled={pending} onClick={() => setRejecting(true)}><X />Reject…</Button>
        </div>
      )}
    </li>
  );
}
