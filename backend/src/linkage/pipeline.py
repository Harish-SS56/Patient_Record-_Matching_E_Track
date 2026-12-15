"""Glue for batch runs: candidate pairs -> features -> scores -> clusters -> (optionally) database rows.

Nothing here reads ground truth. Callers that need labels (training, evaluation) pass them in.
"""
from __future__ import annotations

import hashlib
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import psycopg

from . import config
from . import features as F
from .cluster import ClusterResult, cluster_records

Scorer = Callable[[np.ndarray], np.ndarray]     # feature matrix -> match probabilities
MIN_EDGE = 0.02                                 # scores below this are noise; dropping them keeps graphs small


@dataclass
class PairFrame:
    partition: str | None
    R: F.Records
    a: np.ndarray
    b: np.ndarray
    passes: np.ndarray
    X: np.ndarray

    def __len__(self) -> int:
        return len(self.a)


def _features_hash() -> str:
    return hashlib.sha256((config.PACKAGE_DIR / "features.py").read_bytes()).hexdigest()[:10]


def build_frame(conn: psycopg.Connection, partition: str | None, stats: F.NameStats, *, cache: bool = True,
                log=print) -> PairFrame:
    """Load the records of a partition and compute the feature matrix of its candidate pairs."""
    R = F.Records.load(conn, partition)
    rows = conn.execute(
        "SELECT p.record_a, p.record_b, p.passes FROM candidate_pair p JOIN source_record a ON a.record_id = p.record_a "
        "WHERE (%(p)s::text IS NULL OR a.partition = %(p)s) ORDER BY p.record_a, p.record_b", {"p": partition}).fetchall()
    a = np.fromiter((r[0] for r in rows), dtype=np.int64, count=len(rows))
    b = np.fromiter((r[1] for r in rows), dtype=np.int64, count=len(rows))
    passes = np.fromiter((r[2] for r in rows), dtype=np.int16, count=len(rows))
    stats_sig = hashlib.sha256(str(sorted(stats.family.items())[:50]).encode()).hexdigest()[:6]
    key = hashlib.sha256(f"{_features_hash()}|{stats_sig}|{len(a)}|{int(a.sum())}|{int(b.sum())}".encode()).hexdigest()[:12]
    cache_path = config.BACKEND_DIR / ".cache" / f"frame_{partition or 'all'}_{key}.npy"
    if cache and cache_path.exists():
        X = np.load(cache_path)
    else:
        log(f"computing features for {len(a)} pairs ({partition or 'all'}) ...")
        X = F.pair_features(R, a, b, stats)
        if cache:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            np.save(cache_path, X)
    return PairFrame(partition, R, a, b, passes, X)


def cluster_frame(frame: PairFrame, scores: np.ndarray, t_link: float, scorer: Scorer, stats: F.NameStats, *,
                  t_merge: float | None = None, must_link=(), cannot_link=(), rescore_cache: dict | None = None,
                  max_complete: int = 25) -> ClusterResult:
    keep = scores >= MIN_EDGE
    edges = zip(frame.a[keep].tolist(), frame.b[keep].tolist(), scores[keep].tolist())
    cache = rescore_cache if rescore_cache is not None else {}

    def rescore(pairs: list[tuple[int, int]]) -> list[float]:
        todo = [p for p in pairs if p not in cache]
        if todo:
            X = F.pair_features(frame.R, [p[0] for p in todo], [p[1] for p in todo], stats)
            for p, s in zip(todo, scorer(X)):
                cache[p] = float(s)
        return [cache[p] for p in pairs]

    return cluster_records(frame.R.ids, edges, t_link, t_merge=t_merge, rescore=rescore, must_link=must_link,
                           cannot_link=cannot_link, max_complete=max_complete)


def sweep_threshold(frame: PairFrame, scores: np.ndarray, labels: dict[int, str], scorer: Scorer, stats: F.NameStats,
                    grid: list[float], *, refine: bool = True, t_link: float | None = None) -> list[dict]:
    """Pairwise P / R / F1 after clustering. By default each grid value is t_link (and t_merge = t_link);
    with t_link given, the grid values are t_merge candidates at that fixed t_link. Labels score only."""
    from .evaluate import pairwise_prf

    rescore_cache: dict = {}
    curve = []
    for t in grid:
        if refine:
            if t_link is None:
                res = cluster_frame(frame, scores, t, scorer, stats, rescore_cache=rescore_cache)
            else:
                res = cluster_frame(frame, scores, t_link, scorer, stats, t_merge=t, rescore_cache=rescore_cache)
        else:       # plain connected components, for the ablation "without consistent clustering"
            res = _components_only(frame, scores, t)
        m = pairwise_prf(res.labels, labels)
        curve.append({"t": round(float(t), 4), **{k: m[k] for k in ("precision", "recall", "f1")},
                      "split_components": len(res.split_components), "big_components": len(res.big_components)})
    return curve


def _components_only(frame: PairFrame, scores: np.ndarray, t: float) -> ClusterResult:
    """Connected components of edges >= t with no average-linkage refinement."""
    from .cluster import _UnionFind

    uf = _UnionFind(frame.R.ids)
    for a, b, s in zip(frame.a.tolist(), frame.b.tolist(), scores.tolist()):
        if s >= t:
            uf.union(a, b)
    return ClusterResult(labels={rid: uf.find(rid) for rid in frame.R.ids})
