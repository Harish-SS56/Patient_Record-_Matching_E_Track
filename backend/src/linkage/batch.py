"""Batch run: score a partition's candidate pairs, cluster, and write entities and links.

Human review verdicts (review_decision) are read here and passed to the clustering as must-link and
cannot-link constraints, so a reviewer's decision survives every re-run.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import psycopg

from .cluster import ClusterResult
from .model import PairModel
from .pipeline import PairFrame, build_frame, cluster_frame


@dataclass
class BatchRun:
    frame: PairFrame
    scores: np.ndarray
    result: ClusterResult
    model_version_id: int | None
    raw: np.ndarray | None = None   # uncalibrated model score, stored to break ties between equal calibrated scores


def review_constraints(conn: psycopg.Connection) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Latest non-'unsure' verdict per pair -> (must_link, cannot_link)."""
    rows = conn.execute(
        "SELECT DISTINCT ON (record_a, record_b) record_a, record_b, verdict FROM review_decision "
        "ORDER BY record_a, record_b, created_at DESC, decision_id DESC").fetchall()
    must = [(a, b) for a, b, v in rows if v == "same"]
    cannot = [(a, b) for a, b, v in rows if v == "different"]
    return must, cannot


def active_model_version(conn: psycopg.Connection) -> int | None:
    row = conn.execute("SELECT model_version_id FROM model_version WHERE is_active").fetchone()
    return row[0] if row else None


def score_and_cluster(conn: psycopg.Connection, model: PairModel, partition: str | None, *, log=print,
                      t_link: float | None = None, use_review: bool = True) -> BatchRun:
    frame = build_frame(conn, partition, model.stats, log=log)
    raw = model.raw(frame.X)
    scores = model.calibrate(raw)
    must, cannot = review_constraints(conn) if use_review else ([], [])
    result = cluster_frame(frame, scores, t_link if t_link is not None else model.thresholds["t_link"],
                           model.score, model.stats, t_merge=model.thresholds.get("t_merge") if t_link is None else None,
                           must_link=must, cannot_link=cannot)
    return BatchRun(frame, scores, result, active_model_version(conn), raw)


def write_run(conn: psycopg.Connection, run: BatchRun, *, log=print) -> dict:
    """Persist pair scores, entities and current links for the run's partition."""
    frame, res = run.frame, run.result
    mv = run.model_version_id
    ids = list(frame.R.ids)
    groups = res.groups()

    # best score from each record to another member of its cluster (the strength of its link)
    best: dict[int, float] = {}
    label = res.labels
    for a, b, s in zip(frame.a.tolist(), frame.b.tolist(), run.scores.tolist()):
        if label[a] == label[b]:
            if s > best.get(a, -1.0):
                best[a] = s
            if s > best.get(b, -1.0):
                best[b] = s

    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("CREATE TEMP TABLE _scores (record_a bigint, record_b bigint, score real, raw real) ON COMMIT DROP")
            with cur.copy("COPY _scores FROM STDIN") as copy:
                raws = run.raw.tolist() if run.raw is not None else [None] * len(frame)
                for a, b, s, r in zip(frame.a.tolist(), frame.b.tolist(), run.scores.tolist(), raws):
                    copy.write_row((a, b, s, r))
            cur.execute("UPDATE candidate_pair p SET score = t.score, raw_score = t.raw, model_version_id = %s "
                        "FROM _scores t WHERE p.record_a = t.record_a AND p.record_b = t.record_b", (mv,))
            cur.execute("UPDATE record_entity_link SET is_current = false WHERE is_current AND record_id = ANY(%s)", (ids,))
            seq = cur.execute("SELECT pg_get_serial_sequence('entity', 'entity_id')").fetchone()[0]
            entity_ids = [r[0] for r in cur.execute("SELECT nextval(%s::regclass) FROM generate_series(1, %s)",
                                                    (seq, len(groups))).fetchall()]
            cur.executemany("INSERT INTO entity (entity_id, created_by_model) OVERRIDING SYSTEM VALUE VALUES (%s, %s)",
                            [(e, mv) for e in entity_ids])
            entity_of = dict(zip(groups.keys(), entity_ids))
            with cur.copy("COPY record_entity_link (record_id, entity_id, link_score, link_kind, model_version_id, is_current) "
                          "FROM STDIN") as copy:
                for rid in ids:
                    copy.write_row((rid, entity_of[label[rid]], best.get(rid), "batch", mv, True))
    log(f"wrote {len(entity_ids)} entities and {len(ids)} links; scored {len(frame)} candidate pairs")
    return {"entities": len(entity_ids), "links": len(ids), "pairs_scored": len(frame)}
