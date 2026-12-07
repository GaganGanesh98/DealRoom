import { describe, expect, it } from "vitest";
import type { QuestionRow } from "./types";
import { byUrgency, formatAge, waitingForRole } from "./view";

const row = (id: string, age: number, overdue: boolean): QuestionRow => ({
  question_id: id, question: id, status: "open", age_hours: age, overdue,
  waiting_for: [], reasons: [],
});

describe("formatAge", () => {
  it("uses hours below two days and days above", () => {
    expect(formatAge(0.4)).toBe("under 1 h");
    expect(formatAge(5.7)).toBe("5 h");
    expect(formatAge(73)).toBe("3 days");
  });
});

describe("byUrgency", () => {
  it("puts overdue questions first, then the oldest", () => {
    const sorted = byUrgency([row("new", 1, false), row("late", 50, true), row("old", 30, false)]);
    expect(sorted.map((r) => r.question_id)).toEqual(["late", "old", "new"]);
  });
});

describe("waitingForRole", () => {
  it("counts only questions waiting for the given role", () => {
    const rows = [
      { ...row("a", 1, false), waiting_for: ["seller_cfo"] },
      { ...row("b", 1, false), waiting_for: ["seller_lawyer"] },
      { ...row("c", 1, false), waiting_for: ["seller_cfo", "seller_lawyer"] },
    ];
    expect(waitingForRole(rows, "seller_cfo")).toBe(2);
  });
});
