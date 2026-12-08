// Pure helpers for the upload page. Unit-tested in upload.test.ts.
import type { AccessLevel } from "./types";

/** Mirrors ingest/extract.py SUPPORTED. The API checks again; this only saves a round trip. */
export const SUPPORTED = [".pdf", ".docx", ".xlsx", ".md", ".txt"];
export const MAX_BYTES = 20 * 1024 * 1024; // mirrors ingest/upload.py

/** Fails safe: a file nobody picked a level for is shared with nobody. */
export const DEFAULT_LEVEL: AccessLevel = "never_share";

export const LEVELS: { value: AccessLevel; label: string; hint: string }[] = [
  { value: "never_share", label: "Never share", hint: "Seller only. Buyers cannot see it exists." },
  { value: "summary_only", label: "Summary only", hint: "Buyers see a summary, after you approve it." },
  { value: "buyer_visible", label: "Buyer visible", hint: "Buyers can read the full text." },
];

/** Why a file will not be uploaded, or null if it can go. */
export function problemWith(path: string, size: number): string | null {
  const dot = path.lastIndexOf(".");
  const suffix = dot === -1 ? "" : path.slice(dot).toLowerCase();
  if (!SUPPORTED.includes(suffix)) return `Unsupported type${suffix ? ` (${suffix})` : ""}`;
  if (size > MAX_BYTES) return "Larger than 20 MB";
  if (size === 0) return "Empty file";
  return null;
}

/** Hidden files and system clutter inside an uploaded folder (.DS_Store, ~$lock files). */
export function isClutter(path: string): boolean {
  return path.split("/").some((part) => part.startsWith(".") || part.startsWith("~$") || part === "__MACOSX");
}

/** FastAPI errors are {"detail": "..."} or, for validation errors, {"detail": [{msg}]}. */
export function errorDetail(body: string): string {
  try {
    const detail = (JSON.parse(body) as { detail?: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((d) => (d as { msg?: string }).msg ?? "invalid").join("; ");
  } catch {
    // not JSON: fall through
  }
  return body.slice(0, 200) || "Unknown error";
}

export function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}
