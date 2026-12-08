import { describe, expect, it } from "vitest";
import { isDemoRole, navItems, pageTitle, roleLabel } from "./nav";

describe("navItems", () => {
  it("gives the seller approvals and the buyer answers", () => {
    expect(navItems("seller").map((i) => i.href)).toEqual(["/", "/approvals", "/questions"]);
    expect(navItems("buyer").map((i) => i.href)).toEqual(["/", "/answers", "/questions"]);
  });

  it("adds Documents for the lawyer only", () => {
    expect(navItems("seller", "seller_lawyer").map((i) => i.href)).toContain("/documents");
    expect(navItems("seller", "seller_cfo").map((i) => i.href)).not.toContain("/documents");
  });
});

describe("pageTitle", () => {
  it("names known pages and falls back to Overview", () => {
    expect(pageTitle("/approvals")).toBe("Approvals");
    expect(pageTitle("/documents")).toBe("Documents");
    expect(pageTitle("/documents/drive")).toBe("Documents");
    expect(pageTitle("/nowhere")).toBe("Overview");
  });
});

describe("roleLabel", () => {
  it("formats role names for display", () => {
    expect(roleLabel("seller_cfo")).toBe("Seller CFO");
    expect(roleLabel("buyer_analyst")).toBe("Buyer Analyst");
    expect(roleLabel("seller_lawyer")).toBe("Seller Lawyer");
  });
});

describe("isDemoRole", () => {
  it("allows the four deal roles but not admin", () => {
    expect(isDemoRole("seller_cfo")).toBe(true);
    expect(isDemoRole("admin")).toBe(false);
  });
});
