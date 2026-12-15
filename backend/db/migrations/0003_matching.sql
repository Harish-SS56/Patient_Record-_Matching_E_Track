-- 0003_matching: models, entities, links, candidate pairs and human review.
--
-- Entities are derived: they can be rebuilt from source_record + a model version. A record is
-- linked to at most one entity at a time (partial unique index); older links stay as history.

CREATE TABLE model_version (
    model_version_id int GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name             text NOT NULL UNIQUE,
    algorithm        text NOT NULL,
    artifact_path    text NOT NULL,
    feature_names    jsonb NOT NULL,
    thresholds       jsonb NOT NULL,          -- {"t_link": .., "t_review_low": ..}
    metrics          jsonb NOT NULL DEFAULT '{}'::jsonb,
    trained_on       text NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    is_active        boolean NOT NULL DEFAULT false
);
CREATE UNIQUE INDEX model_version_one_active ON model_version ((true)) WHERE is_active;

CREATE TABLE entity (
    entity_id        bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at       timestamptz NOT NULL DEFAULT now(),
    created_by_model int REFERENCES model_version (model_version_id),
    merged_into      bigint REFERENCES entity (entity_id),
    CHECK (merged_into IS NULL OR merged_into <> entity_id)
);

CREATE TABLE record_entity_link (
    link_id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    record_id        bigint NOT NULL REFERENCES source_record (record_id),
    entity_id        bigint NOT NULL REFERENCES entity (entity_id),
    link_score       real CHECK (link_score BETWEEN 0 AND 1),
    link_kind        text NOT NULL CHECK (link_kind IN ('batch', 'incremental', 'human')),
    model_version_id int REFERENCES model_version (model_version_id),
    is_current       boolean NOT NULL DEFAULT true,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX record_entity_link_current ON record_entity_link (record_id) WHERE is_current;
CREATE INDEX record_entity_link_entity ON record_entity_link (entity_id) WHERE is_current;

-- Audit trail of every change of a record's entity (batch run, incremental link, human decision).
CREATE TABLE link_history (
    history_id       bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    record_id        bigint NOT NULL REFERENCES source_record (record_id),
    from_entity_id   bigint REFERENCES entity (entity_id),
    to_entity_id     bigint NOT NULL REFERENCES entity (entity_id),
    reason           text NOT NULL,
    model_version_id int REFERENCES model_version (model_version_id),
    created_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE candidate_pair (
    record_a         bigint NOT NULL REFERENCES source_record (record_id),
    record_b         bigint NOT NULL REFERENCES source_record (record_id),
    passes           smallint NOT NULL CHECK (passes > 0),   -- bit mask of blocking passes B1..B5
    score            real CHECK (score BETWEEN 0 AND 1),
    model_version_id int REFERENCES model_version (model_version_id),
    reasons          jsonb,
    created_at       timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (record_a, record_b),
    CHECK (record_a < record_b)
);
CREATE INDEX candidate_pair_b ON candidate_pair (record_b);
CREATE INDEX candidate_pair_score ON candidate_pair (score) WHERE score IS NOT NULL;

CREATE TABLE review_decision (
    decision_id      bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    record_a         bigint NOT NULL REFERENCES source_record (record_id),
    record_b         bigint NOT NULL REFERENCES source_record (record_id),
    verdict          text NOT NULL CHECK (verdict IN ('same', 'different', 'unsure')),
    reviewer         text NOT NULL CHECK (reviewer <> ''),
    note             text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (record_a < record_b)
);
CREATE INDEX review_decision_pair ON review_decision (record_a, record_b, created_at DESC);
