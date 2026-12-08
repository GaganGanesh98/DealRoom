// All questions, most urgent first. Used on the overview (top few) and the Questions page.
import { MessagesSquare, SearchX } from "lucide-react";
import { EmptyState } from "@/components/empty-state";
import { StatusBadge } from "@/components/status-badge";
import { Card } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import type { DashboardView, QuestionRow } from "@/lib/types";
import { byUrgency, formatAge } from "@/lib/view";

type Props = { view: DashboardView; rows?: QuestionRow[]; limit?: number };

/** rows: an already filtered list; defaults to every question in the view. */
export function QuestionsTable({ view, rows: given, limit }: Props) {
  const rows = byUrgency(given ?? view.questions).slice(0, limit);
  if (rows.length === 0) {
    return given && view.questions.length > 0
      ? <EmptyState icon={SearchX} title="No questions match"
          description="Try another status or fewer search words." />
      : <EmptyState icon={MessagesSquare} title="No questions yet"
          description="Questions from the buyer agent appear here as soon as they arrive." />;
  }
  const seller = view.side === "seller";
  return (
    <Card className="overflow-hidden">
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead className="w-44">Id</TableHead>
            <TableHead>Question</TableHead>
            <TableHead className="w-40">Status</TableHead>
            <TableHead className="w-20">Age</TableHead>
            {seller && <TableHead className="w-32">Waiting for</TableHead>}
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((q) => (
            <TableRow key={q.question_id}>
              <TableCell className="font-mono text-xs text-muted-foreground">{q.question_id}</TableCell>
              <TableCell>{q.question}</TableCell>
              <TableCell><StatusBadge status={q.status} overdue={q.overdue} /></TableCell>
              <TableCell className="whitespace-nowrap tabular-nums text-muted-foreground">{formatAge(q.age_hours)}</TableCell>
              {seller && <TableCell className="font-mono text-xs">{q.waiting_for.join(", ")}</TableCell>}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Card>
  );
}
