// Clears a rejected or broken token and sends the user back to the sign-in page.
// A route handler, because a page cannot change cookies while it renders.
import { cookies } from "next/headers";
import { NextResponse, type NextRequest } from "next/server";
import { TOKEN_COOKIE } from "@/lib/api";

const REASONS = new Set(["signed_out", "expired", "malformed", "forbidden"]);

export async function GET(request: NextRequest) {
  (await cookies()).delete(TOKEN_COOKIE);
  const asked = request.nextUrl.searchParams.get("reason") ?? "signed_out";
  const reason = REASONS.has(asked) ? asked : "signed_out";
  return NextResponse.redirect(new URL(`/login?error=${reason}`, request.url));
}
