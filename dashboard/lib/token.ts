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

// Reads the exp claim without verifying the signature: only the API can verify,
// this is just to give a clear message early.
function expiry(token: string): number | undefined {
  try {
    const payload = JSON.parse(Buffer.from(token.split(".")[1], "base64url").toString("utf8"));
    return typeof payload.exp === "number" ? payload.exp : undefined;
  } catch {
    return undefined;
  }
}
