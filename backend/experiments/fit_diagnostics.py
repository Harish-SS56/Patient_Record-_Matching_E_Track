"""Is the pair model over- or underfitted, and does any input leak? Measured, on the train, calib and dev partitions only.

1. The shipped model on each partition (pair level): a large train-to-dev gap would mean overfitting, low scores everywhere underfitting.
2. Name-frequency check: the frozen name counts include every record, the dev records among them, and a record's own name counts
   at least once. Dev is rescored with counts taken from train + calib only (dev names unseen, as a sealed set would be).
3. Learning curve: retrain on a fraction of the train pairs, score dev. A curve that is flat at the right means more data would not help.
4. Capacity sweep: retrain with more and fewer leaves. If a smaller model matches the shipped one it is not underfitted; if a larger
   one is no better it is not underfitted either, and any gain from a larger one that dev does not confirm would be overfitting.
5. Threshold flatness: dev F1 after clustering across a range of link thresholds. The threshold was chosen on dev, so the width of
   the flat top bounds how optimistic the dev score can be because of that choice.

The sealed test partition is never read. Run on a database where train, calib and dev are blocked on their own:

    python backend/experiments/fit_diagnostics.py [--database-url URL] [--out-dir docs/evaluation]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import psycopg

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
from linkage import config, training, truth  # noqa: E402
from linkage import features as F  # noqa: E402
from linkage.evaluate import pairwise_prf  # noqa: E402
from linkage.model import fit_isotonic, fit_lightgbm  # noqa: E402
from linkage.pipeline import build_frame, cluster_frame, sweep_threshold  # noqa: E402
from linkage.training import pair_labels  # noqa: E402

FRACTIONS = (0.02, 0.05, 0.10, 0.25, 0.50, 1.0)
LEAVES = (3, 7, 15, 31, 63, 127)
THRESHOLDS = (0.30, 0.40, 0.50, 0.56, 0.60, 0.70, 0.80, 0.90)
EPS = 1e-6


def _ece(y: np.ndarray, p: np.ndarray, bins: int = 15) -> float:
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    return float(sum(abs(y[idx == b].mean() - p[idx == b].mean()) * (idx == b).mean() for b in range(bins) if (idx == b).any()))


def pair_metrics(y: np.ndarray, p: np.ndarray, t: float) -> dict:
    from sklearn.metrics import average_precision_score, roc_auc_score

    q = np.clip(p, EPS, 1 - EPS)
    tp = int(((p >= t) & (y == 1)).sum())
    fp = int(((p >= t) & (y == 0)).sum())
    fn = int(((p < t) & (y == 1)).sum())
    prec, rec = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    return {"pairs": int(len(y)), "positives": int(y.sum()), "auc": float(roc_auc_score(y, p)), "average_precision": float(average_precision_score(y, p)),
            "log_loss": float(-(y * np.log(q) + (1 - y) * np.log(1 - q)).mean()), "brier": float(((p - y) ** 2).mean()), "ece": _ece(y, p),
            "precision": prec, "recall": rec, "f1": 2 * prec * rec / max(prec + rec, 1e-12), "errors": fp + fn}


def _refit(X_tr, y_tr, X_cal, y_cal, X_dev, y_dev, names, params=None) -> dict:
    t0 = time.time()
    booster = fit_lightgbm(X_tr, y_tr, X_cal, y_cal, names, params=params)
    raw = lambda X: booster.predict(X, num_iteration=booster.best_iteration)      # noqa: E731
    ix, iy = fit_isotonic(raw(X_cal), y_cal)
    cal = lambda X: np.interp(raw(X), ix, iy)                                       # noqa: E731
    return {"trees": int(booster.best_iteration), "seconds": round(time.time() - t0, 1),
            "train": pair_metrics(y_tr, cal(X_tr), 0.56), "dev": pair_metrics(y_dev, cal(X_dev), 0.56)}


def run(url: str, log=print) -> dict:
    conn = psycopg.connect(url, autocommit=True)
    training.ensure_active_model(conn)
    model = training.load_active_model(conn)
    t_link = model.thresholds["t_link"]
    stats = model.stats
    names = model.feature_names
    cols = F.feature_columns(names)
    frames = {p: build_frame(conn, p, stats, log=log) for p in ("train", "calib", "dev")}
    labels = {p: truth.record_labels(conn, p) for p in frames}
    y = {p: pair_labels(frames[p], labels[p]) for p in frames}
    out: dict = {"model": model.name, "t_link": t_link, "candidate_pairs": {p: len(frames[p]) for p in frames}}

    log("1. shipped model per partition")
    out["partitions"] = {p: pair_metrics(y[p], model.score(frames[p].X), t_link) for p in frames}

    log("2. name frequencies without the dev records")
    def counts(parts: tuple[str, ...]) -> F.NameStats:
        g = dict(conn.execute("SELECT given_norm, count(*) FROM source_record WHERE given_norm IS NOT NULL AND partition = ANY(%s) GROUP BY 1",
                              (list(parts),)).fetchall())
        f = dict(conn.execute("SELECT family_norm, count(*) FROM source_record WHERE family_norm IS NOT NULL AND partition = ANY(%s) GROUP BY 1",
                              (list(parts),)).fetchall())
        return F.NameStats(g, f)
    out["name_frequency_check"] = {}
    for label, st in (("counts over all records (shipped)", stats), ("counts from train + calib only (dev names unseen)", counts(("train", "calib")))):
        fr = build_frame(conn, "dev", st, log=log)
        sc = model.score(fr.X)
        res = cluster_frame(fr, sc, t_link, model.score, st, t_merge=model.thresholds["t_merge"])
        m = pairwise_prf(res.labels, labels["dev"])
        out["name_frequency_check"][label] = {**{k: m[k] for k in ("precision", "recall", "f1")},
                                              "pair_average_precision": pair_metrics(y["dev"], sc, t_link)["average_precision"]}

    log("3. learning curve")
    rng = np.random.default_rng(20261215)
    order = rng.permutation(len(y["train"]))
    X_tr, X_cal, X_dev = (frames[p].X[:, cols] for p in ("train", "calib", "dev"))
    out["learning_curve"] = []
    for frac in FRACTIONS:
        idx = np.sort(order[: max(int(len(order) * frac), 1000)])
        r = _refit(X_tr[idx], y["train"][idx], X_cal, y["calib"], X_dev, y["dev"], names)
        out["learning_curve"].append({"fraction": frac, "train_pairs": int(len(idx)), **r})
        log(f"   {frac:.0%}: dev AP {r['dev']['average_precision']:.5f} train AP {r['train']['average_precision']:.5f} ({r['trees']} trees)")

    log("4. capacity sweep")
    out["capacity"] = []
    for leaves in LEAVES:
        r = _refit(X_tr, y["train"], X_cal, y["calib"], X_dev, y["dev"], names, params={"num_leaves": leaves})
        out["capacity"].append({"num_leaves": leaves, **r})
        log(f"   {leaves} leaves: dev AP {r['dev']['average_precision']:.5f} logloss {r['dev']['log_loss']:.5f} ({r['trees']} trees)")

    log("5. threshold flatness (dev, after clustering)")
    curve = sweep_threshold(frames["dev"], model.score(frames["dev"].X), labels["dev"], model.score, stats, list(THRESHOLDS), refine=True)
    out["threshold_curve"] = [{k: c[k] for k in ("t", "precision", "recall", "f1")} for c in curve]
    return out


def _f(x: float, n: int = 4) -> str:
    return f"{x:.{n}f}"


def _d(x: float, n: int = 4) -> str:
    """A signed difference; a difference that rounds to zero is written 0 rather than -0.0000."""
    return f"{0:.{n}f}" if round(abs(x), n) == 0 else f"{x:+.{n}f}"


def to_markdown(r: dict) -> str:
    L = ["# Over- and underfitting diagnostics", "",
         f"Shipped model `{r['model']}` (link threshold {r['t_link']}). Candidate pairs per partition, all blocked with B1 to B11: "
         + ", ".join(f"{p} {n:,}" for p, n in r["candidate_pairs"].items()) + ". "
         "Only the train, calib and dev partitions are read; the sealed test partition is not. `experiments/fit_diagnostics.py` reproduces every number.", "",
         "**Read this first.** The shipped model was trained on the candidate pairs that existed before blocking passes B10 and B11 were added "
         "(615,476 train pairs; those passes later added about 3,000 dev pairs and 18,000 train pairs). It scores the larger sets in production and in "
         "every number below, so train, calib and dev here are all slightly outside what it was fitted on. The learning curve and capacity sweep "
         "retrain on the current candidates.", "",
         "## 1. The shipped model on each partition (pair level)", "",
         "`train` is what the model was fitted on, `calib` chose the number of trees and fitted the calibration, `dev` chose the two thresholds. "
         "All three are disjoint in entities.", "",
         "| partition | pairs | true pairs | AUC | average precision | log loss | Brier | calibration error | pair F1 at threshold | errors at threshold |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for p, m in r["partitions"].items():
        L.append(f"| {p} | {m['pairs']:,} | {m['positives']:,} | {_f(m['auc'], 5)} | {_f(m['average_precision'], 5)} | {_f(m['log_loss'], 5)} | "
                 f"{_f(m['brier'], 5)} | {_f(m['ece'], 5)} | {_f(m['f1'])} | {m['errors']:,} |")
    tr, dv = r["partitions"]["train"], r["partitions"]["dev"]
    nf = r["name_frequency_check"]
    shipped, unseen = list(nf.values())
    L += ["", f"Train minus dev: average precision {_d(tr['average_precision'] - dv['average_precision'], 5)}, pair F1 {_d(tr['f1'] - dv['f1'])}, "
          f"log loss {_d(tr['log_loss'] - dv['log_loss'], 5)}.", "",
          "## 2. Name frequencies: does counting the dev names help the dev score?", "",
          "The rarity features use name counts taken over every record, so a name that occurs once in the data (a typo) counts once, and a record "
          "the model has never seen would count zero. Dev is scored twice: with the shipped counts, and with counts from train and calib only.", "",
          "| name counts | precision | recall | F1 after clustering | average precision (pairs) |", "|---|---|---|---|---|"]
    for k, m in r["name_frequency_check"].items():
        L.append(f"| {k} | {_f(m['precision'])} | {_f(m['recall'])} | {_f(m['f1'])} | {_f(m['pair_average_precision'], 5)} |")
    L += ["", f"With the dev names left out of the counts, F1 after clustering is {_f(unseen['f1'])} instead of {_f(shipped['f1'])} "
          f"({_d(unseen['f1'] - shipped['f1'])}; precision {_d(unseen['precision'] - shipped['precision'])}, recall {_d(unseen['recall'] - shipped['recall'])}). "
          "The counts are frozen in the model at training time and cover every record then in the database, so the dev and rehearsal-test partitions "
          "were counted in them. A sealed set loaded later is not, which is the second row: read the sealed-set result against that figure, not the first. "
          "Fixing it properly means leave-one-out counts in the feature and a retrain; the effect is small enough that it was not done.", "",
          "## 3. Learning curve: retrain on a fraction of the train pairs", "",
          "| share of train pairs | pairs | trees | train AP | dev AP | train log loss | dev log loss | dev pair F1 |", "|---|---|---|---|---|---|---|---|"]
    for e in r["learning_curve"]:
        L.append(f"| {e['fraction']:.0%} | {e['train_pairs']:,} | {e['trees']} | {_f(e['train']['average_precision'], 5)} | {_f(e['dev']['average_precision'], 5)} | "
                 f"{_f(e['train']['log_loss'], 5)} | {_f(e['dev']['log_loss'], 5)} | {_f(e['dev']['f1'])} |")
    lc = r["learning_curve"]
    L += ["", f"Going from {lc[-2]['fraction']:.0%} to {lc[-1]['fraction']:.0%} of the train pairs moves dev average precision by "
          f"{_d(lc[-1]['dev']['average_precision'] - lc[-2]['dev']['average_precision'], 5)} and dev pair F1 by {_d(lc[-1]['dev']['f1'] - lc[-2]['dev']['f1'])}.", "",
          "## 4. Capacity sweep: retrain with more and fewer leaves per tree", "",
          "| leaves | trees | train AP | dev AP | train log loss | dev log loss | dev pair F1 |", "|---|---|---|---|---|---|---|"]
    for e in r["capacity"]:
        mark = " (shipped)" if e["num_leaves"] == 31 else ""
        L.append(f"| {e['num_leaves']}{mark} | {e['trees']} | {_f(e['train']['average_precision'], 5)} | {_f(e['dev']['average_precision'], 5)} | "
                 f"{_f(e['train']['log_loss'], 5)} | {_f(e['dev']['log_loss'], 5)} | {_f(e['dev']['f1'])} |")
    L += ["", "## 5. Threshold flatness (dev, pairwise after consistent clustering)", "", "| link threshold | precision | recall | F1 |", "|---|---|---|---|"]
    for c in r["threshold_curve"]:
        L.append(f"| {c['t']} | {_f(c['precision'])} | {_f(c['recall'])} | {_f(c['f1'])} |")
    f1s = [c["f1"] for c in r["threshold_curve"]]
    L += ["", f"Across thresholds {r['threshold_curve'][0]['t']} to {r['threshold_curve'][-1]['t']} dev F1 ranges from {_f(min(f1s))} to {_f(max(f1s))}. "
          "The shipped threshold was picked as the best of a finer grid on this same partition, so the dev score is the maximum of a curve; "
          "the spread above is the most that choice could have flattered it.", ""]
    return "\n".join(L)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--database-url", default=config.database_url())
    ap.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "evaluation")
    args = ap.parse_args()
    result = run(args.database_url)
    text = to_markdown(result)
    print(text)
    (args.out_dir / "fit_diagnostics.md").write_text(text, encoding="utf-8")
    (args.out_dir / "fit_diagnostics.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
