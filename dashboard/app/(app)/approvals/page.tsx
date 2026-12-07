// Seller only: answers the risk check held back, waiting for this user's role.
import { ShieldCheck } from "lucide-react";
import { notFound } from "next/navigation";
import { Citations } from "@/components/citations";
import { DecisionButtons } from "@/components/decision-buttons";
import { EmptyState } from "@/components/empty-state";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader } from "@/components/ui/card";
import { getApprovals, getDashboard } from "@/lib/api";

export default async function ApprovalsPage() {
  const view = await getDashboard();
  if (view.side !== "seller") notFound(); // the API would refuse anyway; this hides the page
  const approvals = await getApprovals();
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Approvals</h1>
        <p className="text-sm text-muted-foreground">Answers held back for a human check before they reach the buyer.</p>
      </div>
      {approvals.length === 0 ? (
        <EmptyState icon={ShieldCheck} title="Nothing waiting for you"
          description="When the seller agent holds an answer that needs your role, it shows up here." />
      ) : (
        <div className="space-y-3">
          {approvals.map((a) => (
            <Card key={a.question_id}>
              <CardHeader>
                <p className="font-mono text-xs text-muted-foreground">{a.question_id}</p>
                <p className="font-medium">{a.question}</p>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="rounded-md border bg-background p-3 leading-relaxed">{a.draft}</p>
                <div className="flex flex-wrap items-center gap-2 text-sm">
                  <span className="text-muted-foreground">Held because</span>
                  {a.reasons.map((r) => <Badge key={r} variant="warning">{r}</Badge>)}
                  <span className="ml-2 text-muted-foreground">Sources</span>
                  <Citations ids={a.citations} />
                </div>
                <DecisionButtons questionId={a.question_id} />
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
