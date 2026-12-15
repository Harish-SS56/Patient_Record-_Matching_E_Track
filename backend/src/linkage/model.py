"""The pair model: LightGBM with monotone constraints, isotonic calibration and per-pair reasons.

The artifact is a small directory (model.txt, calibrator.json, meta.json) that the API loads at start-up.
Calibration is plain NumPy interpolation, so inference needs LightGBM and NumPy only.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import lightgbm as lgb
import numpy as np

from . import features as F

DEFAULT_PARAMS = {
    "objective": "binary",
    "metric": ["binary_logloss", "auc"],
    "learning_rate": 0.05,
    "num_leaves": 31,
    "min_data_in_leaf": 40,
    "lambda_l2": 1.0,
    "feature_fraction": 0.8,
    "bagging_fraction": 0.8,
    "bagging_freq": 1,
    "seed": 20261214,
    "deterministic": True,
    "force_row_wise": True,
    "verbosity": -1,
}


def monotone_vector(names: list[str]) -> list[int]:
    return [F.MONOTONE.get(n, 0) for n in names]


def fit_lightgbm(X: np.ndarray, y: np.ndarray, X_val: np.ndarray, y_val: np.ndarray, names: list[str], *,
                 params: dict | None = None, rounds: int = 2000, early_stopping: int = 60, threads: int = 0,
                 monotone: bool = True) -> lgb.Booster:
    p = {**DEFAULT_PARAMS, **(params or {}), "num_threads": threads}
    if monotone:
        p["monotone_constraints"] = monotone_vector(names)
    cats = [n for n in F.CATEGORICAL if n in names]
    train = lgb.Dataset(X, y, feature_name=names, categorical_feature=cats, free_raw_data=False)
    val = lgb.Dataset(X_val, y_val, feature_name=names, categorical_feature=cats, reference=train)
    return lgb.train(p, train, num_boost_round=rounds, valid_sets=[val],
                     callbacks=[lgb.early_stopping(early_stopping, first_metric_only=True, verbose=False)])


def fit_isotonic(raw: np.ndarray, y: np.ndarray) -> tuple[list[float], list[float]]:
    from sklearn.isotonic import IsotonicRegression

    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(raw, y)
    return iso.X_thresholds_.tolist(), iso.y_thresholds_.tolist()


@dataclass
class PairModel:
    booster: lgb.Booster
    iso_x: list[float]
    iso_y: list[float]
    feature_names: list[str]
    stats: F.NameStats
    thresholds: dict = field(default_factory=dict)       # {"t_link": .., "t_review_low": ..}
    name: str = "unnamed"
    metrics: dict = field(default_factory=dict)

    def columns(self) -> list[int]:
        return F.feature_columns(self.feature_names)

    def raw(self, X: np.ndarray) -> np.ndarray:
        return self.booster.predict(X[:, self.columns()])

    def calibrate(self, raw: np.ndarray) -> np.ndarray:
        if not self.iso_x:
            return raw
        return np.interp(raw, self.iso_x, self.iso_y)

    def score(self, X: np.ndarray) -> np.ndarray:
        return self.calibrate(self.raw(X))

    def contributions(self, X: np.ndarray) -> np.ndarray:
        """Per-feature contribution to the log-odds (last column is the bias)."""
        return self.booster.predict(X[:, self.columns()], pred_contrib=True)

    # -- persistence -------------------------------------------------------------------------------
    def save(self, directory: Path) -> Path:
        directory = Path(directory)
        directory.mkdir(parents=True, exist_ok=True)
        self.booster.save_model(str(directory / "model.txt"))
        (directory / "calibrator.json").write_text(json.dumps({"x": self.iso_x, "y": self.iso_y}), encoding="utf-8")
        meta = {"name": self.name, "feature_names": self.feature_names, "thresholds": self.thresholds,
                "metrics": self.metrics, "name_stats": self.stats.to_json()}
        (directory / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return directory

    @classmethod
    def load(cls, directory: Path) -> PairModel:
        directory = Path(directory)
        meta = json.loads((directory / "meta.json").read_text(encoding="utf-8"))
        cal = json.loads((directory / "calibrator.json").read_text(encoding="utf-8"))
        booster = lgb.Booster(model_file=str(directory / "model.txt"))
        return cls(booster=booster, iso_x=cal["x"], iso_y=cal["y"], feature_names=meta["feature_names"],
                   stats=F.NameStats.from_json(meta["name_stats"]), thresholds=meta["thresholds"],
                   name=meta["name"], metrics=meta.get("metrics", {}))
