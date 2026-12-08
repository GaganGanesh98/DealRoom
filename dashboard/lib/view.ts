// Pure display helpers, unit-tested in view.test.ts.
import type { QuestionRow, Status } from "./types";

export const STATUS_LABEL: Record<Status, string> = {
  open: "Open",
  in_review: "In review",
  answered: "Answered",
};

export function formatAge(hours: number): string {
  if (hours < 1) return "under 1 h";
  if (hours < 48) return `${Math.floor(hours)} h`;
  return `${Math.floor(hours / 24)} days`;
}

/** Overdue first, then oldest first: what needs attention is at the top. */
export function byUrgency(rows: QuestionRow[]): QuestionRow[] {
  return [...rows].sort(
    (a, b) => Number(b.overdue) - Number(a.overdue) || b.age_hours - a.age_hours,
  );
}

/** How many questions are waiting for this role's approval: the sidebar badge. */
export function waitingForRole(rows: QuestionRow[], role: string): number {
  return rows.filter((row) => row.waiting_for.includes(role)).length;
}
