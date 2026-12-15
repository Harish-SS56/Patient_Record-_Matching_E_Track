-- 0006_address_blocking: an index for blocking pass B11 (same postal code and a similar name).
-- Postal codes were not used by any earlier pass, yet on noisy data they agree on about half of the true pairs the other
-- passes miss (docs/evaluation/blocking_passes.md). Additive: nothing existing changes.
CREATE INDEX IF NOT EXISTS source_record_postal ON source_record (postal) WHERE postal IS NOT NULL;
