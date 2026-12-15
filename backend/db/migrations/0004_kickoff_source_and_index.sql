-- 0004_kickoff_source_and_index: fifth source (TELEHEALTH), extra field column/index,
-- and explicit review-queue flagging for high-score ambiguous bridge pairs.
--
-- Additive and non-destructive: existing source_record rows and earlier migrations stay untouched.

INSERT INTO source_system (source_system_id, code, description) VALUES
    (5, 'TELEHEALTH', 'Telehealth portal: tab-delimited, DD.MM.YYYY, includes ABHA external health ID')
ON CONFLICT (source_system_id) DO NOTHING;

-- Kickoff data-layer change 1: extra field extracted from TELEHEALTH (and optional API payloads)
ALTER TABLE source_record
    ADD COLUMN IF NOT EXISTS external_health_id text
    CHECK (external_health_id ~ '^[0-9]{14}$');

CREATE INDEX IF NOT EXISTS source_record_external_health_id
    ON source_record (external_health_id)
    WHERE external_health_id IS NOT NULL;

-- Kickoff data-layer change 2: explicit flag + reason so bridged high-score pairs stay in the review queue
ALTER TABLE candidate_pair
    ADD COLUMN IF NOT EXISTS needs_review boolean NOT NULL DEFAULT false,
    ADD COLUMN IF NOT EXISTS review_reason text;

CREATE INDEX IF NOT EXISTS candidate_pair_needs_review
    ON candidate_pair (score)
    WHERE needs_review;
