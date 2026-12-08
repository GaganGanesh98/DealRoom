// Every question in the deal, filtered by ?status= and ?q= from the URL.
import { QuestionsTable } from "@/components/questions-table";
import { StatusFilterChips } from "@/components/status-filter";
import { getDashboard } from "@/lib/api";
import { countByStatus, filterQuestions, matchesSearch, parseStatus } from "@/lib/filter";

type Props = { searchParams: Promise<{ status?: string; q?: string }> };

export default async function QuestionsPage({ searchParams }: Props) {
  const params = await searchParams;
  const status = parseStatus(params.status);
  const query = (params.q ?? "").trim();
  const view = await getDashboard();
  const rows = filterQuestions(view.questions, status, query);
  // Chip counts follow the search, so they say what clicking each chip would show.
  const counts = countByStatus(view.questions.filter((row) => matchesSearch(row, query)));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Questions</h1>
        <p className="text-sm text-muted-foreground">
          {query ? <>{rows.length} matching &ldquo;{query}&rdquo;</> : <>{view.questions.length} questions</>}, overdue and oldest first.
        </p>
      </div>
      <StatusFilterChips active={status} counts={counts} query={query} />
      <QuestionsTable view={view} rows={rows} />
    </div>
  );
}
