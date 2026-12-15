"""Multi-pass blocking: cheap indexed SQL passes that propose candidate pairs.

A pair of records is only scored if at least one pass proposes it. Each pass trades recall for
precision differently, so the union is far better than any single key:

  B1 phonetic family name + birth year       survives given-name typos, nicknames, swapped dates
  B2 phonetic given name + exact birth date  survives surname changes (marriage) and surname typos
  B3 exact phone number                      survives name and date errors; shared by households
  B4 member-number tail + (family or year)   links HOSP and CLINIC records through the policy tail
  B5 trigram name similarity, year +-1       rescue for records no other pass reached
  B6 phonetic given + family name            names agree but the birth date is typo'd, swapped or missing
  B7 exact birth date + same initial         both names garbled (maiden name, initial, heavy typos)
  B8 swapped given/family name               "ROY, CHANDRAN" vs "CHANDRAN ROY" with a compatible birth date
  B9 exact external health ID (ABHA)         the fifth source carries one; exact and nearly unique
  B10 exact birth date + loose name match    both names garbled, nothing phonetic in common (noisy data)
  B11 same postal code + similar name        name and birth date both wrong; the address still agrees (noisy data)

`passes` on candidate_pair is a bit mask of the passes that proposed the pair.
"""
from __future__ import annotations

import time

import psycopg

PASS_BITS = {"B1": 1, "B2": 2, "B3": 4, "B4": 8, "B5": 16, "B6": 32, "B7": 64, "B8": 128, "B9": 256, "B10": 512, "B11": 1024}

# Passes B10 and B11 exist for noisy data, where every exact key (name sound, birth date, phone, member number) can fail on the
# same pair. Each pairs an exact value that is rarely corrupted at the same time (date of birth, postal code) with a loose
# name test, so a typo in the name no longer hides the pair. B11 skips postal codes shared by many records (large areas
# would produce too many pairs to be useful).
DOB_NAME_SIM = 0.3
POSTAL_NAME_SIM = 0.4
MAX_POSTAL_GROUP = 300

_PART = "(%(p)s::text IS NULL OR (a.partition = %(p)s AND b.partition = %(p)s))"
_UPSERT = ("ON CONFLICT (record_a, record_b) DO UPDATE "
           "SET passes = candidate_pair.passes | EXCLUDED.passes")

