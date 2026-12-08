import { describe as group, expect, it } from "vitest";
import { describe, formatTime } from "./trail";
import type { AuditEntry } from "./types";

const entry = (action: string, detail: Record<string, unknown> = {}, extra: Partial<AuditEntry> = {}): AuditEntry => ({
  at: "2026-12-07T16:03:00Z", actor: "anna", actor_role: "seller_cfo", action, document_ids: [], detail, ...extra,
});

group("describe", () => {
  it("explains why an answer was held", () => {
    const item = describe(entry("answer_held_for_approval",
      { reasons: ["answer touches financials"], approvals_needed: ["seller_cfo"], redactions: ["41.2"] }));
    expect(item).toMatchObject({ title: "Held for approval", tone: "warning" });
    expect(item.detail).toBe("answer touches financials · needs seller_cfo · 1 figure redacted");
  });

  it("shows edits and reject reasons", () => {
    expect(describe(entry("approved", { edited: true })).title).toBe("Approved with edits");
    expect(describe(entry("rejected", { reason: "wrong year" })).detail).toBe('by anna: "wrong year"');
  });

  it("lists retrieved documents and falls back for unknown actions", () => {
    expect(describe(entry("documents_retrieved", {}, { document_ids: ["DR-007", "DR-008"] })).detail).toBe("DR-007, DR-008");
    expect(describe(entry("something_new")).title).toBe("something new");
  });
});

group("formatTime", () => {
  it("adds the date only for other days", () => {
    const now = new Date("2026-12-07T20:00:00Z");
    expect(formatTime("2026-12-07T16:03:00Z", now)).toMatch(/^\d\d:\d\d$/);
    expect(formatTime("2026-12-05T16:03:00Z", now)).toMatch(/^5 Dec \d\d:\d\d$/);
  });
});
