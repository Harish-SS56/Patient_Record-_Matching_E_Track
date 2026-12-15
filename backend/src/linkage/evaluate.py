"""Evaluation against ground truth. With truth.py, the only code allowed to look at labels.

Metric: pairwise precision / recall / F1 over record pairs. A predicted pair is a true positive when both
records are in the same predicted group AND the same true entity.

    P = sum_ij C(n_ij, 2) / sum_i C(p_i, 2)       R = sum_ij C(n_ij, 2) / sum_j C(t_j, 2)
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Hashable, Mapping
from itertools import combinations
from math import comb


def pairwise_prf(pred: Mapping[int, Hashable], true: Mapping[int, Hashable]) -> dict:
    """pred / true: record_id -> group label, over the same records."""
    ids = [i for i in pred if i in true]
    n_ij = Counter((pred[i], true[i]) for i in ids)
    p_i = Counter(pred[i] for i in ids)
    t_j = Counter(true[i] for i in ids)
    tp = sum(comb(n, 2) for n in n_ij.values())
    pred_pairs = sum(comb(n, 2) for n in p_i.values())
    true_pairs = sum(comb(n, 2) for n in t_j.values())
    precision = tp / pred_pairs if pred_pairs else 1.0
    recall = tp / true_pairs if true_pairs else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "tp": tp, "fp": pred_pairs - tp,
            "fn": true_pairs - tp, "records": len(ids), "pred_groups": len(p_i), "true_groups": len(t_j)}


def true_pair_set(true: Mapping[int, Hashable]) -> set[tuple[int, int]]:
    groups: dict[Hashable, list[int]] = defaultdict(list)
    for rid, e in true.items():
        groups[e].append(rid)
    return {(a, b) for g in groups.values() for a, b in combinations(sorted(g), 2)}


def blocking_report(candidates: Mapping[tuple[int, int], int], true: Mapping[int, Hashable],
                    pass_bits: Mapping[str, int]) -> dict:
    """Recall and precision of the candidate set, overall and per blocking pass."""
    tp_set = true_pair_set(true)
    found = {p for p in tp_set if p in candidates}
    n = len(true)
    out = {
        "records": n, "true_pairs": len(tp_set), "candidate_pairs": len(candidates),
        "recall": len(found) / len(tp_set) if tp_set else 1.0,
        "precision": len(found) / len(candidates) if candidates else 0.0,
        "reduction_ratio": 1 - len(candidates) / (n * (n - 1) / 2) if n > 1 else None,
        "passes": {},
    }
    for name, bit in pass_bits.items():
        c = [p for p, v in candidates.items() if v & bit]
        hit = sum(1 for p in c if p in tp_set)
        out["passes"][name] = {
            "pairs": len(c), "recall": sum(1 for p in tp_set if candidates.get(p, 0) & bit) / len(tp_set),
            "precision": hit / len(c) if c else 0.0,
            "only_this_pass": sum(1 for p in found if candidates[p] == bit),
        }
    return out


def error_pairs(pred: Mapping[int, Hashable], true: Mapping[int, Hashable]) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """(false positive pairs, false negative pairs), enumerated explicitly (fine at dev / test scale)."""
    ids = [i for i in pred if i in true]
    fp, fn = [], []
    by_pred: dict[Hashable, list[int]] = defaultdict(list)
    by_true: dict[Hashable, list[int]] = defaultdict(list)
    for i in ids:
        by_pred[pred[i]].append(i)
        by_true[true[i]].append(i)
    for g in by_pred.values():
        for a, b in combinations(sorted(g), 2):
            if true[a] != true[b]:
                fp.append((a, b))
    for g in by_true.values():
        for a, b in combinations(sorted(g), 2):
            if pred[a] != pred[b]:
                fn.append((a, b))
    return fp, fn


def block_bootstrap(pred: Mapping[int, Hashable], true: Mapping[int, Hashable], *, n_boot: int = 400, seed: int = 0) -> dict:
    """95% confidence intervals for pairwise precision / recall / F1.

    Records are grouped into blocks: connected components of "same predicted cluster OR same true entity". Every pair that
    counts towards precision or recall lies inside one block, so the pair counts are exactly additive over blocks, and
    resampling whole blocks with replacement is a valid bootstrap (it respects the dependence inside a cluster).
    """
    import numpy as np

    ids = [i for i in pred if i in true]
    parent = {i: i for i in ids}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    first_p: dict = {}
    first_t: dict = {}
    for i in ids:
        for first, label in ((first_p, pred[i]), (first_t, true[i])):
            j = first.setdefault(label, i)
            if j != i:
                parent[find(i)] = find(j)
    block_of = {i: find(i) for i in ids}
    n_ij, p_i, t_j = Counter(), Counter(), Counter()
    for i in ids:
        n_ij[(block_of[i], pred[i], true[i])] += 1
        p_i[(block_of[i], pred[i])] += 1
        t_j[(block_of[i], true[i])] += 1
    blocks = {b: k for k, b in enumerate(sorted(set(block_of.values())))}
    counts = np.zeros((len(blocks), 3))                       # tp, predicted pairs, true pairs
    for (b, _, _), n in n_ij.items():
        counts[blocks[b], 0] += comb(n, 2)
    for (b, _), n in p_i.items():
        counts[blocks[b], 1] += comb(n, 2)
    for (b, _), n in t_j.items():
        counts[blocks[b], 2] += comb(n, 2)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(counts), size=(n_boot, len(counts)))
    tot = counts[idx].sum(axis=1)                              # (n_boot, 3)
    with np.errstate(divide="ignore", invalid="ignore"):
        precision = np.where(tot[:, 1] > 0, tot[:, 0] / tot[:, 1], 1.0)
        recall = np.where(tot[:, 2] > 0, tot[:, 0] / tot[:, 2], 1.0)
        f1 = np.where(precision + recall > 0, 2 * precision * recall / (precision + recall), 0.0)
    def q(a):
        return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]

    return {"precision": q(precision), "recall": q(recall), "f1": q(f1), "blocks": len(counts), "n_boot": n_boot}
