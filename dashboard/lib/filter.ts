// Filters for the Questions page, read from the URL (?status=in_review&q=revenue)
// so a filtered view can be bookmarked or shared. Unit-tested in filter.test.ts.
import type { QuestionRow } from "./types";

export const STATUS_FILTERS = ["all", "open", "in_review", "answered", "overdue"] as const;
export type StatusFilter = (typeof STATUS_FILTERS)[number];

/** Anything unknown in the URL falls back to "all" instead of an empty page. */
export function parseStatus(value: string | undefined): StatusFilter {
  return STATUS_FILTERS.includes(value as StatusFilter) ? (value as StatusFilter) : "all";
}

export function matchesStatus(row: QuestionRow, status: StatusFilter): boolean {
  if (status === "all") return true;
  if (status === "overdue") return row.overdue;
  return row.status === status;
}

/** Case-insensitive match on the question text or its id; every word must appear. */
export function matchesSearch(row: QuestionRow, query: string): boolean {
  const haystack = `${row.question_id} ${row.question}`.toLowerCase();
  return query.toLowerCase().split(/\s+/).filter(Boolean).every((word) => haystack.includes(word));
}

export function filterQuestions(rows: QuestionRow[], status: StatusFilter, query: string): QuestionRow[] {
  return rows.filter((row) => matchesStatus(row, status) && matchesSearch(row, query));
}

/** How many rows each status chip would show, for the counts on the chips. */
export function countByStatus(rows: QuestionRow[]): Record<StatusFilter, number> {
  return Object.fromEntries(
    STATUS_FILTERS.map((status) => [status, rows.filter((row) => matchesStatus(row, status)).length]),
  ) as Record<StatusFilter, number>;
}
