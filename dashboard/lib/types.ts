// Shapes returned by the FastAPI backend (api/dashboard.py and api/main.py).

export type Status = "open" | "in_review" | "answered";

export interface QuestionRow {
  question_id: string;
  question: string;
  status: Status;
  age_hours: number;
  overdue: boolean;
  waiting_for: string[]; // seller side only
  reasons: string[]; // seller side only
}

export interface DashboardView {
  side: "buyer" | "seller";
  sla_hours: number;
  counts: Record<"open" | "in_review" | "answered" | "overdue", number>;
  questions: QuestionRow[];
}

export interface PendingAnswer {
  question_id: string;
  question: string;
  draft: string;
  citations: string[];
  reasons: string[];
}

export interface ReleasedAnswer {
  question_id: string;
  question: string;
  answer: string;
  citations: string[];
}

export interface DocumentView {
  id: string;
  title: string;
  category: string;
  access_level: "buyer_visible" | "summary_only" | "never_share";
  content_kind: "full_text" | "summary"; // buyers get only the summary of summary_only documents
  content: string;
  passages: Passage[]; // the chunks a citation like "DR-012#2" can point at
}

export interface Passage {
  id: string; // "DR-012#2", or "DR-009#summary"
  location: string; // "p.3 ¶2-4"
  content: string;
}

export interface AuditEntry {
  at: string; // ISO timestamp
  actor: string;
  actor_role: string;
  action: string; // question_received, documents_retrieved, answer_held_for_approval, ...
  document_ids: string[];
  detail: Record<string, unknown>;
}

export type AccessLevel = "buyer_visible" | "summary_only" | "never_share";

/** POST /documents (api/uploads.py). */
export interface UploadResult {
  document_id: string;
  title: string;
  access_level: AccessLevel;
  chunks: number;
  visible_to_buyers: boolean; // false for never_share, and for summary_only until approved
}

/** GET /summaries: a summary_only document waiting for the lawyer. */
export interface SummaryReview {
  document_id: string;
  title: string;
  draft: string; // "" when no model was allowed to draft it
  drafted_by: string; // model name, or "none"
  note: string | null; // why there is no draft
  created_at: string;
}

/** GET /integrations/google/files (api/drive.py). */
export interface DriveFile {
  id: string;
  name: string; // Google Docs/Sheets carry the .docx/.xlsx they are exported as
  path: string; // place inside the listed folder ("Finance/Q3.pdf") when listed recursively
  size: number | null;
  is_folder: boolean;
}
