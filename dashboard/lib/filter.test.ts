import { describe, expect, it } from "vitest";
import { countByStatus, filterQuestions, parseStatus } from "./filter";
import type { QuestionRow } from "./types";

const row = (id: string, question: string, status: QuestionRow["status"], overdue = false): QuestionRow => ({
  question_id: id, question, status, age_hours: 1, overdue, waiting_for: [], reasons: [],
});
const rows = [
  row("Q-1", "What was revenue in FY2025?", "answered"),
  row("Q-2", "Net debt at year end?", "in_review", true),
  row("Q-3", "Revenue by customer?", "open"),
];

describe("filterQuestions", () => {
  it("filters by status, with overdue as its own filter", () => {
    expect(filterQuestions(rows, "in_review", "").map((r) => r.question_id)).toEqual(["Q-2"]);
    expect(filterQuestions(rows, "overdue", "").map((r) => r.question_id)).toEqual(["Q-2"]);
  });

  it("searches text and ids, every word must match, any case", () => {
    expect(filterQuestions(rows, "all", "REVENUE").map((r) => r.question_id)).toEqual(["Q-1", "Q-3"]);
    expect(filterQuestions(rows, "all", "revenue customer").map((r) => r.question_id)).toEqual(["Q-3"]);
    expect(filterQuestions(rows, "all", "q-2").map((r) => r.question_id)).toEqual(["Q-2"]);
  });
});

describe("parseStatus and countByStatus", () => {
  it("falls back to all for unknown values", () => {
    expect(parseStatus("nonsense")).toBe("all");
    expect(parseStatus("open")).toBe("open");
  });

  it("counts rows per chip", () => {
    expect(countByStatus(rows)).toEqual({ all: 3, open: 1, in_review: 1, answered: 1, overdue: 1 });
  });
});
