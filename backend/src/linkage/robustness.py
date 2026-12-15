"""Robustness study: how does the shipped model behave when the data is noisier than the data it was built on?

For each level a harder dataset is generated (data_generation/synth/stress.py), loaded into its own database, blocked and
evaluated on its dev partition with (a) the shipped model, unchanged, and (b) a model retrained on that dataset's own
train and calib partitions. The gap between (a) and (b) is the headroom that retraining on in-distribution noise recovers.

Each stage runs as a separate `python -m linkage` process with its own DATABASE_URL, DATA_DIR and ARTIFACT_DIR, so nothing
here can touch the main database, the main data or the shipped model.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import psycopg
from psycopg import sql

from . import config

LEVELS = {
    "noise1.5": {"noise": 1.5, "lookalikes": 1.0, "seed": 7001, "label": "noise x1.5"},
    "noise2": {"noise": 2.0, "lookalikes": 1.0, "seed": 7002, "label": "noise x2"},
    "noise3": {"noise": 3.0, "lookalikes": 1.0, "seed": 7003, "label": "noise x3"},
    "hard": {"noise": 2.0, "lookalikes": 3.0, "seed": 7004, "label": "noise x2 + 3x twins/Jr-Sr/siblings"},
}
OUT = config.DOCS_DIR / "evaluation" / "robustness"


def _run(args: list[str], env: dict, log, cwd: Path | None = None) -> None:
    log(f"$ {' '.join(args[1:])}")
    r = subprocess.run(args, env={**os.environ, **env}, cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"{' '.join(args)} failed:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")


def _db_url(base: str, name: str) -> str:
    head, _, _ = base.rpartition("/")
    return f"{head}/{name}"


def run_level(name: str, *, records: int, retrain: bool, log=print) -> None:
    spec = LEVELS[name]
    base_url = config.database_url()
    work = config.BACKEND_DIR / ".cache" / "stress" / name
    art = work / "models"
    db_name = f"linkage_stress_{name.replace('.', '_')}"
    py = sys.executable
    gen_dir = config.REPO_ROOT / "data_generation"
    gen_py = gen_dir / ".venv" / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
    t0 = time.time()
    if not (work / "raw").exists():
        _run([str(gen_py if gen_py.exists() else py), "-m", "synth.stress", "--out", str(work), "--noise", str(spec["noise"]),
              "--lookalikes", str(spec["lookalikes"]), "--seed", str(spec["seed"]), "--records", str(records)], {}, log, cwd=gen_dir)
    with psycopg.connect(base_url, autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(db_name)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
    env = {"DATABASE_URL": _db_url(base_url, db_name), "DATA_DIR": str(work), "ARTIFACT_DIR": str(config.ARTIFACT_DIR)}
    cli = [py, "-m", "linkage"]
    _run(cli + ["migrate"], env, log)
    _run(cli + ["ingest", "--partitions"], env, log)
    for part in ("train", "calib", "dev"):
        _run(cli + ["block", "--partition", part], env, log)
    OUT.mkdir(parents=True, exist_ok=True)
    _run(cli + ["evaluate", "--partition", "dev", "--tag", f"{name}_shipped", "--out-dir", str(OUT)], env, log)
    if retrain:
        env_t = {**env, "ARTIFACT_DIR": str(art)}
        _run(cli + ["train"], env_t, log)
        _run(cli + ["evaluate", "--partition", "dev", "--tag", f"{name}_retrained", "--out-dir", str(OUT)], env_t, log)
    log(f"level {name} done in {time.time() - t0:.0f}s")


def summarise(log=print) -> dict:
    """Collect the per-level result files into robustness.json and a markdown table."""
    base = json.loads((config.DOCS_DIR / "evaluation" / "results_dev.json").read_text(encoding="utf-8"))
    rows = [{"level": "base", "label": "as built (seed 20261214)", "result": base, "retrained": None}]
    for name, spec in LEVELS.items():
        shipped = OUT / f"results_{name}_shipped.json"
        if not shipped.exists():
            continue
        retr = OUT / f"results_{name}_retrained.json"
        rows.append({"level": name, "label": spec["label"], "result": json.loads(shipped.read_text(encoding="utf-8")),
                     "retrained": json.loads(retr.read_text(encoding="utf-8")) if retr.exists() else None})
    table = []
    for r in rows:
        res, rt = r["result"], r["retrained"]
        table.append({
            "level": r["level"], "label": r["label"], "records": res["records"], "blocking_recall": res["blocking"]["recall"],
            "E0": res["E0_exact_match"]["f1"], "E1": res["E1_rules"]["f1"],
            "model": res["E2_model_consistent_clusters"]["f1"], "model_ci": res.get("ci", {}).get("E2_model_consistent_clusters", {}).get("f1"),
            "model_precision": res["E2_model_consistent_clusters"]["precision"], "model_recall": res["E2_model_consistent_clusters"]["recall"],
            "retrained": rt["E2_model_consistent_clusters"]["f1"] if rt else None,
            "retrained_ci": rt.get("ci", {}).get("E2_model_consistent_clusters", {}).get("f1") if rt else None,
        })
    out = {"levels": table}
    (config.DOCS_DIR / "evaluation" / "robustness.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    lines = ["# Robustness: the same pipeline on noisier data", "",
             "Pairwise F1 on each dataset's dev partition. *Shipped* is the model built on the main data, unchanged, with its "
             "thresholds; *retrained* is a model trained on that dataset's own train and calib partitions. Intervals are 95% "
             "block-bootstrap intervals. Datasets come from `data_generation/synth/stress.py` (different seeds, so no overlap with "
             "the main data).", "",
             "| data | records | blocking recall | E0 exact | E1 rules | shipped model | retrained |", "|---|---|---|---|---|---|---|"]
    def ci(v):
        return f" [{v[0]:.4f}, {v[1]:.4f}]" if v else ""

    for t in table:
        lines.append(f"| {t['label']} | {t['records']:,} | {t['blocking_recall']:.4f} | {t['E0']:.4f} | {t['E1']:.4f} | "
                     f"**{t['model']:.4f}**{ci(t['model_ci'])} | " + (f"{t['retrained']:.4f}{ci(t['retrained_ci'])}" if t['retrained'] is not None else "-") + " |")
    (config.DOCS_DIR / "evaluation" / "robustness.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    log("\n".join(lines))
    return out


def run(levels: list[str], *, records: int = 120_000, retrain: bool = True, log=print) -> dict:
    for name in levels:
        run_level(name, records=records, retrain=retrain, log=log)
    return summarise(log)
