"""Harder variants of the dataset, for robustness tests only (the main data is unchanged).

    python -m synth.stress --out /tmp/stress15 --noise 1.5 --seed 7001 --records 120000

* ``--noise k`` multiplies every per-field corruption probability by k (capped at 0.9).
* ``--lookalikes k`` multiplies the share of twin, Jr/Sr and sibling households (the source of
  confusable non-matches) and renormalises the household mix.
Entities, records and noise use the seed, so the same arguments always give the same files.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

from . import config as C
from . import generate, split


def make(out: str, *, noise: float = 1.0, lookalikes: float = 1.0, seed: int = 7001, records: int = 120_000) -> dict:
    C.SEED = seed
    C.N_RECORDS = records
    C.NOISE_BASE = {k: min(0.9, v * noise) for k, v in C.NOISE_BASE.items()}
    if lookalikes != 1.0:
        mix = dict(C.HOUSEHOLD_TYPES)
        for kind in ("twins", "jr_sr", "siblings"):
            mix[kind] = mix[kind] * lookalikes
        total = sum(mix.values())
        C.HOUSEHOLD_TYPES = {k: v / total for k, v in mix.items()}
    info = generate.run(out)
    truth_dir = Path(out) / "truth"
    with open(truth_dir / "entity_truth.csv", newline="", encoding="utf-8") as fh, \
         open(truth_dir / "split.csv", "w", newline="", encoding="utf-8") as sink:
        w = csv.writer(sink, lineterminator="\n")
        w.writerow(["source", "source_record_key", "split"])
        for row in csv.DictReader(fh):
            w.writerow([row["source"], row["source_record_key"], split.assign(row["household_id"])])
    return info


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--noise", type=float, default=1.0)
    ap.add_argument("--lookalikes", type=float, default=1.0)
    ap.add_argument("--seed", type=int, default=7001)
    ap.add_argument("--records", type=int, default=120_000)
    a = ap.parse_args()
    print(make(a.out, noise=a.noise, lookalikes=a.lookalikes, seed=a.seed, records=a.records))


if __name__ == "__main__":
    main()
