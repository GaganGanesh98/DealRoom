-- Q&A workflow: questions, answers awaiting approval, and an append-only audit log.
-- Idempotent: safe to run on every start (python -m workflow.migrate).

CREATE SEQUENCE IF NOT EXISTS question_seq;

CREATE TABLE IF NOT EXISTS questions (
    id          text PRIMARY KEY,               -- e.g. Q-20261207-0001
    question    text NOT NULL,
    asked_by    text NOT NULL,                  -- who sent it, e.g. buyer_agent
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS answers (
    question_id      text PRIMARY KEY REFERENCES questions(id),
    draft            text NOT NULL,             -- after redaction
    final_answer     text,                      -- set when approved (may be edited)
    citations        text[] NOT NULL,
    reasons          text[] NOT NULL,
    approvals_needed text[] NOT NULL,           -- roles still to approve
    status           text NOT NULL CHECK (status IN ('pending', 'approved', 'rejected', 'sent')),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_log (
    id           bigserial PRIMARY KEY,
    at           timestamptz NOT NULL DEFAULT now(),
    actor        text NOT NULL,                 -- user or agent name
    actor_role   text NOT NULL,
    action       text NOT NULL,                 -- question_received, documents_retrieved, ...
    question_id  text,
    document_ids text[] NOT NULL DEFAULT '{}',
    detail       jsonb NOT NULL DEFAULT '{}',
    trace_id     text                           -- Langfuse trace id; null when tracing is off
);

-- Append-only: any UPDATE or DELETE on the audit log fails, whoever runs it.
CREATE OR REPLACE FUNCTION audit_log_is_append_only() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only';
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS audit_log_no_change ON audit_log;
CREATE TRIGGER audit_log_no_change
    BEFORE UPDATE OR DELETE OR TRUNCATE ON audit_log
    FOR EACH STATEMENT EXECUTE FUNCTION audit_log_is_append_only();
