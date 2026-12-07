"use server";
// Server actions: run on the Next.js server, called from forms.
import { revalidatePath } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import {
  ApiError, decide, type DecisionInput, decideSummary, demoEnabled, demoToken, getDocument, getTrail,
  type SummaryDecisionInput, TOKEN_COOKIE, uploadDocument,
} from "@/lib/api";
import type { AuditEntry, DocumentView, UploadResult } from "@/lib/types";
import { errorDetail } from "@/lib/upload";
import { isDemoRole } from "@/lib/nav";
import { checkToken } from "@/lib/token";

async function setToken(token: string) {
  (await cookies()).set(TOKEN_COOKIE, token, {
    httpOnly: true, sameSite: "strict", secure: process.env.NODE_ENV === "production", path: "/",
  });
}

export async function signIn(form: FormData) {
  const checked = checkToken(String(form.get("token") ?? ""));
  if (!checked.ok) redirect(`/login?error=${checked.reason}`);
  await setToken(checked.token);
  redirect("/");
}

/** Demo mode only: sign in as another role with a fresh one-hour token from the API. */
export async function switchRole(role: string) {
  if (!demoEnabled() || !isDemoRole(role)) redirect("/login");
  await setToken(await demoToken(role));
  redirect("/");
}

export async function signOut() {
  (await cookies()).delete(TOKEN_COOKIE);
  redirect("/login");
}

export type ActionResult = { ok: true } | { ok: false; error: string };

/** Approve or reject a held answer. Returns a result instead of throwing, so the
 *  button can show a toast either way. */
export async function decideAnswer(input: DecisionInput): Promise<ActionResult> {
  try {
    await decide(input);
  } catch (error) {
    if (error instanceof ApiError) return { ok: false, error: `The API refused (${error.status}).` };
    throw error; // includes Next.js redirects, which must propagate
  }
  revalidatePath("/", "layout"); // counts in the sidebar and tiles change too
  return { ok: true };
}

/** Loads a cited document for the source preview. A server action, because the
 *  token is in an httpOnly cookie that browser code cannot read. */
export async function loadDocument(
  id: string,
): Promise<{ ok: true; document: DocumentView } | { ok: false; error: string }> {
  try {
    return { ok: true, document: await getDocument(id) };
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return { ok: false, error: `${id} is not available to your role.` };
    }
    if (error instanceof ApiError) return { ok: false, error: `The API refused (${error.status}).` };
    throw error;
  }
}

/** Loads the audit trail of one question for the timeline. */
export async function loadTrail(
  questionId: string,
): Promise<{ ok: true; entries: AuditEntry[] } | { ok: false; error: string }> {
  try {
    return { ok: true, entries: await getTrail(questionId) };
  } catch (error) {
    if (error instanceof ApiError) return { ok: false, error: `Could not load the trail (${error.status}).` };
    throw error;
  }
}

/** Uploads one file. Called once per file by the upload page, so each row gets its own
 *  result; the API's reason (e.g. "blocked for buyer_visible: IBAN at p.2 ¶3") is passed on. */
export async function uploadFile(
  form: FormData,
): Promise<{ ok: true; result: UploadResult } | { ok: false; error: string }> {
  try {
    const result = await uploadDocument(form);
    revalidatePath("/documents");
    return { ok: true, result };
  } catch (error) {
    if (error instanceof ApiError) return { ok: false, error: errorDetail(error.message) };
    throw error;
  }
}

/** Approve (as drafted or with the lawyer's text) or reject a summary_only summary. */
export async function decideSummaryAction(input: SummaryDecisionInput): Promise<ActionResult> {
  try {
    await decideSummary(input);
  } catch (error) {
    if (error instanceof ApiError) return { ok: false, error: errorDetail(error.message) };
    throw error;
  }
  revalidatePath("/documents");
  return { ok: true };
}
