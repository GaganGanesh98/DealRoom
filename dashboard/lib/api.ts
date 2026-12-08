// Server-only calls to the FastAPI backend. The token lives in an httpOnly cookie,
// so browser JavaScript never sees it; the API checks the role on every request.
import "server-only";
import { cache } from "react";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { checkToken, displayClaims } from "./token";
import type {
  AccessLevel, AuditEntry, DashboardView, DocumentView, DriveFile, PendingAnswer, ReleasedAnswer,
  SummaryReview, UploadResult,
} from "./types";

export const TOKEN_COOKIE = "dealroom_token";
const API_URL = process.env.API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const stored = (await cookies()).get(TOKEN_COOKIE)?.value;
  if (!stored) redirect("/login");
  // A cookie set before tokens were checked, or one that has expired, is cleared
  // instead of being sent: a non-ASCII value would crash fetch.
  const checked = checkToken(stored);
  if (!checked.ok) redirect(`/signed-out?reason=${checked.reason === "expired" ? "expired" : "malformed"}`);
  const token = checked.token;
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    cache: "no-store", // always live data
    headers: {
      ...init.headers,
      Authorization: `Bearer ${token}`,
      // JSON bodies are strings; a FormData body (file upload) sets its own multipart type.
      ...(typeof init.body === "string" ? { "Content-Type": "application/json" } : {}),
    },
  });
  if (response.status === 401) redirect("/signed-out"); // rejected by the API, e.g. new API_SECRET
  if (!response.ok) throw new ApiError(response.status, await response.text());
  return response.json() as Promise<T>;
}

// cache(): the layout and the page both need the view; within one request it is fetched once.
export const getDashboard = cache(() => call<DashboardView>("/dashboard"));
export const getApprovals = () => call<PendingAnswer[]>("/approvals");
// Reading released answers marks newly approved ones as delivered (audited by the API).
export const getAnswers = () => call<ReleasedAnswer[]>("/answers");
// The API applies the data-room access rule for the caller's role.
export const getDocument = (id: string) => call<DocumentView>(`/documents/${encodeURIComponent(id)}`);

// Seller side only: the API refuses buyers (permission audit:read).
export const getTrail = (questionId: string) =>
  call<AuditEntry[]>(`/questions/${encodeURIComponent(questionId)}/trail`);

/** Who is signed in, for display. Undefined when there is no usable token. */
export async function currentUser() {
  const stored = (await cookies()).get(TOKEN_COOKIE)?.value;
  const checked = stored ? checkToken(stored) : undefined;
  return checked?.ok ? displayClaims(checked.token) : undefined;
}

export type DecisionInput = {
  questionId: string;
  approve: boolean;
  editedAnswer?: string; // sent only when the approver changed the draft
  reason?: string; // why, kept in the audit log
};

export const decide = ({ questionId, approve, editedAnswer, reason }: DecisionInput) =>
  call<{ status: string }>(`/approvals/${encodeURIComponent(questionId)}`, {
    method: "POST",
    body: JSON.stringify({ approve, edited_answer: editedAnswer ?? null, reason: reason ?? null }),
  });

// Seller lawyer only (documents:upload, summaries:review). The form carries file,
// access_level and, for a file inside an uploaded folder, its path.
export const uploadDocument = (form: FormData) =>
  call<UploadResult>("/documents", { method: "POST", body: form });

export const getSummaryReviews = () => call<SummaryReview[]>("/summaries");

export type SummaryDecisionInput = { documentId: string; approve: boolean; summary?: string; reason?: string };

export const decideSummary = ({ documentId, approve, summary, reason }: SummaryDecisionInput) =>
  call<{ status: string }>(`/summaries/${encodeURIComponent(documentId)}`, {
    method: "POST",
    body: JSON.stringify({ approve, summary: summary ?? null, reason: reason ?? null }),
  });

// Google Drive import (api/drive.py). The session id comes back from Google's sign-in
// in the URL; on its own it is useless, because the API also checks the caller's token.
export const driveConfigured = () =>
  call<{ configured: boolean }>("/integrations/google/status").then((r) => r.configured);
export const driveConsentUrl = () => call<{ url: string }>("/integrations/google/start").then((r) => r.url);

export const driveFiles = (session: string, folder: string, recursive: boolean) =>
  call<DriveFile[]>(`/integrations/google/files?${new URLSearchParams({ session, folder, recursive: String(recursive) })}`);

export const driveImport = (input: { session: string; fileId: string; accessLevel: AccessLevel; path: string }) =>
  call<UploadResult>("/integrations/google/import", {
    method: "POST",
    body: JSON.stringify({ session: input.session, file_id: input.fileId, access_level: input.accessLevel, path: input.path }),
  });

/** Demo mode: the role switcher and "Try as" buttons. The API must have DEMO_MODE=true too. */
export const demoEnabled = () => process.env.DEMO_MODE === "true";

/** A short-lived token for a role, from POST /demo/token. Needs no token itself. */
export async function demoToken(role: string): Promise<string> {
  const response = await fetch(`${API_URL}/demo/token`, {
    method: "POST",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ role }),
  });
  if (!response.ok) throw new ApiError(response.status, await response.text());
  return ((await response.json()) as { token: string }).token;
}
