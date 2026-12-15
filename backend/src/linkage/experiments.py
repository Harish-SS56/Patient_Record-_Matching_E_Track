"""Model comparison and ablations on the dev partition (train fits, calib calibrates, dev scores).

Every row uses the same protocol, so rows are comparable:
  * candidate pairs from multi-pass blocking (unless the row says otherwise)
  * isotonic calibration on the calib partition
  * t_link chosen on dev by the best pairwise F1 of plain connected components, so that a row does not
    depend on the clustering refinement; the refinement is measured separately at the end
Labels are read through linkage.truth. The sealed test partition is never touched.
"""
from __future__ import annotations

import json
import time

import numpy as np
import psycopg

from . import config, truth
from . import features as F
from .blocking import PASS_BITS
from .evaluate import blocking_report, pairwise_prf
from .model import PairModel, fit_isotonic, fit_lightgbm
from .pipeline import PairFrame, build_frame, cluster_frame, sweep_threshold
from .training import THRESHOLD_GRID, pair_labels


def _pair_metrics(y: np.ndarray, p: np.ndarray) -> dict:
    from sklearn.metrics import average_precision_score, brier_score_loss, log_loss, roc_auc_score

    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {"auc": float(roc_auc_score(y, p)), "average_precision": float(average_precision_score(y, p)),
            "log_loss": float(log_loss(y, p)), "brier": float(brier_score_loss(y, p))}


def _expected_calibration_error(y: np.ndarray, p: np.ndarray, bins: int = 15) -> float:
    edges = np.quantile(p, np.linspace(0, 1, bins + 1))
    idx = np.clip(np.searchsorted(edges, p, side="right") - 1, 0, bins - 1)
    ece = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            ece += m.mean() * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(ece)


def _best_components_f1(frame: PairFrame, scores: np.ndarray, labels: dict, scorer, stats) -> dict:
    curve = sweep_threshold(frame, scores, labels, scorer, stats, THRESHOLD_GRID, refine=False)
    best = max(curve, key=lambda r: (r["f1"], r["t"]))
    return {"t_link": best["t"], "precision": best["precision"], "recall": best["recall"], "f1": best["f1"]}


class _Sklearn:
    """Wraps an sklearn estimator + isotonic calibration behind the scorer interface (X -> probabilities)."""

    def __init__(self, est, cols: list[int]):
        self.est, self.cols, self.iso_x, self.iso_y = est, cols, [], []

    def raw(self, X):
        return self.est.predict_proba(X[:, self.cols])[:, 1]

    def score(self, X):
        r = self.raw(X)
        return np.interp(r, self.iso_x, self.iso_y) if self.iso_x else r


def _lgbm(frames, y, names, monotone=True) -> PairModel:
    cols = F.feature_columns(names)
    booster = fit_lightgbm(frames["train"].X[:, cols], y["train"], frames["calib"].X[:, cols], y["calib"], names,
                           monotone=monotone)
    m = PairModel(booster=booster, iso_x=[], iso_y=[], feature_names=names, stats=None)  # type: ignore[arg-type]
    m.iso_x, m.iso_y = fit_isotonic(m.raw(frames["calib"].X), y["calib"])
    return m


