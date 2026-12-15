"""Shared helpers for the assistant: record views and a model assessment of one pair."""
from __future__ import annotations

import numpy as np
import psycopg

from .. import features as F
from .. import matcher
from ..reasons import top_reasons

_SQL = """
SELECT r.record_id, s.code, r.source_record_key, r.record_date, r.given_norm, r.middle_initial, r.family_norm, r.dob, r.sex,
       r.phone10, r.street_norm, r.city_norm, r.state_norm, r.postal, r.member_prefix, r.member_suffix, l.entity_id
FROM source_record r JOIN source_system s USING (source_system_id)
LEFT JOIN record_entity_link l ON l.record_id = r.record_id AND l.is_current
WHERE r.record_id = ANY(%s)"""
_KEYS = ("record_id", "source", "source_record_key", "record_date", "given_name", "middle_initial", "family_name", "dob", "sex",
         "phone", "street", "city", "state", "postal", "member_prefix", "member_suffix", "entity_id")


def fetch_records(conn: psycopg.Connection, ids: list[int]) -> dict[int, dict]:
    rows = conn.execute(_SQL, (list(ids),)).fetchall() if ids else []
    out = {}
    for row in rows:
        d = dict(zip(_KEYS, row))
        for k in ("record_date", "dob"):
            d[k] = d[k].isoformat() if d[k] else None
        out[d["record_id"]] = d
    return out


def compact(r: dict) -> dict:
    """A record as a short dict for tool results: no empty fields."""
    name = " ".join(x for x in (r["given_name"], r["middle_initial"], r["family_name"]) if x)
    addr = ", ".join(x for x in (r["street"], r["city"], " ".join(x for x in (r["state"], r["postal"]) if x)) if x)
    d = {"record_id": r["record_id"], "source": r["source"], "name": name or None, "dob": r["dob"], "sex": r["sex"],
         "phone": r["phone"], "address": addr or None, "member_prefix": r["member_prefix"], "member_suffix": r["member_suffix"],
         "entity_id": r["entity_id"]}
    return {k: v for k, v in d.items() if v is not None}


def assess_pair(conn: psycopg.Connection, model, a: int, b: int, *, reasons: int = 6) -> dict:
    """The model's score for a stored pair, the decision band, and the reasons behind the score."""
    if a == b:
        raise ValueError("a record is trivially the same as itself; pass two different record ids")
    R = F.Records.load(conn, ids=[a, b])
    if len(R) != 2:
        raise LookupError("one of the records does not exist")
    X = F.pair_features(R, [a], [b], model.stats)
    score = float(model.score(X)[0])
    contrib = model.contributions(X)
    return {"score": round(score, 4), "decision": matcher.decide(score, model.thresholds),
            "reasons": top_reasons(model.feature_names, X[0], contrib[0], k=reasons)}


def record_pair_graph(conn: psycopg.Connection, model, ids: list[int]) -> list[dict]:
    """Model score for every pair among `ids` (used for the entity similarity graph)."""
    R = F.Records.load(conn, ids=ids)
    ids = list(R.ids)
    pairs = [(ids[i], ids[j]) for i in range(len(ids)) for j in range(i + 1, len(ids))]
    if not pairs:
        return []
    X = F.pair_features(R, [p[0] for p in pairs], [p[1] for p in pairs], model.stats)
    scores = model.score(X)
    return [{"a": a, "b": b, "score": round(float(s), 4)} for (a, b), s in zip(pairs, np.asarray(scores))]
