"""The review queue: candidate pairs the model is unsure about and nobody has decided yet."""
from __future__ import annotations

import psycopg

_WHERE = ("p.model_version_id = %(mv)s AND p.score >= %(low)s AND p.score < %(high)s AND NOT EXISTS "
          "(SELECT 1 FROM review_decision d WHERE d.record_a = p.record_a AND d.record_b = p.record_b)")


def queue_pairs(conn: psycopg.Connection, model_version_id: int | None, thresholds: dict, limit: int = 20,
                offset: int = 0) -> tuple[int, list[tuple[int, int, float]]]:
    """(total undecided, [(record_a, record_b, score)]) most uncertain first."""
    params = {"mv": model_version_id, "low": thresholds.get("t_review_low", 0.1), "high": thresholds.get("t_review_high", 0.9),
              "limit": limit, "offset": offset}
    total = conn.execute(f"SELECT count(*) FROM candidate_pair p WHERE {_WHERE}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT p.record_a, p.record_b, p.score FROM candidate_pair p WHERE {_WHERE} "
        "ORDER BY abs(p.score - 0.5), p.record_a, p.record_b LIMIT %(limit)s OFFSET %(offset)s", params).fetchall()
    return total, [(a, b, float(s)) for a, b, s in rows]