PASS_SQL = {
    "B1": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B1']}
        FROM source_record a
        JOIN source_record b ON a.family_dm = b.family_dm AND a.birth_year = b.birth_year
                            AND a.record_id < b.record_id
        WHERE {_PART} {_UPSERT}""",
    "B2": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B2']}
        FROM source_record a
        JOIN source_record b ON a.given_dm = b.given_dm AND a.dob = b.dob AND a.record_id < b.record_id
        WHERE {_PART} {_UPSERT}""",
    "B3": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B3']}
        FROM source_record a
        JOIN source_record b ON a.phone10 = b.phone10 AND a.record_id < b.record_id
        WHERE {_PART} {_UPSERT}""",
    "B4": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B4']}
        FROM source_record a
        JOIN source_record b ON a.member_suffix4 = b.member_suffix4 AND a.record_id < b.record_id
                            AND (a.family_dm = b.family_dm OR a.birth_year = b.birth_year)
        WHERE {_PART} {_UPSERT}""",
    "B6": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B6']}
        FROM source_record a
        JOIN source_record b ON a.family_dm = b.family_dm AND a.given_dm = b.given_dm AND a.record_id < b.record_id
                            AND (a.dob IS NULL OR b.dob IS NULL OR a.birth_md = b.birth_md
                                 OR abs(a.birth_year - b.birth_year) <= 1)
        WHERE {_PART} {_UPSERT}""",
    "B7": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B7']}
        FROM source_record a
        JOIN source_record b ON a.dob = b.dob AND a.record_id < b.record_id
                            AND (a.given_initial = b.given_initial OR a.family_initial = b.family_initial)
        WHERE {_PART} {_UPSERT}""",
    "B8": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B8']}
        FROM source_record a
        JOIN source_record b ON a.family_dm = b.given_dm AND a.given_dm = b.family_dm AND a.record_id < b.record_id
                            AND a.family_dm <> a.given_dm
                            AND (a.dob IS NULL OR b.dob IS NULL OR a.birth_md = b.birth_md
                                 OR a.birth_year = b.birth_year)
        WHERE {_PART} {_UPSERT}""",
    "B9": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B9']}
        FROM source_record a
        JOIN source_record b ON a.external_health_id = b.external_health_id AND a.record_id < b.record_id
        WHERE a.external_health_id IS NOT NULL AND {_PART} {_UPSERT}""",
    "B10": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B10']}
        FROM source_record a
        JOIN source_record b ON a.dob = b.dob AND a.record_id < b.record_id
                            AND similarity(a.name_key, b.name_key) > {DOB_NAME_SIM}
        WHERE {_PART} {_UPSERT}""",
    "B11": f"""
        INSERT INTO candidate_pair (record_a, record_b, passes)
        SELECT a.record_id, b.record_id, {PASS_BITS['B11']}
        FROM source_record a
        JOIN source_record b ON a.postal = b.postal AND a.record_id < b.record_id
                            AND similarity(a.name_key, b.name_key) > {POSTAL_NAME_SIM}
        WHERE a.postal IN (SELECT postal FROM source_record WHERE postal IS NOT NULL
                           GROUP BY postal HAVING count(*) <= {MAX_POSTAL_GROUP})
          AND {_PART} {_UPSERT}""",
}

TRIGRAM_SQL = f"""
    INSERT INTO candidate_pair (record_a, record_b, passes)
    SELECT lo, hi, {PASS_BITS['B5']} FROM (
    SELECT DISTINCT LEAST(a.record_id, c.record_id) AS lo, GREATEST(a.record_id, c.record_id) AS hi
    FROM source_record a
    CROSS JOIN LATERAL (
        SELECT b.record_id
        FROM source_record b
        WHERE b.name_key %% a.name_key
          AND b.record_id <> a.record_id
          AND (%(p)s::text IS NULL OR b.partition = %(p)s)
          AND (a.birth_year IS NULL OR b.birth_year IS NULL OR abs(a.birth_year - b.birth_year) <= 1)
        ORDER BY similarity(b.name_key, a.name_key) DESC
        LIMIT %(k)s
    ) c
    WHERE a.name_key IS NOT NULL
      AND (%(p)s::text IS NULL OR a.partition = %(p)s)
      AND NOT EXISTS (SELECT 1 FROM candidate_pair x WHERE x.record_a = a.record_id)
      AND NOT EXISTS (SELECT 1 FROM candidate_pair y WHERE y.record_b = a.record_id)
    ) s
    {_UPSERT}"""


def clear_candidates(conn: psycopg.Connection, partition: str | None) -> int:
    if partition is None:
        return conn.execute("DELETE FROM candidate_pair").rowcount
    return conn.execute(
        "DELETE FROM candidate_pair p USING source_record a "
        "WHERE a.record_id = p.record_a AND a.partition = %s", (partition,)).rowcount


def generate_candidates(
    conn: psycopg.Connection,
    partition: str | None = None,
    *,
    passes: tuple[str, ...] = ("B1", "B2", "B3", "B4", "B6", "B7", "B8", "B9", "B10", "B11", "B5"),
    trigram_similarity: float = 0.5,
    trigram_k: int = 20,
    log=print,
) -> dict:
    """(Re)build candidate_pair for one partition, or for everything when partition is None."""
    stats: dict = {"partition": partition, "passes": {}}
    with conn.transaction():
        conn.execute("ANALYZE source_record")
        cleared = clear_candidates(conn, partition)
        if cleared:
            log(f"cleared {cleared} old candidate pairs")
        for name in passes:
            if name == "B5":
                continue
            t0 = time.time()
            n = conn.execute(PASS_SQL[name], {"p": partition}).rowcount
            stats["passes"][name] = {"pairs": n, "seconds": round(time.time() - t0, 2)}
            log(f"{name}: {n} pairs in {time.time() - t0:.1f}s")
        if "B5" in passes:
            t0 = time.time()
            conn.execute("SELECT set_config('pg_trgm.similarity_threshold', %s, true)", (str(trigram_similarity),))
            n = conn.execute(TRIGRAM_SQL, {"p": partition, "k": trigram_k}).rowcount
            stats["passes"]["B5"] = {"pairs": n, "seconds": round(time.time() - t0, 2)}
            log(f"B5: {n} pairs in {time.time() - t0:.1f}s")
        total = conn.execute(
            "SELECT count(*) FROM candidate_pair p JOIN source_record a ON a.record_id = p.record_a "
            "WHERE %(p)s::text IS NULL OR a.partition = %(p)s", {"p": partition}).fetchone()[0]
        n_records = conn.execute(
            "SELECT count(*) FROM source_record WHERE %(p)s::text IS NULL OR partition = %(p)s",
            {"p": partition}).fetchone()[0]
    stats["candidate_pairs"] = total
    stats["records"] = n_records
    stats["reduction_ratio"] = 1 - total / (n_records * (n_records - 1) / 2) if n_records > 1 else None
    return stats
