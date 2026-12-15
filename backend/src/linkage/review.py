"""The review queue: candidate pairs a person should look at and nobody has decided yet.

Two kinds of pair are queued: pairs whose score is inside the review band, and pairs the incremental linker flagged
(`needs_review`) because it had to choose between two entities or attach a record next to a second strong candidate, even
when the score is above the band. Flagged pairs come first and carry their reason.
"""
from __future__ import annotations

import psycopg

_WHERE = ("((p.needs_review AND (%(mv)s::int IS NULL OR p.model_version_id IS NULL OR p.model_version_id = %(mv)s)) "
          "OR (p.model_version_id = %(mv)s AND p.score >= %(low)s AND p.score < %(high)s)) "
          "AND NOT EXISTS (SELECT 1 FROM review_decision d WHERE d.record_a = p.record_a AND d.record_b = p.record_b)")

# The calibrated score is a step function, so many pairs share exactly the same value. Among equals, the pair whose raw
# model score is nearest the decision boundary (the highest below 0.5, the lowest above it) is the more uncertain one.
# Pairs written before the raw score was stored (NULL) go last.
_TIE_BREAK = "(CASE WHEN p.score < 0.5 THEN -p.raw_score ELSE p.raw_score END) NULLS LAST"


def queue_pairs(conn: psycopg.Connection, model_version_id: int | None, thresholds: dict, limit: int = 20,
                offset: int = 0) -> tuple[int, list[tuple[int, int, float, str | None]]]:
    """(total undecided, [(record_a, record_b, score, reason)]): flagged pairs first, then the most uncertain."""
    params = {"mv": model_version_id, "low": thresholds.get("t_review_low", 0.1), "high": thresholds.get("t_review_high", 0.9),
              "limit": limit, "offset": offset}
    total = conn.execute(f"SELECT count(*) FROM candidate_pair p WHERE {_WHERE}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT p.record_a, p.record_b, p.score, p.review_reason FROM candidate_pair p WHERE {_WHERE} "
        f"ORDER BY p.needs_review DESC, abs(p.score - 0.5), {_TIE_BREAK}, p.record_a, p.record_b LIMIT %(limit)s OFFSET %(offset)s",
        params).fetchall()
    return total, [(a, b, float(s), why) for a, b, s, why in rows]
