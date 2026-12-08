import { describe, expect, it } from "vitest";
import { DEFAULT_LEVEL, errorDetail, formatSize, isClutter, problemWith } from "./upload";

describe("problemWith", () => {
  it("accepts supported types whatever the case", () => {
    expect(problemWith("Finance/Q3 report.PDF", 1000)).toBeNull();
    expect(problemWith("notes.md", 10)).toBeNull();
  });
  it("names the problem", () => {
    expect(problemWith("photo.png", 10)).toBe("Unsupported type (.png)");
    expect(problemWith("README", 10)).toBe("Unsupported type");
    expect(problemWith("big.pdf", 21 * 1024 * 1024)).toBe("Larger than 20 MB");
    expect(problemWith("empty.txt", 0)).toBe("Empty file");
  });
});

describe("isClutter", () => {
  it("skips hidden and lock files inside folders", () => {
    expect(isClutter("Deal/.DS_Store")).toBe(true);
    expect(isClutter("Deal/~$contract.docx")).toBe(true);
    expect(isClutter("__MACOSX/Deal/a.pdf")).toBe(true);
    expect(isClutter("Deal/contract.docx")).toBe(false);
  });
});

describe("errorDetail", () => {
  it("reads FastAPI's detail in both shapes", () => {
    expect(errorDetail('{"detail":"blocked for buyer_visible: IBAN at ¶1"}')).toBe("blocked for buyer_visible: IBAN at ¶1");
    expect(errorDetail('{"detail":[{"msg":"Input should be never_share"}]}')).toBe("Input should be never_share");
    expect(errorDetail("Internal Server Error")).toBe("Internal Server Error");
  });
});

it("defaults to the safest level", () => {
  expect(DEFAULT_LEVEL).toBe("never_share");
});

it("formats sizes", () => {
  expect(formatSize(512)).toBe("512 B");
  expect(formatSize(2048)).toBe("2 KB");
  expect(formatSize(3 * 1024 * 1024)).toBe("3.0 MB");
});
