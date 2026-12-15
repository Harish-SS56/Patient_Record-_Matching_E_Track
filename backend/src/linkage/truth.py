"""The ONLY module that reads the ground-truth files (data/truth/*).

Rules, enforced by tests/test_truth_isolation.py:
  * nothing on the matching path (normalise, blocking, features at inference, cluster, incremental,
    api) imports this module;
  * training reads labels for the training partitions only;
  * evaluation reads labels for the partition it is scoring;
  * the sealed test partition is only scored with `evaluate --final`.
"""
from __future__ import annotations

import csv
import hashlib
from pathlib import Path

from . import config

CALIB_FRACTION = 0.20      # share of the bulk households held out to calibrate and early-stop the model


def _truth_dir(data_dir: Path | None) -> Path:
    return Path(data_dir or config.DATA_DIR) / "truth"


def _bucket(text: str) -> float:
    h = hashlib.sha256(text.encode("utf-8")).hexdigest()
    return int(h[:12], 16) / float(16 ** 12)


def load_truth_rows(data_dir: Path | None = None, *, include_kickoff: bool = False) -> dict[tuple[str, str], dict]:
    """(source, key) -> row of entity_truth.csv (and optionally kickoff_truth.csv)."""
    path = _truth_dir(data_dir) / "entity_truth.csv"
    with path.open(newline="", encoding="utf-8") as fh:
        rows = {(r["source"], r["source_record_key"]): r for r in csv.DictReader(fh)}
    if include_kickoff:
        kpath = _truth_dir(data_dir) / "kickoff_truth.csv"
        if kpath.exists():
            with kpath.open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    rows[(r["source"], r["source_record_key"])] = r
    return rows


def load_partitions(data_dir: Path | None = None, *, include_kickoff: bool = False) -> dict[tuple[str, str], str]:
    """(source, key) -> 'dev' | 'test' | 'train' | 'calib'. Bulk households are split train/calib by hash."""
    split_path = _truth_dir(data_dir) / "split.csv"
    truth = load_truth_rows(data_dir, include_kickoff=include_kickoff)
    out: dict[tuple[str, str], str] = {}
    paths = [split_path]
    if include_kickoff:
        k_split = _truth_dir(data_dir) / "kickoff_split.csv"
        if k_split.exists():
            paths.append(k_split)
    for p in paths:
        with p.open(newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                k = (r["source"], r["source_record_key"])
                part = r["split"]
                if part == "bulk":
                    hh = truth[k]["household_id"]
                    part = "calib" if _bucket(f"calib|{hh}") < CALIB_FRACTION else "train"
                out[k] = part
    return out


def load_entities(data_dir: Path | None = None, *, include_kickoff: bool = False) -> dict[tuple[str, str], str]:
    return {k: r["entity_id"] for k, r in load_truth_rows(data_dir, include_kickoff=include_kickoff).items()}


def record_labels(conn, partition: str, data_dir: Path | None = None, *, include_kickoff: bool = False) -> dict[int, str]:
    """record_id -> true entity id for the records of one partition (labels for training / scoring)."""
    ents = load_entities(data_dir, include_kickoff=include_kickoff)
    rows = conn.execute(
        "SELECT r.record_id, s.code, r.source_record_key FROM source_record r "
        "JOIN source_system s USING (source_system_id) WHERE r.partition = %s", (partition,)).fetchall()
    return {rid: ents[(code, key)] for rid, code, key in rows if (code, key) in ents}


def record_tags(conn, partition: str, data_dir: Path | None = None) -> dict[int, dict]:
    """record_id -> {noise_tags, lookalike, relation, locale} for error analysis."""
    truth = load_truth_rows(data_dir)
    rows = conn.execute(
        "SELECT r.record_id, s.code, r.source_record_key FROM source_record r "
        "JOIN source_system s USING (source_system_id) WHERE r.partition = %s", (partition,)).fetchall()
    out = {}
    for rid, code, key in rows:
        t = truth[(code, key)]
        out[rid] = {"noise_tags": [x for x in t["noise_tags"].split(";") if x] if t["noise_tags"] else [],
                    "lookalike": t["lookalike"], "relation": t["relation"], "locale": t["locale"],
                    "source": code, "household": t["household_id"]}
    return out
