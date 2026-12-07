// Pure helpers for the approvals workspace, unit-tested in approvals.test.ts.
import type { PendingAnswer } from "./types";

/** The answer to show on the right: the one picked, or the first if it is gone (just decided). */
export function pickSelected(items: PendingAnswer[], selectedId: string | undefined): PendingAnswer | undefined {
  return items.find((item) => item.question_id === selectedId) ?? items[0];
}

/** True when the approver changed the draft. Whitespace at the ends does not count. */
export function isEdited(draft: string, original: string): boolean {
  return draft.trim() !== original.trim();
}

/** The text to send as edited_answer: only when it changed, never an empty string. */
export function editedAnswer(draft: string, original: string): string | undefined {
  return isEdited(draft, original) && draft.trim() ? draft.trim() : undefined;
}
