"""Baselines the model has to beat (the brief scores improvement over the team's own baseline).

E0  exact match on normalised given name + family name + date of birth (no blocking, no scoring)
E1  hand-weighted rule score on the same blocking candidates, connected components at a tuned threshold
E2  the learned model (linkage.model) with consistent clustering
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np

from . import features as F


def e0_groups(R: F.Records) -> dict[int, int]:
    """record_id -> group id. Records missing any of the three fields stay on their own."""
    groups: dict[tuple, int] = {}
    labels: dict[int, int] = {}
    for i, rid in enumerate(R.ids):
        key = (R.given[i], R.family[i], R.dob[i])
        if None in key:
            labels[rid] = -1 - i                       # unique negative label
        else:
            labels[rid] = groups.setdefault(key, len(groups))
    return labels


_IDX = {n: i for i, n in enumerate(F.FEATURE_NAMES)}


def _col(X: np.ndarray, name: str) -> np.ndarray:
    return np.nan_to_num(X[:, _IDX[name]], nan=0.0)


def rule_score(X: np.ndarray) -> np.ndarray:
    """A transparent weighted-agreement score squashed to 0..1. Weights are hand-set, not learned."""
    raw = (2.5 * _col(X, "dob_eq") + 0.8 * _col(X, "dob_year_eq")
           + 2.0 * _col(X, "phone_eq")
           + 2.0 * _col(X, "family_jw") + 2.0 * np.maximum(_col(X, "given_jw"), _col(X, "given_canon_eq"))
           + 1.0 * _col(X, "street_sim") + 1.0 * _col(X, "postal_eq")
           + 1.5 * _col(X, "member_suffix_eq") + 1.0 * _col(X, "member_prefix_eq")
           - 2.0 * (X[:, _IDX["sex_match"]] == 0) - 1.0 * (X[:, _IDX["dob_eq"]] == 0))
    return 1.0 / (1.0 + np.exp(-(raw - 6.0) / 1.2))


def group_sizes(labels: dict[int, int]) -> dict[int, int]:
    sizes: dict[int, int] = defaultdict(int)
    for g in labels.values():
        sizes[g] += 1
    return sizes
