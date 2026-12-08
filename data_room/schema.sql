-- Data room tables. Idempotent: Docker runs it on first start, python -m data_room.migrate
-- runs it on every deploy (and upgrades databases created before chunking).
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id                text PRIMARY KEY,
    title             text NOT NULL,
    category          text NOT NULL,
    access_level      text NOT NULL
                      CHECK (access_level IN ('buyer_visible', 'summary_only', 'never_share')),
    summary           text,          -- what buyers get for summary_only documents
    body              text NOT NULL  -- full extracted text, for the source preview
);

-- Before chunking there was one vector per document on this table. Vectors now live on chunks.
ALTER TABLE documents DROP COLUMN IF EXISTS body_embedding;
ALTER TABLE documents DROP COLUMN IF EXISTS summary_embedding;

-- Search runs over chunks. A body chunk is a piece of the document text (about 800
-- characters); the summary of a summary_only document is one extra chunk of kind 'summary'.
-- Buyer-facing search only ever matches summary chunks of summary_only documents,
-- so neither the ranking nor the returned text can reveal the body.
CREATE TABLE IF NOT EXISTS chunks (
    document_id     text NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    position        integer NOT NULL,  -- 1, 2, 3 ... in reading order; 0 = the summary
    kind            text NOT NULL CHECK (kind IN ('body', 'summary')),
    page            integer,           -- PDF page or spreadsheet sheet; null if no pages
    paragraph_start integer,           -- null for the summary chunk
    paragraph_end   integer,
    text            text NOT NULL,
    embedding       vector(384) NOT NULL,
    PRIMARY KEY (document_id, position),
    CHECK ((kind = 'summary') = (position = 0))
);

-- Where a document came from. Seeded documents have source 'seed' and no uploader.
ALTER TABLE documents ADD COLUMN IF NOT EXISTS source      text NOT NULL DEFAULT 'seed';
ALTER TABLE documents ADD COLUMN IF NOT EXISTS sha256      text;  -- of the uploaded file
ALTER TABLE documents ADD COLUMN IF NOT EXISTS uploaded_by text;
ALTER TABLE documents ADD COLUMN IF NOT EXISTS uploaded_at timestamptz;
CREATE UNIQUE INDEX IF NOT EXISTS documents_sha256 ON documents (sha256);

-- Uploaded documents are numbered DR-101, DR-102 ...; DR-001 to DR-040 are the seed.
-- Keeping the DR- prefix matters: redaction and highlighting skip "DR-<digits>" as ids.
CREATE SEQUENCE IF NOT EXISTS document_seq START 101;

-- summary_only documents: buyers see only a summary, and only once a lawyer approved it.
-- One review per document; a new request (e.g. after an access level change) replaces it.
CREATE TABLE IF NOT EXISTS summary_reviews (
    document_id  text PRIMARY KEY REFERENCES documents(id) ON DELETE CASCADE,
    draft        text NOT NULL,  -- model draft, or '' when no allowed model is configured
    drafted_by   text NOT NULL,  -- model name, or 'none'
    note         text,           -- why there is no draft, if there is none
    status       text NOT NULL CHECK (status IN ('pending', 'approved', 'rejected')),
    decided_by   text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    decided_at   timestamptz
);
