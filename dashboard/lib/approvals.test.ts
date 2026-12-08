import { describe, expect, it } from "vitest";
import { editedAnswer, isEdited, pickSelected } from "./approvals";
import type { PendingAnswer } from "./types";

const item = (id: string): PendingAnswer => ({ question_id: id, question: id, draft: "d", citations: [], reasons: [] });

describe("pickSelected", () => {
  it("returns the chosen answer, or the first when it is no longer pending", () => {
    const items = [item("a"), item("b")];
    expect(pickSelected(items, "b")?.question_id).toBe("b");
    expect(pickSelected(items, "gone")?.question_id).toBe("a");
    expect(pickSelected([], "a")).toBeUndefined();
  });
});

describe("isEdited and editedAnswer", () => {
  it("ignores whitespace at the ends", () => {
    expect(isEdited(" Revenue was EUR 184.6m. ", "Revenue was EUR 184.6m.")).toBe(false);
    expect(editedAnswer(" Revenue was EUR 184.6m. ", "Revenue was EUR 184.6m.")).toBeUndefined();
  });

  it("sends a changed draft, but never an empty one", () => {
    expect(editedAnswer("Revenue was EUR 184.6m (audited).", "Revenue was EUR 184.6m.")).toBe("Revenue was EUR 184.6m (audited).");
    expect(editedAnswer("   ", "Revenue was EUR 184.6m.")).toBeUndefined();
  });
});
