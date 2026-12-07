// Turns raw audit-log rows into timeline lines a person can read. Unit-tested in trail.test.ts.
import type { AuditEntry } from "./types";

export type Tone = "info" | "neutral" | "warning" | "success" | "danger";
export type TimelineItem = { title: string; detail: string; tone: Tone; at: string };

const list = (value: unknown): string[] => (Array.isArray(value) ? value.map(String) : []);

export function describe(entry: AuditEntry): TimelineItem {
  const by = entry.actor;
  const docs = entry.document_ids.join(", ");
  const d = entry.detail;
  const base = { at: entry.at };
  switch (entry.action) {
    case "question_received":
      return { ...base, title: "Question received", detail: `from ${by}`, tone: "info" };
    case "documents_retrieved":
      return { ...base, title: "Documents retrieved", detail: docs || "none found", tone: "neutral" };
    case "answer_held_for_approval": {
      const redactions = list(d.redactions).length;
      return { ...base, title: "Held for approval",
        detail: `${list(d.reasons).join("; ")} · needs ${list(d.approvals_needed).join(", ")}` +
          (redactions ? ` · ${redactions} figure${redactions > 1 ? "s" : ""} redacted` : ""),
        tone: "warning" };
    }
    case "answer_sent":
      return { ...base, title: "Answer sent without review", detail: `cites ${docs || "nothing"}`, tone: "success" };
    case "approved":
      return { ...base, title: d.edited ? "Approved with edits" : "Approved",
        detail: `by ${by} (${entry.actor_role})`, tone: "success" };
    case "rejected":
      return { ...base, title: "Rejected", detail: `by ${by}${d.reason ? `: "${d.reason}"` : ""}`, tone: "danger" };
    case "answer_delivered":
      return { ...base, title: "Delivered to the buyer", detail: `read by ${by}`, tone: "success" };
    default:
      return { ...base, title: entry.action.replaceAll("_", " "), detail: by, tone: "neutral" };
  }
}

/** "17:03", or "7 Dec 17:03" when it is not today. In the viewer's time zone. */
export function formatTime(iso: string, now = new Date()): string {
  const at = new Date(iso);
  const time = at.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
  if (at.toDateString() === now.toDateString()) return time;
  return `${at.toLocaleDateString("en-GB", { day: "numeric", month: "short" })} ${time}`;
}
