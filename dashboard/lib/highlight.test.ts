import { describe, expect, it } from "vitest";
import { figuresIn, highlightedLines, passageLines } from "./highlight";

describe("figuresIn", () => {
  it("normalises figures and skips citation ids and single digits", () => {
    expect([...figuresIn("Revenue was EUR 184.6m (DR-007), 1,250 staff, 3 sites.")]).toEqual(["184.6", "1250"]);
  });

  it("skips passage citations too", () => {
    expect([...figuresIn("Net debt 41.2m (DR-007#12, DR-004#summary)")]).toEqual(["41.2"]);
  });
});

describe("highlightedLines", () => {
  const doc = ["# Audited financial statements FY2025", "| Revenue | 184.6 |", "| EBITDA | 17.9 |", "| Net debt | 41.2 |"].join("\n");

  it("marks the lines that contain a figure from the answer", () => {
    expect([...highlightedLines(doc, "FY2025 revenue was EUR 184.6m.")]).toEqual([1]);
    expect([...highlightedLines(doc, "EBITDA 17.9m, net debt 41.2m")]).toEqual([2, 3]);
  });

  it("ignores years and marks nothing when the answer has no figures", () => {
    expect(highlightedLines(doc, "Yes, FY2025 was audited.").size).toBe(0);
  });
});

describe("passageLines", () => {
  it("marks exactly the lines of the cited passage", () => {
    const doc = "# Leases\n\nHamburg depot until 2031.\nRent EUR 1.2m.\n\nBremen site sold.";
    expect([...passageLines(doc, "Hamburg depot until 2031.\nRent EUR 1.2m.")]).toEqual([2, 3]);
    expect(passageLines(doc, "Something else entirely").size).toBe(0);
  });
});
