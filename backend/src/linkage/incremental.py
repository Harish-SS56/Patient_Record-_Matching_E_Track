"""Link one new record (or a late batch, record by record) without re-running the whole pipeline.

Rules (all conservative, because a wrong automatic merge is the expensive mistake):
  * The record joins the best entity whose best member scores >= t_link.
  * If the runner-up entity is within MARGIN of the best, the record gets a NEW entity and both options
    go to the review queue: the model cannot tell them apart, so a person should.
  * The record never merges two existing entities. When it bridges two strong entities it joins the better
    one and the other pairs are queued for review, where a human can merge them.
  * Concurrent writers that share a blocking key are serialised with advisory locks, so two copies of
    the same patient arriving at once cannot create two entities.
Human review decisions (apply_decision) are the only path that merges or splits entities.
"""
from __future__ import annotations

from . import matcher
from .ingest import insert_record
from .model import PairModel
from .normalize import NormalisedRecord

MARGIN = 0.15
MIN_PAIR_SCORE = 0.02


def _lock_keys(probe: tuple) -> list[str]:
    """Blocking keys of a probe row; records that share one must not be linked concurrently."""
    (_, _, given, canon, family, _, dob, _, phone, _, _, _, _, _, member_suffix, _, fdm, gdm) = probe
    keys = []
    if fdm and dob:
        keys.append(f"b1:{fdm}:{dob.year}")
    if gdm and dob:
        keys.append(f"b2:{gdm}:{dob.isoformat()}")
    if phone:
        keys.append(f"b3:{phone}")
    if fdm and gdm:
        keys.append(f"b6:{fdm}:{gdm}")
    if member_suffix and len(member_suffix) >= 4:
        keys.append(f"b4:{member_suffix[-4:]}")
    return sorted(set(keys))


def _live_entity(conn, entity_id: int) -> int:
    """Lock an entity against being merged away while a record attaches to it, and follow merged_into to the survivor.

    A reviewer's merge takes FOR UPDATE on both entities; this takes FOR SHARE, so the two cannot interleave. If the merge
    won, the entity now points at its survivor and the record attaches there instead.
    """
    for _ in range(20):
        row = conn.execute("SELECT merged_into FROM entity WHERE entity_id = %s FOR SHARE", (entity_id,)).fetchone()
        if row is None or row[0] is None:
            return entity_id
        entity_id = row[0]
    return entity_id


def link_record(conn, model: PairModel, rec: NormalisedRecord, *, batch: str = "online",
                partition: str | None = None, model_version_id: int | None = None) -> dict:
    thresholds = model.thresholds
    t_link = thresholds["t_link"]
    probe = matcher.probe_row(conn, rec)
    with conn.transaction():
        for key in _lock_keys(probe):
            conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (key,))
        record_id = insert_record(conn, rec, batch=batch, partition=partition)
        cands = matcher.score_probe(conn, model, rec, exclude=record_id, with_reasons=5)
        groups = [g for g in matcher.group_by_entity(cands) if g["entity_id"] is not None]
        strong = [g for g in groups if g["best_score"] >= t_link]
        sparse = matcher.is_sparse(rec)

        action, entity_id, best_score, review, review_reasons = "new_entity", None, None, [], {}
        if strong and sparse:
            # a name alone cannot prove identity: keep it as its own entity and ask a person about the best candidate
            review = [strong[0]["records"][0]]
            review_reasons = {review[0].record_id: "sparse_record"}
            action = "new_entity_review"
        elif strong:
            best = strong[0]
            runner = strong[1] if len(strong) > 1 else None
            if runner is not None and best["best_score"] - runner["best_score"] < MARGIN:
                action = "review"             # ambiguous between two entities: new entity + human decision
                review = [g["records"][0] for g in strong[:2]]
                review_reasons = {c.record_id: "ambiguous_bridge" for c in review}
            else:
                action, entity_id, best_score = "attached", best["entity_id"], best["best_score"]
                if runner is not None:        # bridge: queue the other entity for a human merge decision
                    review = [runner["records"][0]]
                    review_reasons = {runner["records"][0].record_id: "entity_bridge"}
        elif groups and groups[0]["best_score"] >= thresholds.get("t_review_low", t_link):
            review = [groups[0]["records"][0]]   # plausible but below t_link: new entity, ask a human
            review_reasons = {groups[0]["records"][0].record_id: "score_in_review_band"}
            action = "new_entity_review"

        if entity_id is None:
            entity_id = conn.execute("INSERT INTO entity (created_by_model) VALUES (%s) RETURNING entity_id",
                                     (model_version_id,)).fetchone()[0]
        else:
            entity_id = _live_entity(conn, entity_id)
        conn.execute(
            "INSERT INTO record_entity_link (record_id, entity_id, link_score, link_kind, model_version_id) "
            "VALUES (%s, %s, %s, 'incremental', %s)", (record_id, entity_id, best_score, model_version_id))
        conn.execute(
            "INSERT INTO link_history (record_id, from_entity_id, to_entity_id, reason, model_version_id) "
            "VALUES (%s, NULL, %s, %s, %s)", (record_id, entity_id, f"incremental:{action}", model_version_id))
        pairs = [
            (
                min(record_id, c.record_id),
                max(record_id, c.record_id),
                c.passes,
                c.score,
                c.raw,
                model_version_id,
                c.record_id in review_reasons,
                review_reasons.get(c.record_id),
            )
            for c in cands
            if c.score >= MIN_PAIR_SCORE or c.record_id in review_reasons
        ]
        if pairs:
            conn.cursor().executemany(
                "INSERT INTO candidate_pair (record_a, record_b, passes, score, raw_score, model_version_id, needs_review, review_reason) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (record_a, record_b) DO UPDATE SET score = EXCLUDED.score, raw_score = EXCLUDED.raw_score, "
                "passes = candidate_pair.passes | EXCLUDED.passes, model_version_id = EXCLUDED.model_version_id, "
                "needs_review = candidate_pair.needs_review OR EXCLUDED.needs_review, "
                "review_reason = COALESCE(EXCLUDED.review_reason, candidate_pair.review_reason)",
                pairs,
            )

    needs_review = bool(review) or (best_score is not None and best_score < thresholds.get("t_review_high", 1.0))
    return {
        "record_id": record_id, "entity_id": entity_id, "action": action, "best_score": best_score,
        "needs_review": needs_review,
        "matches": [{"record_id": c.record_id, "entity_id": c.entity_id, "score": round(c.score, 4),
                     "decision": matcher.decide(c.score, thresholds, sparse=sparse), "reasons": c.reasons}
                    for c in cands[:5]],
        "review_with": [{"record_id": c.record_id, "entity_id": c.entity_id, "score": round(c.score, 4)} for c in review],
    }


