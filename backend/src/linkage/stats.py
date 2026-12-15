"""Numbers for the overview page and the assistant: what is in the database and how the review process is going."""
from __future__ import annotations

import psycopg

from . import review

FIELDS = ("given_norm", "family_norm", "dob", "sex", "phone10", "street_norm", "postal", "member_prefix", "member_suffix")


def overview(conn: psycopg.Connection, model_info: dict | None, thresholds: dict | None, model_version_id: int | None) -> dict:
    by_source = conn.execute(
        "SELECT s.code, count(*) AS n, " + ", ".join(f"round(100.0 * count(r.{f}) / count(*), 1)" for f in FIELDS) +
        " FROM source_record r JOIN source_system s USING (source_system_id) GROUP BY s.code ORDER BY n DESC").fetchall()
    sources = [{"source": row[0], "records": row[1], "completeness": dict(zip(FIELDS, [float(x) for x in row[2:]]))}
               for row in by_source]
    n_records = sum(s["records"] for s in sources)
    sizes = conn.execute(
        "SELECT least(n, 5) AS size, count(*) FROM (SELECT entity_id, count(*) AS n FROM record_entity_link WHERE is_current "
        "GROUP BY entity_id) t GROUP BY 1 ORDER BY 1").fetchall()
    linked = conn.execute("SELECT count(*) FILTER (WHERE is_current), count(DISTINCT entity_id) FILTER (WHERE is_current) "
                          "FROM record_entity_link").fetchone()
    kinds = dict(conn.execute("SELECT link_kind, count(*) FROM record_entity_link WHERE is_current GROUP BY 1").fetchall())
    decisions = dict(conn.execute("SELECT verdict, count(*) FROM review_decision GROUP BY 1").fetchall())
    sug = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE s.verdict = d.verdict AND d.verdict <> 'unsure'), "
        "count(*) FILTER (WHERE d.verdict IS NOT NULL AND d.verdict <> 'unsure' AND s.verdict <> 'unsure') "
        "FROM (SELECT DISTINCT ON (record_a, record_b) * FROM assistant_suggestion ORDER BY record_a, record_b, created_at DESC) s "
        "LEFT JOIN LATERAL (SELECT verdict FROM review_decision d WHERE d.record_a = s.record_a AND d.record_b = s.record_b "
        "ORDER BY created_at DESC LIMIT 1) d ON true").fetchone()
    backlog = review.queue_pairs(conn, model_version_id, thresholds or {}, limit=1)[0] if model_version_id else 0
    return {
        "records": n_records, "entities": linked[1], "records_linked": linked[0],
        "sources": sources,
        "entity_sizes": [{"records": ("5+" if size >= 5 else str(size)), "entities": n} for size, n in sizes],
        "link_kinds": kinds,
        "review": {"backlog": backlog, "decisions": decisions, "band": [(thresholds or {}).get("t_review_low"),
                                                                        (thresholds or {}).get("t_review_high")]},
        "assistant": {"suggestions": sug[0], "decided_by_human_too": sug[2], "agreed": sug[1]},
        "model": model_info, "thresholds": thresholds,
    }
