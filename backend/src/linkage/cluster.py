"""Consistent entity clustering: turn pair scores into groups where the whole group makes sense.

Plain connected components of "score >= t_link" edges have one famous failure: a chain A-B, B-C with a
low A-C score still merges A and C (twins, siblings and parent/child pairs bridge through a shared
phone, address or name). So:

  1. edges >= t_link form candidate components (union-find);
  2. a component of 1 or 2 records is final;
  3. a larger component is re-clustered with average linkage (UPGMA): two groups merge only while the
     AVERAGE score over all cross pairs stays >= t_merge (default t_link). For components up to `max_complete` records
     the missing pair scores are computed by `rescore`; beyond that, missing pairs count as 0 (cautious);
  4. human verdicts override: "same" is a must-link, "different" a cannot-link that no merge may cross.

Components that were split, or that are larger than `max_complete`, are reported so they can be reviewed.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from itertools import combinations

CANNOT = -1.0e9


@dataclass
class ClusterResult:
    labels: dict[int, int]                                   # record_id -> cluster id
    n_components: int = 0
    n_refined: int = 0                                       # components of size >= 3 sent to average linkage
    split_components: list[list[int]] = field(default_factory=list)   # components average linkage split up
    big_components: list[list[int]] = field(default_factory=list)     # components larger than max_complete

    def groups(self) -> dict[int, list[int]]:
        out: dict[int, list[int]] = defaultdict(list)
        for rid, c in self.labels.items():
            out[c].append(rid)
        return out


class _UnionFind:
    def __init__(self, items: Iterable[int]):
        self.parent = {i: i for i in items}

    def find(self, x: int) -> int:
        root = x
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[x] != root:
            self.parent[x], x = root, self.parent[x]
        return root

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _upgma(members: Sequence[int], known: dict[tuple[int, int], float], threshold: float) -> list[list[int]]:
    """Average-linkage merging. `known` maps (a, b) with a < b to a score; missing pairs count as 0."""
    clusters: dict[int, list[int]] = {i: [m] for i, m in enumerate(members)}
    pos = {m: i for i, m in enumerate(members)}
    sums: dict[tuple[int, int], float] = {}
    for (a, b), s in known.items():
        i, j = pos[a], pos[b]
        sums[(i, j) if i < j else (j, i)] = s
    next_id = len(members)
    while sums:
        key, total = max(sums.items(), key=lambda kv: kv[1] / (len(clusters[kv[0][0]]) * len(clusters[kv[0][1]])))
        i, j = key
        if total / (len(clusters[i]) * len(clusters[j])) < threshold:
            break
        k = next_id
        next_id += 1
        clusters[k] = clusters.pop(i) + clusters.pop(j)
        merged: dict[int, float] = defaultdict(float)
        for (x, y), s in list(sums.items()):
            if x in (i, j) or y in (i, j):
                other = y if x in (i, j) else x
                if other not in (i, j):
                    merged[other] += s
                del sums[(x, y)]
        for other, s in merged.items():
            sums[(other, k) if other < k else (k, other)] = s
    return list(clusters.values())


def cluster_records(
    record_ids: Sequence[int],
    edges: Iterable[tuple[int, int, float]],
    t_link: float,
    *,
    t_merge: float | None = None,
    rescore: Callable[[list[tuple[int, int]]], list[float]] | None = None,
    must_link: Iterable[tuple[int, int]] = (),
    cannot_link: Iterable[tuple[int, int]] = (),
    max_complete: int = 25,
) -> ClusterResult:
    scores: dict[tuple[int, int], float] = {}
    for a, b, s in edges:
        scores[(a, b) if a < b else (b, a)] = float(s)
    for a, b in must_link:
        scores[(a, b) if a < b else (b, a)] = 1.0
    for a, b in cannot_link:
        scores[(a, b) if a < b else (b, a)] = CANNOT

    uf = _UnionFind(record_ids)
    adj: dict[int, list[int]] = defaultdict(list)
    for (a, b), s in scores.items():
        adj[a].append(b)
        adj[b].append(a)
        if s >= t_link:
            uf.union(a, b)

    comps: dict[int, list[int]] = defaultdict(list)
    for rid in record_ids:
        comps[uf.find(rid)].append(rid)

    result = ClusterResult(labels={}, n_components=len(comps))
    next_label = 0
    for members in comps.values():
        if len(members) <= 2:
            groups = [members]
        else:
            result.n_refined += 1
            member_set = set(members)
            known = {(a, b): s for a in members for b in adj[a] if b in member_set and a < b
                     for s in [scores[(a, b)]]}
            if len(members) <= max_complete and rescore is not None:
                missing = [(a, b) for a, b in combinations(sorted(members), 2) if (a, b) not in known]
                if missing:
                    for pair, s in zip(missing, rescore(missing)):
                        known[pair] = float(s)
            elif len(members) > max_complete:
                result.big_components.append(members)
            groups = _upgma(sorted(members), known, t_link if t_merge is None else t_merge)
            if len(groups) > 1:
                result.split_components.append(members)
        for g in groups:
            for rid in g:
                result.labels[rid] = next_label
            next_label += 1
    return result
