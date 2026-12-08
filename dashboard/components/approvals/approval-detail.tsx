"use client";
// Right column: one held answer. The approver can edit the draft before approving,
// or reject it with a reason. Both go to the API, which writes them to the audit log.
import { Check, RotateCcw, X } from "lucide-react";
import { useState, useTransition } from "react";
import { toast } from "sonner";
import { decideAnswer } from "@/app/actions";
import { AuditTimeline } from "@/components/audit-timeline";
import { Citations } from "@/components/citations";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { editedAnswer, isEdited } from "@/lib/approvals";
import type { PendingAnswer } from "@/lib/types";

export function ApprovalDetail({ item }: { item: PendingAnswer }) {
  const [draft, setDraft] = useState(item.draft);
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [pending, startTransition] = useTransition();
  const edited = isEdited(draft, item.draft);

  function submit(approve: boolean) {
    startTransition(async () => {
      const result = await decideAnswer({
        questionId: item.question_id,
        approve,
        editedAnswer: approve ? editedAnswer(draft, item.draft) : undefined,
        reason: approve ? undefined : reason.trim(),
      });
      if (result.ok) {
        toast.success(approve ? `${item.question_id} approved${edited ? " with your edits" : ""}` : `${item.question_id} rejected`);
      } else {
        toast.error(`Could not ${approve ? "approve" : "reject"} ${item.question_id}`, { description: result.error });
      }
    });
  }

  return (
    <div className="grid xl:grid-cols-[1fr_280px]">
      <div className="flex flex-col gap-5 p-6">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <Badge variant="warning">In review</Badge>
            <span className="font-mono">{item.question_id}</span>
          </div>
          <h2 className="text-lg font-semibold leading-snug">{item.question}</h2>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs font-medium text-muted-foreground">
            <label htmlFor="draft">Draft answer, editable</label>
            {edited && (
              <button onClick={() => setDraft(item.draft)} className="inline-flex items-center gap-1 hover:text-foreground">
                <RotateCcw className="size-3" />Undo my edits
              </button>
            )}
          </div>
          <textarea id="draft" value={draft} onChange={(e) => setDraft(e.target.value)} rows={4}
            className="w-full resize-y rounded-md border bg-background p-3 leading-relaxed focus:outline-none focus:ring-2 focus:ring-accent/50" />
          <div className="flex items-center gap-2 text-sm">
            <span className="text-muted-foreground">Sources</span>
            <Citations ids={item.citations} answer={draft} />
          </div>
        </div>

        <div className="rounded-md border border-l-4 border-l-warning bg-warning-muted p-3 text-sm">
          <span className="font-semibold text-warning">Held for approval: </span>
          {item.reasons.join("; ")}
        </div>

        {rejecting ? (
          <div className="space-y-2 border-t pt-5">
            <label htmlFor="reason" className="text-sm font-medium">Why are you rejecting it?</label>
            <input id="reason" value={reason} onChange={(e) => setReason(e.target.value)} autoFocus maxLength={500}
              placeholder="For example: cites the wrong year"
              className="w-full rounded-md border bg-background px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-accent/50" />
            <div className="flex gap-2">
              <Button variant="danger" disabled={pending || !reason.trim()} onClick={() => submit(false)}><X />Reject answer</Button>
              <Button variant="ghost" disabled={pending} onClick={() => setRejecting(false)}>Cancel</Button>
            </div>
          </div>
        ) : (
          <div className="flex gap-2 border-t pt-5">
            <Button disabled={pending || !draft.trim()} onClick={() => submit(true)}>
              <Check />{edited ? "Approve edited answer" : "Approve and send"}
            </Button>
            <Button variant="danger" disabled={pending} onClick={() => setRejecting(true)}><X />Reject…</Button>
          </div>
        )}
      </div>
      <aside className="border-t p-6 xl:border-l xl:border-t-0">
        <AuditTimeline questionId={item.question_id} />
      </aside>
    </div>
  );
}
