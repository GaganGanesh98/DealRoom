// Seller only: answers the risk check held back, waiting for this user's role.
import { ShieldCheck } from "lucide-react";
import { notFound } from "next/navigation";
import { ApprovalsWorkspace } from "@/components/approvals/approvals-workspace";
import { EmptyState } from "@/components/empty-state";
import { getApprovals, getDashboard } from "@/lib/api";

export default async function ApprovalsPage() {
  const view = await getDashboard();
  if (view.side !== "seller") notFound(); // the API would refuse anyway; this hides the page
  const approvals = await getApprovals();
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Approvals</h1>
        <p className="text-sm text-muted-foreground">
          Answers held back for a human check. Edit the draft if needed, then approve or reject.
        </p>
      </div>
      {approvals.length === 0 ? (
        <EmptyState icon={ShieldCheck} title="Nothing waiting for you"
          description="When the seller agent holds an answer that needs your role, it shows up here." />
      ) : (
        <ApprovalsWorkspace items={approvals} />
      )}
    </div>
  );
}
