// The status chips above the questions table. Plain links that change ?status=,
// so the server renders the filtered list and the browser back button works.
import Link from "next/link";
import { STATUS_FILTERS, type StatusFilter } from "@/lib/filter";
import { cn } from "@/lib/utils";

const LABEL: Record<StatusFilter, string> = {
  all: "All", open: "Open", in_review: "In review", answered: "Answered", overdue: "Overdue",
};

type Props = { active: StatusFilter; counts: Record<StatusFilter, number>; query: string };

export function StatusFilterChips({ active, counts, query }: Props) {
  return (
    <nav aria-label="Filter by status" className="flex flex-wrap gap-2">
      {STATUS_FILTERS.map((status) => {
        const params = new URLSearchParams();
        if (status !== "all") params.set("status", status);
        if (query) params.set("q", query);
        const href = params.size ? `/questions?${params}` : "/questions";
        return (
          <Link key={status} href={href} aria-current={status === active ? "page" : undefined}
            className={cn(
              "rounded-full border px-3 py-1 text-sm text-muted-foreground hover:bg-muted",
              status === active && "border-primary bg-primary text-primary-foreground hover:bg-primary",
            )}>
            {LABEL[status]} <span className="tabular-nums opacity-70">{counts[status]}</span>
          </Link>
        );
      })}
    </nav>
  );
}
