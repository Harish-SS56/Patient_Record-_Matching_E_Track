-- 0007_raw_pair_score: keep the model's uncalibrated score next to the calibrated one.
-- The calibrated score is a step function (isotonic regression), so many pairs share exactly the same value (for example
-- 0.488) and the review queue could not tell which of them is the more uncertain. The raw score is strictly ordered and is
-- used only to break those ties. Nullable: rows written before this migration keep NULL until `python -m linkage cluster`
-- is run again (the queue sorts them after pairs that have one).
ALTER TABLE candidate_pair ADD COLUMN IF NOT EXISTS raw_score real;
