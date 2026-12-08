// Checks a pasted access token before it goes into a cookie or an HTTP header.
// Headers can only carry ASCII, so a token with a typographic character (for example
// "…" from a shortened copy) would crash the server-side fetch instead of failing cleanly.

export type TokenCheck = { ok: true; token: string } | { ok: false; reason: TokenProblem };
export type TokenProblem = "empty" | "shortened" | "malformed" | "expired";

export const TOKEN_MESSAGES: Record<TokenProblem | "signed_out" | "forbidden", string> = {
  empty: "Paste a token first.",
  shortened: "That token was cut short (it contains …). Copy the whole line that python -m api.auth printed.",
  malformed: "That is not a valid token. Copy the whole line that python -m api.auth printed, with no extra characters.",
  expired: "That token has expired. Create a new one with python -m api.auth.",
  signed_out: "Your session ended or the token was rejected. Sign in again.",
  forbidden: "Your role cannot open the dashboard.",
};

// A JWT is three base64url parts separated by dots.
const JWT_SHAPE = /^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/;

export function checkToken(raw: string, nowSeconds = Date.now() / 1000): TokenCheck {
  const token = raw.replace(/\s+/g, ""); // a wrapped paste can contain line breaks
  if (!token) return { ok: false, reason: "empty" };
  if (token.includes("…")) return { ok: false, reason: "shortened" };
  if (!JWT_SHAPE.test(token)) return { ok: false, reason: "malformed" };
  const exp = expiry(token);
  if (exp === undefined) return { ok: false, reason: "malformed" };
  if (exp <= nowSeconds) return { ok: false, reason: "expired" };
  return { ok: true, token };
}

// Reads the payload without verifying the signature: only the API can verify.
// The dashboard uses it for early messages and display, never to decide access.
function payload(token: string): Record<string, unknown> | undefined {
  try {
    return JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
  } catch {
    return undefined;
  }
}

function expiry(token: string): number | undefined {
  const exp = payload(token)?.exp;
  return typeof exp === "number" ? exp : undefined;
}

/** Name and role for the sidebar. Display only: the API checks the role on every request. */
export function displayClaims(token: string): { name: string; role: string } {
  const claims = payload(token) ?? {};
  return {
    name: typeof claims.sub === "string" ? claims.sub : "unknown",
    role: typeof claims.role === "string" ? claims.role : "unknown",
  };
}
