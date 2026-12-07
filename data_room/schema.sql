-- Data room tables. Run once by Postgres on first start (docker-entrypoint-initdb.d).
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
    id                text PRIMARY KEY,
    title             text NOT NULL,
    category          text NOT NULL,
    access_level      text NOT NULL
                      CHECK (access_level IN ('buyer_visible', 'summary_only', 'never_share')),
    summary           text,
    body              text NOT NULL,
    -- One embedding of the full text, one of the summary. Buyer-facing search ranks
    -- summary_only documents by their summary, so the ranking cannot reveal the body.
    body_embedding    vector(384) NOT NULL,
    summary_embedding vector(384),
    CHECK (access_level <> 'summary_only' OR (summary IS NOT NULL AND summary_embedding IS NOT NULL))
);
