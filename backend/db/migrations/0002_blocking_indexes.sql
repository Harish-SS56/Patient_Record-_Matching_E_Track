-- 0002_blocking_indexes: one index per blocking pass, chosen from the query plans in
-- docs/data-model/query_plans.md (generate it with `python -m linkage explain`).
-- Each pass joins source_record to itself on the leading columns of its index.

-- B1: phonetic family name + birth year
CREATE INDEX source_record_b1 ON source_record (family_dm, birth_year);
-- B2: phonetic given name + exact date of birth
CREATE INDEX source_record_b2 ON source_record (given_dm, dob) WHERE dob IS NOT NULL;
-- B3: exact phone number
CREATE INDEX source_record_b3 ON source_record (phone10) WHERE phone10 IS NOT NULL;
-- B4: last four characters of the member number (HOSP and CLINIC keep them)
CREATE INDEX source_record_b4 ON source_record (member_suffix4) WHERE member_suffix4 IS NOT NULL;
-- B6: phonetic given + family name when the birth date is unreliable (typo'd year, day/month swap, missing)
CREATE INDEX source_record_b6 ON source_record (family_dm, given_dm);
-- B7: exact birth date + same first letter of the given or family name
CREATE INDEX source_record_b7 ON source_record (dob, given_initial) WHERE dob IS NOT NULL;
-- B8: swapped given and family names uses the same (family_dm, given_dm) index as B6.
-- B5: trigram similarity on "given family", used for records the first four passes did not reach
CREATE INDEX source_record_name_trgm ON source_record USING gin (name_key gin_trgm_ops);

CREATE INDEX source_record_partition ON source_record (partition) WHERE partition IS NOT NULL;
CREATE INDEX source_record_source ON source_record (source_system_id);
