import { describe, expect, it } from "vitest";
import { checkToken, displayClaims } from "./token";

const part = (o: object) => Buffer.from(JSON.stringify(o)).toString("base64url");
const make = (exp: number) => `${part({ alg: "HS256" })}.${part({ sub: "anna", exp })}.c2ln`;
const NOW = 1_000_000;

describe("checkToken", () => {
  it("accepts a well-formed, unexpired token and strips whitespace", () => {
    const token = make(NOW + 60);
    expect(checkToken(`  ${token.slice(0, 10)}\n${token.slice(10)} `, NOW)).toEqual({ ok: true, token });
  });

  it("flags a token shortened with an ellipsis", () => {
    expect(checkToken("eyJhbGciOi…abc", NOW)).toEqual({ ok: false, reason: "shortened" });
  });

  it("rejects empty, non-JWT and non-ASCII input", () => {
    expect(checkToken("   ", NOW)).toEqual({ ok: false, reason: "empty" });
    expect(checkToken("not-a-token", NOW)).toEqual({ ok: false, reason: "malformed" });
    expect(checkToken(`${make(NOW + 60)}é`, NOW)).toEqual({ ok: false, reason: "malformed" });
  });

  it("rejects a token without exp or with an unreadable payload", () => {
    expect(checkToken(`${part({})}.${part({ sub: "x" })}.c2ln`, NOW)).toEqual({ ok: false, reason: "malformed" });
    expect(checkToken("a.b.c", NOW)).toEqual({ ok: false, reason: "malformed" });
  });

  it("rejects an expired token", () => {
    expect(checkToken(make(NOW - 1), NOW)).toEqual({ ok: false, reason: "expired" });
  });
});

describe("displayClaims", () => {
  it("reads name and role from the payload", () => {
    const token = `${part({ alg: "HS256" })}.${part({ sub: "anna", role: "seller_cfo" })}.c2ln`;
    expect(displayClaims(token)).toEqual({ name: "anna", role: "seller_cfo" });
  });

  it("falls back to unknown for a payload it cannot read", () => {
    expect(displayClaims("a.b.c")).toEqual({ name: "unknown", role: "unknown" });
  });
});
