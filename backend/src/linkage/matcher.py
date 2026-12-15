"""Online matching: take one record, find likely matches among the stored records.

The candidate query is the same blocking logic as the batch passes (same indexes, same keys), written
for a single probe record. Candidates are then scored by the same model and features as batch runs,
so an online answer and a batch answer for the same record agree.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import psycopg

from . import features as F
from .blocking import DOB_NAME_SIM, PASS_BITS, POSTAL_NAME_SIM
from .ingest import source_ids
from .model import PairModel
from .normalize import NormalisedRecord
from .reasons import top_reasons

PER_PASS_LIMIT = 300

CANDIDATE_SQL = """
WITH q AS (SELECT NULLIF(dmetaphone(%(family)s::text), '') AS fdm, NULLIF(dmetaphone(%(given_canon)s::text), '') AS gdm)
SELECT record_id, bit_or(bit)::int AS passes FROM (
    (SELECT r.record_id, {B1} AS bit FROM source_record r, q
      WHERE r.family_dm = q.fdm AND r.birth_year = %(by)s::smallint LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B2} FROM source_record r, q
      WHERE r.given_dm = q.gdm AND r.dob = %(dob)s::date LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B3} FROM source_record r WHERE r.phone10 = %(phone)s::text LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B4} FROM source_record r, q
      WHERE r.member_suffix4 = %(ms4)s::text AND (r.family_dm = q.fdm OR r.birth_year = %(by)s::smallint) LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B6} FROM source_record r, q
      WHERE r.family_dm = q.fdm AND r.given_dm = q.gdm
        AND (%(dob)s::date IS NULL OR r.dob IS NULL OR r.birth_md = %(md)s::text
             OR abs(r.birth_year - %(by)s::smallint) <= 1) LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B7} FROM source_record r
      WHERE r.dob = %(dob)s::date AND (r.given_initial = %(gi)s::char(1) OR r.family_initial = %(fi)s::char(1)) LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B8} FROM source_record r, q
      WHERE r.family_dm = q.gdm AND r.given_dm = q.fdm AND q.fdm <> q.gdm
        AND (%(dob)s::date IS NULL OR r.dob IS NULL OR r.birth_md = %(md)s::text
             OR r.birth_year = %(by)s::smallint) LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B9} FROM source_record r WHERE r.external_health_id = %(ehid)s::text LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B10} FROM source_record r
      WHERE r.dob = %(dob)s::date AND similarity(r.name_key, %(nk)s::text) > {dob_sim} LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B11} FROM source_record r
      WHERE r.postal = %(postal)s::text AND similarity(r.name_key, %(nk)s::text) > {postal_sim} LIMIT {lim})
    UNION ALL
    (SELECT r.record_id, {B5} FROM source_record r
      WHERE r.name_key %% %(nk)s::text AND (%(by)s::smallint IS NULL OR r.birth_year IS NULL
            OR abs(r.birth_year - %(by)s::smallint) <= 1) LIMIT {lim})
) c
WHERE record_id <> %(exclude)s
GROUP BY record_id
""".format(lim=PER_PASS_LIMIT, dob_sim=DOB_NAME_SIM, postal_sim=POSTAL_NAME_SIM, **PASS_BITS)


@dataclass
class Candidate:
    record_id: int
    score: float
    passes: int
    entity_id: int | None = None
    reasons: list[dict] = field(default_factory=list)
    raw: float | None = None      # uncalibrated score; only used to order pairs whose calibrated scores are equal


def _params(rec: NormalisedRecord, exclude: int) -> dict:
    md = f"{rec.dob.month:02d}{rec.dob.day:02d}" if rec.dob else None
    return {
        "family": rec.family, "given_canon": rec.given_canon, "by": rec.dob.year if rec.dob else None,
        "dob": rec.dob, "phone": rec.phone10,
        "ms4": rec.member_suffix[-4:] if rec.member_suffix and len(rec.member_suffix) >= 4 else None,
        "md": md, "gi": rec.given[:1] if rec.given else None, "fi": rec.family[:1] if rec.family else None,
        "nk": " ".join(x for x in (rec.given, rec.family) if x) or None,
        "ehid": rec.external_health_id, "postal": rec.postal,
        "exclude": exclude,
    }


def find_candidates(conn: psycopg.Connection, rec: NormalisedRecord, *, exclude: int = -1,
                    trigram_similarity: float = 0.5) -> dict[int, int]:
    """record_id -> bit mask of the blocking passes that proposed it."""
    conn.execute("SELECT set_config('pg_trgm.similarity_threshold', %s, true)", (str(trigram_similarity),))
    rows = conn.execute(CANDIDATE_SQL, _params(rec, exclude)).fetchall()
    return {rid: passes for rid, passes in rows}


def probe_row(conn: psycopg.Connection, rec: NormalisedRecord, probe_id: int = -1) -> tuple:
    """A source_record-shaped row for a record that is not stored (so features can be computed)."""
    fdm, gdm = conn.execute("SELECT NULLIF(dmetaphone(%s::text), ''), NULLIF(dmetaphone(%s::text), '')",
                            (rec.family, rec.given_canon)).fetchone()
    sid = source_ids(conn).get(rec.source, 9)
    return (probe_id, sid, rec.given, rec.given_canon, rec.family, rec.middle_initial, rec.dob, rec.sex, rec.phone10,
            rec.street, rec.city, rec.state, rec.postal, rec.member_prefix, rec.member_suffix, rec.record_date, fdm, gdm)


def entity_of(conn: psycopg.Connection, record_ids: list[int]) -> dict[int, int]:
    if not record_ids:
        return {}
    rows = conn.execute("SELECT record_id, entity_id FROM record_entity_link WHERE is_current AND record_id = ANY(%s)",
                        (record_ids,)).fetchall()
    return dict(rows)


def score_probe(conn: psycopg.Connection, model: PairModel, rec: NormalisedRecord, *, exclude: int = -1,
                with_reasons: int = 0) -> list[Candidate]:
    """Score `rec` against every candidate, best first. `with_reasons` explains the top-k matches."""
    cands = find_candidates(conn, rec, exclude=exclude)
    if not cands:
        return []
    ids = sorted(cands)
    # one record table holding the probe (id -1) and its candidates, so pair_features can index both sides
    combined = F.Records([probe_row(conn, rec)] + F.fetch_rows(conn, ids=ids))
    X = F.pair_features(combined, [-1] * len(ids), ids, model.stats)
    raw = model.raw(X)
    scores = model.calibrate(raw)
    ent = entity_of(conn, ids)
    out = [Candidate(rid, float(s), cands[rid], ent.get(rid), raw=float(r)) for rid, s, r in zip(ids, scores, raw)]
    out.sort(key=lambda c: (-c.score, -(c.raw or 0.0)))
    if with_reasons:
        pos = {rid: k for k, rid in enumerate(ids)}
        top = out[:with_reasons]
        rows = [pos[c.record_id] for c in top]
        contrib = model.contributions(X[rows])
        for c, xr, cr in zip(top, X[rows], contrib):
            c.reasons = top_reasons(model.feature_names, xr, cr)
    return out


def group_by_entity(cands: list[Candidate]) -> list[dict]:
    """Best score per entity (records without an entity are their own group)."""
    groups: dict[object, list[Candidate]] = defaultdict(list)
    for c in cands:
        groups[c.entity_id if c.entity_id is not None else ("record", c.record_id)].append(c)
    out = []
    for key, members in groups.items():
        members.sort(key=lambda c: -c.score)
        out.append({"entity_id": key if isinstance(key, int) else None, "best_score": members[0].score,
                    "records": members})
    out.sort(key=lambda g: -g["best_score"])
    return out


def is_sparse(rec: NormalisedRecord) -> bool:
    """True when the record carries no strong identifier: no date of birth, phone, member number, external health id or street
    address. A name (even a rare one) plus a sex or a city cannot show that two records are the same person: the model is
    trained on pairs that mostly carry more, and on such a probe a swapped-name pair of a common name scored 0.92."""
    return not (rec.dob or rec.phone10 or (rec.member_suffix and len(rec.member_suffix) >= 4) or rec.external_health_id
                or rec.street)


LIMITED_EVIDENCE = ("Too little to confirm a match: add a date of birth, phone, member number or street address. "
                    "A record with only a name can be shortlisted but never linked automatically.")


def decide(score: float, thresholds: dict, *, sparse: bool = False) -> str:
    """match: confident; review: a human should look; no_match: unlikely.

    A probe with no strong identifier (see is_sparse) is never `match`: the best it can be is `review`."""
    if score >= thresholds.get("t_review_high", thresholds["t_link"]):
        return "review" if sparse else "match"
    if score >= thresholds.get("t_review_low", thresholds["t_link"]):
        return "review"
    return "no_match"


__all__ = ["Candidate", "find_candidates", "score_probe", "group_by_entity", "decide", "is_sparse", "LIMITED_EVIDENCE"]
