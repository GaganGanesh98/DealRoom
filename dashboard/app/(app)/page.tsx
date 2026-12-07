// Overview: the numbers, then what needs attention first.
import { CircleCheck } from "lucide-react";
import Link from "next/link";
import { EmptyState } from "@/components/empty-state";
import { KpiTiles } from "@/components/kpi-tiles";
import { QuestionsTable } from "@/components/questions-table";
import { getDashboard } from "@/lib/api";

export default async function OverviewPage() {
  const view = await getDashboard(); // already fetched by the layout; cache() reuses it
  // Answered questions need nothing more from anyone, so they are left out here.
  const unanswered = view.questions.filter((q) => q.status !== "answered");
  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Overview</h1>
        <p className="text-sm text-muted-foreground">
          Due-diligence questions from the buyer and where each one stands.
        </p>
      </div>
      <KpiTiles view={view} />
      <section className="space-y-3">
        <div className="flex items-baseline justify-between">
          <h2 className="text-lg font-semibold">Needs attention</h2>
          <Link href="/questions" className="text-sm text-accent hover:underline">All questions</Link>
        </div>
        {unanswered.length === 0 ? (
          <EmptyState icon={CircleCheck} title="Nothing needs attention"
            description="Every question has been answered." />
        ) : (
          <QuestionsTable view={view} rows={unanswered} limit={5} />
        )}
      </section>
    </div>
  );
}
