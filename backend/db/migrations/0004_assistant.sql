-- 0004_assistant: documentation chunks for retrieval (agentic RAG) and stored AI suggestions.
-- Nothing here is read by the matching pipeline: scoring and linking never depend on these tables.

-- One row per section of a documentation file. Lexical retrieval: weighted full-text search on heading and body,
-- with a trigram index as the fuzzy fallback.
CREATE TABLE doc_chunk (
    chunk_id     bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    path         text NOT NULL,
    position     int  NOT NULL,
    heading      text NOT NULL,
    body         text NOT NULL,
    content_hash text NOT NULL,
    tsv          tsvector GENERATED ALWAYS AS (
                     setweight(to_tsvector('english', heading), 'A') || setweight(to_tsvector('english', body), 'B')) STORED,
    UNIQUE (path, position)
);
CREATE INDEX doc_chunk_tsv ON doc_chunk USING gin (tsv);
CREATE INDEX doc_chunk_body_trgm ON doc_chunk USING gin (body gin_trgm_ops);

-- A suggestion about a pair of records from the reviewer copilot, the chat agent or an offline experiment.
-- Suggestions never change entities: only a human decision in review_decision does.
CREATE TABLE assistant_suggestion (
    suggestion_id    bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    record_a         bigint NOT NULL REFERENCES source_record (record_id),
    record_b         bigint NOT NULL REFERENCES source_record (record_id),
    model_version_id int REFERENCES model_version (model_version_id),
    llm_model        text NOT NULL,
    verdict          text NOT NULL CHECK (verdict IN ('same', 'different', 'unsure')),
    confidence       text NOT NULL CHECK (confidence IN ('low', 'medium', 'high')),
    rationale        text NOT NULL,
    evidence         jsonb NOT NULL DEFAULT '{}',
    origin           text NOT NULL CHECK (origin IN ('copilot', 'agent', 'experiment')),
    saw_model_score  boolean NOT NULL DEFAULT true,
    input_tokens     int,
    output_tokens    int,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (record_a < record_b)
);
CREATE INDEX assistant_suggestion_pair ON assistant_suggestion (record_a, record_b, created_at DESC);
