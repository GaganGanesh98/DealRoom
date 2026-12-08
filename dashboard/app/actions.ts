"use server";
// Server actions: run on the Next.js server, called from forms.
import { revalidatePath } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { ApiError, decide, TOKEN_COOKIE } from "@/lib/api";
import { checkToken } from "@/lib/token";

export async function signIn(form: FormData) {
  const checked = checkToken(String(form.get("token") ?? ""));
  if (!checked.ok) redirect(`/login?error=${checked.reason}`);
  (await cookies()).set(TOKEN_COOKIE, checked.token, {
    httpOnly: true, sameSite: "strict", secure: process.env.NODE_ENV === "production", path: "/",
  });
  redirect("/");
}

export async function signOut() {
  (await cookies()).delete(TOKEN_COOKIE);
  redirect("/login");
}

export type ActionResult = { ok: true } | { ok: false; error: string };

/** Approve or reject a held answer. Returns a result instead of throwing, so the
 *  button can show a toast either way. */
export async function decideAnswer(questionId: string, approve: boolean): Promise<ActionResult> {
  try {
    await decide(questionId, approve);
  } catch (error) {
    if (error instanceof ApiError) return { ok: false, error: `The API refused (${error.status}).` };
    throw error; // includes Next.js redirects, which must propagate
  }
  revalidatePath("/", "layout"); // counts in the sidebar and tiles change too
  return { ok: true };
}
