"""Entity-disjoint dev / sealed-test / bulk split.

    python -m synth.split --data data

The rule is a pure function of (seed, household_id): no labels, no model, no peeking. Splitting by
household keeps twins and family members on the same side, so hard negatives exist inside both
dev and test. Because the rule is deterministic it can be committed before any modelling and
re-run by anyone to get the identical split.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

from . import config as C


def bucket(group_id: str, seed: int = C.SEED) -> float:
    h = hashlib.sha256(f"{seed}:{group_id}".encode()).digest()
    return int.from_bytes(h[:8], "big") / 2**64


def assign(group_id: str, seed: int = C.SEED) -> str:
    b = bucket(group_id, seed)
    if b < C.SPLIT_DEV_BELOW:
        return "dev"
    return "test" if b < C.SPLIT_TEST_BELOW else "bulk"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="../data")
    args = ap.parse_args()
    truth = Path(args.data) / "truth"
    counts, entities = {}, {}
    with open(truth / "entity_truth.csv", newline="", encoding="utf-8") as fh, \
         open(truth / "split.csv", "w", newline="", encoding="utf-8") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(["source", "source_record_key", "split"])
        for row in csv.DictReader(fh):
            s = assign(row["household_id"])
            w.writerow([row["source"], row["source_record_key"], s])
            counts[s] = counts.get(s, 0) + 1
            entities.setdefault(s, set()).add(row["entity_id"])
    print({s: {"records": counts[s], "entities": len(entities[s])} for s in sorted(counts)})


if __name__ == "__main__":
    main()
