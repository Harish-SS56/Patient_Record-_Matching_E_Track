"""Score a predictions file (one entity id per record) against the ground truth, with no database and no model.

This is the check a reviewer can run on the committed `predictions/test_predictions.csv`:

    python backend/experiments/score_predictions.py predictions/test_predictions.csv --partition test --final

Pairwise precision, recall and F1 are the track's metric: a pair of records counts as predicted when both carry the same predicted
entity id, and as true when both belong to the same true entity. Only the records of the chosen partition are scored, and the file
must contain exactly those records, once each. The ground truth lives in `data/truth/` and is read here, nowhere else at serving time.

The sealed test partition needs `--final`, the same rule as `python -m linkage evaluate`. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def pairs(n: int) -> int:
    return n * (n - 1) // 2


def read_predictions(path: Path) -> dict[tuple[str, str], str]:
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    need = {"source", "source_record_key", "entity_id"}
    if not rows or not need <= set(rows[0]):
        raise SystemExit(f"{path}: expected the columns {sorted(need)}")
    out: dict[tuple[str, str], str] = {}
    for r in rows:
        key = (r["source"], r["source_record_key"])
        if key in out:
            raise SystemExit(f"{path}: record {key} appears twice")
        if not r["entity_id"].strip():
            raise SystemExit(f"{path}: record {key} has no entity id")
        out[key] = r["entity_id"]
    return out


def read_partition(truth_dir: Path, partition: str) -> dict[tuple[str, str], str]:
    """The true entity of every record in the partition."""
    with (truth_dir / "split.csv").open(newline="", encoding="utf-8") as fh:
        keys = {(r["source"], r["source_record_key"]) for r in csv.DictReader(fh) if r["split"] == partition}
    with (truth_dir / "entity_truth.csv").open(newline="", encoding="utf-8") as fh:
        return {k: r["entity_id"] for r in csv.DictReader(fh) if (k := (r["source"], r["source_record_key"])) in keys}


def score(predicted: dict[tuple[str, str], str], truth: dict[tuple[str, str], str]) -> dict:
    if set(predicted) != set(truth):
        missing, extra = len(set(truth) - set(predicted)), len(set(predicted) - set(truth))
        raise SystemExit(f"the file must hold exactly the {len(truth):,} records of the partition ({missing:,} missing, {extra:,} extra)")
    both = Counter((predicted[k], truth[k]) for k in truth)
    tp = sum(pairs(n) for n in both.values())
    n_pred = sum(pairs(n) for n in Counter(predicted.values()).values())
    n_true = sum(pairs(n) for n in Counter(truth.values()).values())
    precision = tp / n_pred if n_pred else 0.0
    recall = tp / n_true if n_true else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"records": len(truth), "predicted_entities": len(set(predicted.values())), "true_entities": len(set(truth.values())),
            "true_pairs": n_true, "predicted_pairs": n_pred, "correct_pairs": tp,
            "precision": round(precision, 6), "recall": round(recall, 6), "f1": round(f1, 6)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("predictions", type=Path, help="CSV with the columns source, source_record_key, entity_id")
    ap.add_argument("--partition", default="test", choices=["dev", "test"])
    ap.add_argument("--truth-dir", type=Path, default=ROOT / "data" / "truth")
    ap.add_argument("--final", action="store_true", help="required to score the sealed test partition")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args(argv)
    if args.partition == "test" and not args.final:
        print("the test partition is sealed; pass --final", file=sys.stderr)
        return 2
    result = score(read_predictions(args.predictions), read_partition(args.truth_dir, args.partition))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"{args.partition} partition: {result['records']:,} records, {result['true_entities']:,} true entities, "
              f"{result['predicted_entities']:,} predicted")
        print(f"pairwise precision {result['precision']:.4f}  recall {result['recall']:.4f}  F1 {result['f1']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
