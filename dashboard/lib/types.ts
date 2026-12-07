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
}

export interface AuditEntry {
  at: string; // ISO timestamp
  actor: string;
  actor_role: string;
  action: string; // question_received, documents_retrieved, answer_held_for_approval, ...
  document_ids: string[];
  detail: Record<string, unknown>;
}
