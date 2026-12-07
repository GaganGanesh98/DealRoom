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
