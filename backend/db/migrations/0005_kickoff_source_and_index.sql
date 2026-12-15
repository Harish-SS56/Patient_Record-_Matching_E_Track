-- 0005_kickoff_source_and_index: fifth source (TELEHEALTH), extra field column/index,
-- and explicit review-queue flagging for high-score ambiguous bridge pairs.
--
-- Additive and non-destructive: existing source_record rows and earlier migrations stay untouched.

-- Keyed by code, not by a fixed id: `onboard-source` may already have registered another source at id 5.
-- Ids below 9 are for sources; 9 and up are reserved (the API source).
INSERT INTO source_system (source_system_id, code, description)
SELECT coalesce(max(source_system_id) FILTER (WHERE source_system_id < 9), 4) + 1, 'TELEHEALTH',
       'Telehealth portal: tab-delimited, DD.MM.YYYY, includes ABHA external health ID'
FROM source_system
WHERE NOT EXISTS (SELECT 1 FROM source_system WHERE code = 'TELEHEALTH');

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