def run(conn: psycopg.Connection, *, log=print) -> dict:
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    stats = F.NameStats.from_db(conn)
    frames = {p: build_frame(conn, p, stats, log=log) for p in ("train", "calib", "dev")}
    labels = {p: truth.record_labels(conn, p) for p in frames}
    y = {p: pair_labels(frames[p], labels[p]) for p in frames}
    dev, ydev = frames["dev"], y["dev"]
    rows: list[dict] = []

    def record(group: str, name: str, scorer, raw=None, note: str = "") -> None:
        t0 = time.time()
        s = scorer(dev.X)
        row = {"group": group, "name": name, "note": note, **_pair_metrics(ydev, s),
               "ece": _expected_calibration_error(ydev, s), **_best_components_f1(dev, s, labels["dev"], scorer, stats)}
        rows.append(row)
        log(f"{group:11s} {name:28s} F1 {row['f1']:.4f}  P {row['precision']:.4f}  R {row['recall']:.4f}  "
            f"AUC {row['auc']:.5f}  logloss {row['log_loss']:.4f}  ECE {row['ece']:.4f}  ({time.time() - t0:.0f}s)")

    # ---- 1. model family ----------------------------------------------------------------------------------
    names = F.FEATURE_NAMES
    full = _lgbm(frames, y, names)
    record("model", "LightGBM (monotone, final)", full.score)

    num_cols = [k for k, n in enumerate(F.FEATURE_NAMES) if n not in F.CATEGORICAL]
    lr = _Sklearn(make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(),
                                LogisticRegression(C=1.0, max_iter=3000)), num_cols)
    lr.est.fit(frames["train"].X[:, num_cols], y["train"])
    lr.iso_x, lr.iso_y = fit_isotonic(lr.raw(frames["calib"].X), y["calib"])
    record("model", "logistic regression", lr.score, note="no source_pair feature, median imputation + missing flags")

    all_cols = list(range(len(F.FEATURE_NAMES)))
    cat_mask = [n in F.CATEGORICAL for n in F.FEATURE_NAMES]
    hgb = _Sklearn(HistGradientBoostingClassifier(max_iter=500, learning_rate=0.05, early_stopping=True,
                                                  validation_fraction=0.1, random_state=20261214,
                                                  categorical_features=cat_mask), all_cols)
    hgb.est.fit(frames["train"].X, y["train"])
    hgb.iso_x, hgb.iso_y = fit_isotonic(hgb.raw(frames["calib"].X), y["calib"])
    record("model", "sklearn HistGradientBoosting", hgb.score)

    # ---- 2. monotone constraints and calibration ---------------------------------------------------------
    record("model", "LightGBM without monotone", _lgbm(frames, y, names, monotone=False).score)
    record("calibration", "LightGBM, raw (uncalibrated)", full.raw, note="same booster, no isotonic step")
    record("calibration", "LightGBM + isotonic", full.score)

    # ---- 3. feature groups --------------------------------------------------------------------------------
    for group in F.FEATURE_GROUPS:
        kept = [n for n in F.FEATURE_NAMES if F.GROUP_OF[n] != group]
        record("drop group", f"without {group}", _lgbm(frames, y, kept).score, note=f"{len(kept)} features")

    # ---- 4. blocking: recall of each pass alone and of the union ------------------------------------------
    cand = {(int(a), int(b)): int(p) for a, b, p in zip(dev.a, dev.b, dev.passes)}
    block = blocking_report(cand, labels["dev"], PASS_BITS)

    # ---- 5. clustering: components vs consistent clustering at the shipped thresholds ---------------------
    clustering = []
    if (config.ARTIFACT_DIR).exists():
        row = conn.execute("SELECT name FROM model_version WHERE is_active").fetchone()
        if row:
            shipped = PairModel.load(config.ARTIFACT_DIR / row[0])
            th = shipped.thresholds
            s = shipped.score(dev.X)
            from .pipeline import _components_only
            comp = pairwise_prf(_components_only(dev, s, th["t_link"]).labels, labels["dev"])
            cons = pairwise_prf(cluster_frame(dev, s, th["t_link"], shipped.score, stats, t_merge=th["t_merge"]).labels,
                                labels["dev"])
            clustering = [{"method": "connected components", **{k: comp[k] for k in ("precision", "recall", "f1")}},
                          {"method": "consistent clustering (components + average linkage)",
                           **{k: cons[k] for k in ("precision", "recall", "f1")}}]
            for c in clustering:
                log(f"clustering   {c['method']:55s} P {c['precision']:.4f} R {c['recall']:.4f} F1 {c['f1']:.4f}")

    out = {"protocol": __doc__, "rows": rows, "blocking": block, "clustering": clustering}
    path = config.DOCS_DIR / "evaluation" / "ablations.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    (path.parent / "ablations.md").write_text(to_markdown(out), encoding="utf-8")
    log(f"wrote {path}")
    return out


def to_markdown(out: dict) -> str:
    lines = ["# Model comparison and ablations (dev partition)", "",
             "All rows: same blocked candidate pairs, isotonic calibration on `calib`, `t_link` chosen on dev by the best "
             "pairwise F1 of plain connected components. Higher F1 / AUC / AP is better; lower log loss / Brier / ECE is "
             "better.", "",
             "| group | variant | F1 | precision | recall | AUC | avg. precision | log loss | ECE |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in out["rows"]:
        lines.append(f"| {r['group']} | {r['name']} | {r['f1']:.4f} | {r['precision']:.4f} | {r['recall']:.4f} | "
                     f"{r['auc']:.5f} | {r['average_precision']:.5f} | {r['log_loss']:.4f} | {r['ece']:.4f} |")
    b = out["blocking"]
    lines += ["", "## Blocking", "", f"{b['records']:,} records, {b['true_pairs']:,} true pairs, {b['candidate_pairs']:,} candidate "
              f"pairs; recall **{b['recall']:.4f}**, reduction ratio {b['reduction_ratio']:.5f}.", "",
              "| pass | recall alone | precision alone |", "|---|---|---|"]
    for name, v in b["passes"].items():
        lines.append(f"| {name} | {v['recall']:.4f} | {v['precision']:.4f} |")
    if out["clustering"]:
        lines += ["", "## Clustering", "", "| method | precision | recall | F1 |", "|---|---|---|---|"]
        for c in out["clustering"]:
            lines.append(f"| {c['method']} | {c['precision']:.4f} | {c['recall']:.4f} | {c['f1']:.4f} |")
    return "\n".join(lines) + "\n"
