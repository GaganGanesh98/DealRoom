// The four numbers at the top of the overview.
import { Card } from "@/components/ui/card";
import type { DashboardView } from "@/lib/types";
import { cn } from "@/lib/utils";

export function KpiTiles({ view }: { view: DashboardView }) {
  const { counts } = view;
  const tiles = [
    { label: "In review", value: counts.in_review,
      hint: view.side === "seller" ? "held for a human check" : "with the seller" },
    { label: "Open", value: counts.open, hint: "not answered yet" },
    { label: "Answered", value: counts.answered, hint: "released to the buyer" },
    { label: `Overdue (> ${view.sla_hours} h)`, value: counts.overdue,
      hint: counts.overdue > 0 ? "past the answer deadline" : "all within the deadline", alert: counts.overdue > 0 },
  ];
  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {tiles.map((t) => (
        <Card key={t.label} className={cn("p-4", t.alert && "border-danger/40 bg-danger-muted")}>
          <p className="text-sm text-muted-foreground">{t.label}</p>
          <p className={cn("mt-1 text-3xl font-semibold tabular-nums", t.alert && "text-danger")}>{t.value}</p>
          <p className="mt-1 text-xs text-muted-foreground">{t.hint}</p>
        </Card>
      ))}
    </div>
  );
}
