"use client";
// Approve / Reject for one held answer. Calls the server action, then shows a toast
// with the outcome. useTransition keeps the buttons disabled while the request runs.
import { Check, X } from "lucide-react";
import { useTransition } from "react";
import { toast } from "sonner";
import { decideAnswer } from "@/app/actions";
import { Button } from "@/components/ui/button";

export function DecisionButtons({ questionId }: { questionId: string }) {
  const [pending, startTransition] = useTransition();

  function decide(approve: boolean) {
    startTransition(async () => {
      const result = await decideAnswer(questionId, approve);
      if (result.ok) toast.success(`${questionId} ${approve ? "approved" : "rejected"}`);
      else toast.error(`Could not ${approve ? "approve" : "reject"} ${questionId}`, { description: result.error });
    });
  }

  return (
    <div className="flex gap-2">
      <Button size="sm" disabled={pending} onClick={() => decide(true)}><Check />Approve</Button>
      <Button size="sm" variant="danger" disabled={pending} onClick={() => decide(false)}><X />Reject</Button>
    </div>
  );
}
