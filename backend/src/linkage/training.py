"""Training: fit the pair model on the train partition, calibrate and early-stop on the calib partition,
choose thresholds on dev. The test partition is never touched here.

Reads labels through linkage.truth, for the train / calib / dev partitions only.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import numpy as np
import psycopg

from . import config, truth
from . import features as F
from .model import DEFAULT_PARAMS, PairModel, fit_isotonic, fit_lightgbm
from .pipeline import PairFrame, Scorer, build_frame, sweep_threshold

REVIEW_HIGH = 0.90
THRESHOLD_GRID = [round(x, 3) for x in np.arange(0.10, 0.991, 0.02)]


def pair_labels(frame: PairFrame, labels: dict[int, str]) -> np.ndarray:
    return np.fromiter((1 if labels[a] == labels[b] else 0 for a, b in zip(frame.a.tolist(), frame.b.tolist())),
                       dtype=np.int8, count=len(frame))


def choose_thresholds(frame: PairFrame, scores: np.ndarray, labels: dict[int, str], scorer: Scorer,
                      stats: F.NameStats, *, refine: bool = True) -> tuple[dict, list[dict]]:
    """t_link = threshold with the best pairwise F1 AFTER clustering on dev;
    t_review_low = the 0.1% quantile of true-pair scores on dev, capped at t_link (below it almost no true pair is lost)."""
    curve = sweep_threshold(frame, scores, labels, scorer, stats, THRESHOLD_GRID, refine=refine)
    best = max(curve, key=lambda r: (r["f1"], r["t"]))
    thresholds = {"t_link": best["t"], "t_merge": best["t"]}
    if refine:      # second coordinate: how permissive average linkage may be inside a component
        merge_grid = [t for t in THRESHOLD_GRID if t <= best["t"]]
        merge_curve = sweep_threshold(frame, scores, labels, scorer, stats, merge_grid, refine=True, t_link=best["t"])
        best_m = max(merge_curve, key=lambda r: (r["f1"], r["t"]))
        if best_m["f1"] > best["f1"] + 1e-6:
            thresholds["t_merge"] = best_m["t"]
            best = {**best_m, "t": best["t"]}
            curve = curve + [{**r, "kind": "t_merge"} for r in merge_curve]
    y = pair_labels(frame, labels)
    # Review band: pairs the model is unsure about. Below t_review_low only 0.1% of true candidate pairs
    # (on dev) are lost; at or above t_review_high the model is confident enough to link without a look.
    low = float(np.quantile(scores[y == 1], 0.001)) if (y == 1).any() else 0.0
    thresholds["t_review_low"] = round(min(low, thresholds["t_link"]), 3)
    thresholds["t_review_high"] = REVIEW_HIGH
    thresholds["dev_f1"] = best["f1"]
    return thresholds, curve


def model_name(names: list[str], params: dict, n_train: int) -> str:
    sig = hashlib.sha256(json.dumps([names, params, n_train], sort_keys=True, default=str).encode()).hexdigest()[:8]
    return f"lgbm-{sig}"


def train(conn: psycopg.Connection, *, threads: int = 0, log=print, monotone: bool = True,
          feature_names: list[str] | None = None, params: dict | None = None, save: bool = True) -> PairModel:
    from sklearn.metrics import average_precision_score, roc_auc_score

    from .evaluate import pairwise_prf

    t0 = time.time()
    names = feature_names or F.FEATURE_NAMES
    stats = F.NameStats.from_db(conn)
    frames = {p: build_frame(conn, p, stats, log=log) for p in ("train", "calib", "dev")}
    labels = {p: truth.record_labels(conn, p) for p in frames}
    y = {p: pair_labels(frames[p], labels[p]) for p in frames}
    for p in frames:
        log(f"{p}: {len(frames[p])} pairs, {int(y[p].sum())} positive ({y[p].mean():.1%})")

    cols = F.feature_columns(names)
    booster = fit_lightgbm(frames["train"].X[:, cols], y["train"], frames["calib"].X[:, cols], y["calib"], names,
                           params=params, threads=threads, monotone=monotone)
    log(f"lightgbm: {booster.best_iteration} trees in {time.time() - t0:.0f}s")

    model = PairModel(booster=booster, iso_x=[], iso_y=[], feature_names=names, stats=stats,
                      name=model_name(names, {**DEFAULT_PARAMS, **(params or {}), "monotone": monotone},
                                      len(frames["train"])))
    raw_calib = model.raw(frames["calib"].X)
    model.iso_x, model.iso_y = fit_isotonic(raw_calib, y["calib"])

    dev = frames["dev"]
    dev_scores = model.score(dev.X)
    thresholds, curve = choose_thresholds(dev, dev_scores, labels["dev"], model.score, stats)
    model.thresholds = thresholds
    res_t = {"precision": 0.0, "recall": 0.0, "f1": thresholds["dev_f1"]}
    from .pipeline import cluster_frame
    final = cluster_frame(dev, dev_scores, thresholds["t_link"], model.score, stats, t_merge=thresholds["t_merge"])
    res_t = pairwise_prf(final.labels, labels["dev"])
    model.metrics = {
        "dev_pairwise_precision": res_t["precision"], "dev_pairwise_recall": res_t["recall"], "dev_pairwise_f1": res_t["f1"],
        "dev_pair_auc": float(roc_auc_score(y["dev"], dev_scores)),
        "dev_pair_average_precision": float(average_precision_score(y["dev"], dev_scores)),
        "trained_on": {"train_pairs": len(frames["train"]), "calib_pairs": len(frames["calib"]), "dev_pairs": len(dev)},
        "trees": int(booster.best_iteration),
    }
    log(f"thresholds {thresholds}; dev pairwise P/R/F1 = {res_t['precision']:.4f}/{res_t['recall']:.4f}/{res_t['f1']:.4f}")
    if save:
        path = model.save(config.ARTIFACT_DIR / model.name)
        log(f"saved {path}")
    return model


def register(conn: psycopg.Connection, model: PairModel, *, activate: bool = True) -> int:
    rel = (config.ARTIFACT_DIR / model.name).relative_to(config.REPO_ROOT) if config.ARTIFACT_DIR.is_relative_to(config.REPO_ROOT) else config.ARTIFACT_DIR / model.name
    with conn.transaction():
        if activate:
            conn.execute("UPDATE model_version SET is_active = false WHERE is_active")
        row = conn.execute(
            "INSERT INTO model_version (name, algorithm, artifact_path, feature_names, thresholds, metrics, trained_on, is_active) "
            "VALUES (%s, 'lightgbm', %s, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s) "
            "ON CONFLICT (name) DO UPDATE SET thresholds = EXCLUDED.thresholds, metrics = EXCLUDED.metrics, "
            "is_active = EXCLUDED.is_active RETURNING model_version_id",
            (model.name, Path(rel).as_posix(), json.dumps(model.feature_names), json.dumps(model.thresholds),
             json.dumps(model.metrics), "train+calib partitions; thresholds on dev", activate)).fetchone()
    return row[0]


def ensure_active_model(conn: psycopg.Connection) -> PairModel | None:
    """The active model, loading it from the database registry.

    A fresh database has no registry row but the repository ships a trained artifact in backend/models, so in that case the
    newest artifact is registered and activated. Returns None when there is neither.
    """
    row = conn.execute("SELECT name FROM model_version WHERE is_active").fetchone()
    if row and (config.ARTIFACT_DIR / row[0] / "model.txt").exists():
        return PairModel.load(config.ARTIFACT_DIR / row[0])
    artifacts = sorted((p for p in config.ARTIFACT_DIR.glob("*") if (p / "model.txt").exists()),
                       key=lambda p: p.stat().st_mtime) if config.ARTIFACT_DIR.exists() else []
    if not artifacts:
        return None
    model = PairModel.load(artifacts[-1])
    register(conn, model)
    return model


def load_active_model(conn: psycopg.Connection) -> PairModel:
    model = ensure_active_model(conn)
    if model is None:
        raise RuntimeError("no active model and no artifact in backend/models: run `python -m linkage train` first")
    return model
