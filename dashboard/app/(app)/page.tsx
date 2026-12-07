// Overview: the numbers, then what needs attention first.
import Link from "next/link";
import { KpiTiles } from "@/components/kpi-tiles";
import { QuestionsTable } from "@/components/questions-table";
import { getDashboard } from "@/lib/api";

export default async function OverviewPage() {
  const view = await getDashboard(); // already fetched by the layout; cache() reuses it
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
        {/* answered questions need nothing more from anyone, so they are left out here */}
        <QuestionsTable view={view} rows={view.questions.filter((q) => q.status !== "answered")} limit={5} />
      </section>
    </div>
  );
}
