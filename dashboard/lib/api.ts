// Server-only calls to the FastAPI backend. The token lives in an httpOnly cookie,
// so browser JavaScript never sees it; the API checks the role on every request.
import "server-only";
import { cookies } from "next/headers";
import type { DashboardView, PendingAnswer, ReleasedAnswer } from "./types";

export const TOKEN_COOKIE = "dealroom_token";
const API_URL = process.env.API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = (await cookies()).get(TOKEN_COOKIE)?.value;
  if (!token) throw new ApiError(401, "not signed in");
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    cache: "no-store", // always live data
    headers: { ...init.headers, Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
  });
  if (!response.ok) throw new ApiError(response.status, await response.text());
  return response.json() as Promise<T>;
}

export const getDashboard = () => call<DashboardView>("/dashboard");
export const getApprovals = () => call<PendingAnswer[]>("/approvals");
// Reading released answers marks newly approved ones as delivered (audited by the API).
export const getAnswers = () => call<ReleasedAnswer[]>("/answers");
export const decide = (questionId: string, approve: boolean) =>
  call<{ status: string }>(`/approvals/${encodeURIComponent(questionId)}`, {
    method: "POST",
    body: JSON.stringify({ approve }),
  });