def apply_decision(conn, record_a: int, record_b: int, verdict: str, reviewer: str, note: str | None = None,
                   model_version_id: int | None = None) -> dict:
    """Store a human verdict and, in the same transaction, repair the entities to agree with it.

    same      -> if the records are in different entities, merge the smaller entity into the larger
    different -> if they share an entity, move record_b into a new entity
    unsure    -> stored only
    """
    a, b = (record_a, record_b) if record_a < record_b else (record_b, record_a)
    with conn.transaction():
        # Two reviewers (or a reviewer and the linker) acting on the same entities must take turns: lock them in id order,
        # which also rules out a deadlock between two decisions that touch the same pair of entities.
        touched = sorted({e for (e,) in conn.execute("SELECT entity_id FROM record_entity_link WHERE is_current AND "
                                                      "record_id = ANY(%s)", ([a, b],)).fetchall()})
        if touched:
            conn.execute("SELECT entity_id FROM entity WHERE entity_id = ANY(%s) ORDER BY entity_id FOR UPDATE", (touched,)).fetchall()
        conn.execute("INSERT INTO review_decision (record_a, record_b, verdict, reviewer, note) VALUES (%s, %s, %s, %s, %s)",
                     (a, b, verdict, reviewer, note))
        conn.execute("UPDATE candidate_pair SET needs_review = false WHERE record_a = %s AND record_b = %s", (a, b))
        ents = dict(conn.execute("SELECT record_id, entity_id FROM record_entity_link WHERE is_current AND record_id = ANY(%s)",
                                 ([a, b],)).fetchall())
        action = "stored"
        if verdict == "same" and len(ents) == 2 and ents[a] != ents[b]:
            sizes = {e: conn.execute("SELECT count(*) FROM record_entity_link WHERE is_current AND entity_id = %s",
                                     (e,)).fetchone()[0] for e in set(ents.values())}
            keep, drop = sorted(sizes, key=lambda e: (-sizes[e], e))
            moved = [r for (r,) in conn.execute("SELECT record_id FROM record_entity_link WHERE is_current AND entity_id = %s",
                                                (drop,)).fetchall()]
            conn.execute("UPDATE record_entity_link SET is_current = false WHERE is_current AND entity_id = %s", (drop,))
            for rid in moved:
                conn.execute("INSERT INTO record_entity_link (record_id, entity_id, link_kind, model_version_id) "
                             "VALUES (%s, %s, 'human', %s)", (rid, keep, model_version_id))
                conn.execute("INSERT INTO link_history (record_id, from_entity_id, to_entity_id, reason, model_version_id) "
                             "VALUES (%s, %s, %s, %s, %s)", (rid, drop, keep, f"human:merge by {reviewer}", model_version_id))
            conn.execute("UPDATE entity SET merged_into = %s WHERE entity_id = %s", (keep, drop))
            action = f"merged entity {drop} into {keep}"
        elif verdict == "different" and len(ents) == 2 and ents[a] == ents[b]:
            old = ents[b]
            new = conn.execute("INSERT INTO entity (created_by_model) VALUES (%s) RETURNING entity_id",
                               (model_version_id,)).fetchone()[0]
            conn.execute("UPDATE record_entity_link SET is_current = false WHERE is_current AND record_id = %s", (b,))
            conn.execute("INSERT INTO record_entity_link (record_id, entity_id, link_kind, model_version_id) "
                         "VALUES (%s, %s, 'human', %s)", (b, new, model_version_id))
            conn.execute("INSERT INTO link_history (record_id, from_entity_id, to_entity_id, reason, model_version_id) "
                         "VALUES (%s, %s, %s, %s, %s)", (b, old, new, f"human:split by {reviewer}", model_version_id))
            action = f"moved record {b} out of entity {old} into new entity {new}"
    return {"action": action}
