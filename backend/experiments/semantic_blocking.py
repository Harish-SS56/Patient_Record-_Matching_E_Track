"""Plan stretch item: does embedding retrieval (semantic blocking) find true pairs that the SQL blocking passes miss?

Reads the dev partition of a loaded database, takes the true pairs that no blocking pass proposed, and asks two questions:
  1. For those missed pairs, how often is the partner among the top-K nearest neighbours by name, using (a) sentence embeddings
     and (b) plain string similarity (rapidfuzz WRatio, the same signal as the trigram pass)?
  2. If a kNN pass over the embeddings were added, how many extra candidate pairs would it create, and how many are true?

The joining rule from the plan: the pass enters the pipeline only if dev recall rises without lowering the precision of the
candidate set. Result and decision: docs/evaluation/semantic_blocking.md.

This is an evaluation script, so like evaluate.py it reads ground truth. It lives outside the linkage package on purpose and
needs `pip install fastembed` (not a runtime dependency).

    python backend/experiments/semantic_blocking.py [--database-url URL]
"""
from __future__ import annotations

import argparse
import collections
import itertools
import json
import sys
import time
from pathlib import Path

import numpy as np
import psycopg
from rapidfuzz import fuzz, process

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
from linkage import config, truth  # noqa: E402

MODEL = "BAAI/bge-small-en-v1.5"        # 33M parameters, 384 dimensions, runs on a laptop CPU through ONNX
KS = (1, 5, 10, 20, 50)
KNN_SETTINGS = ((5, 0.80), (10, 0.80), (10, 0.85))


def run(url: str) -> dict:
    from fastembed import TextEmbedding

    conn = psycopg.connect(url, autocommit=True)
    labels = truth.record_labels(conn, "dev")
    rows = conn.execute("SELECT record_id, given_norm, family_norm, dob, phone10, postal FROM source_record "
                        "WHERE partition = 'dev' ORDER BY record_id").fetchall()
    ids = [r[0] for r in rows]
    index = {rid: i for i, rid in enumerate(ids)}
    names = [f"{r[1] or ''} {r[2] or ''}".strip() for r in rows]
    by_id = {r[0]: r for r in rows}

    members: dict[str, list[int]] = collections.defaultdict(list)
    for rid, ent in labels.items():
        members[ent].append(rid)
    true_pairs = {pair for m in members.values() for pair in itertools.combinations(sorted(m), 2)}
    # both records in dev: a database blocked across all partitions also holds dev-to-train and dev-to-test pairs, which the dev
    # evaluation never sees (it blocks one partition at a time) and which would inflate the candidate count
    candidates = {(a, b) for a, b in conn.execute(
        "SELECT c.record_a, c.record_b FROM candidate_pair c JOIN source_record ra ON ra.record_id = c.record_a "
        "JOIN source_record rb ON rb.record_id = c.record_b WHERE ra.partition = 'dev' AND rb.partition = 'dev'").fetchall()}
    missed = sorted(true_pairs - candidates)

    started = time.perf_counter()
    emb = np.array(list(TextEmbedding(MODEL).embed(names, batch_size=256)), dtype=np.float32)
    embed_seconds = time.perf_counter() - started

    def rank(scores: np.ndarray, partner: int) -> int:
        return int((scores > scores[partner]).sum()) + 1

    emb_ranks, str_ranks = [], []
    for a, b in missed:
        x, y = index[a], index[b]
        s = emb @ emb[x]
        s[x] = -1
        emb_ranks.append(rank(s, y))
        f = process.cdist([names[x]], names, scorer=fuzz.WRatio)[0].astype(np.float32)
        f[x] = -1
        str_ranks.append(rank(f, y))
    emb_ranks, str_ranks = np.array(emb_ranks), np.array(str_ranks)

    knn = []
    for k, threshold in KNN_SETTINGS:
        added = set()
        for i in range(len(ids)):
            s = emb @ emb[i]
            s[i] = -1
            top = np.argpartition(-s, k)[:k]
            added.update((min(ids[i], ids[j]), max(ids[i], ids[j])) for j in top if s[j] >= threshold)
        new = added - candidates
        hit = new & true_pairs
        knn.append({"k": k, "min_similarity": threshold, "new_pairs": len(new), "true_new_pairs": len(hit),
                    "precision_of_new_pairs": round(len(hit) / max(len(new), 1), 5),
                    "recall_gain": round(len(hit) / len(true_pairs), 5)})
    precision_now = len(true_pairs & candidates) / len(candidates)
    profile = collections.Counter()
    for a, b in missed:
        x, y = by_id[a], by_id[b]
        profile["a date of birth is missing on at least one side"] += not (x[3] and y[3])
        profile["dates of birth are equal"] += bool(x[3] and x[3] == y[3])
        profile["phone numbers are equal"] += bool(x[4] and x[4] == y[4])
        profile["postal codes are equal"] += bool(x[5] and x[5] == y[5])
        profile["names are very similar (WRatio 85 or more)"] += fuzz.WRatio(names[index[a]], names[index[b]]) >= 85
    return {"model": MODEL, "dev_records": len(ids), "true_pairs": len(true_pairs), "candidates": len(candidates),
            "missed_true_pairs": len(missed), "missed_profile": dict(profile), "recall_now": round(1 - len(missed) / len(true_pairs), 4),
            "candidate_precision_now": round(precision_now, 4), "embed_seconds": round(embed_seconds, 1),
            "partner_within_top_k": {str(k): {"embedding": round(float(np.mean(emb_ranks <= k)), 3),
                                              "string_similarity": round(float(np.mean(str_ranks <= k)), 3)} for k in KS},
            "knn_pass": knn}


def to_markdown(r: dict) -> str:
    lines = ["# Semantic blocking: measured, not adopted", "",
             f"The plan listed embedding retrieval (pgvector) as a stretch: it would run as a second pass and \"join the pipeline only if "
             f"dev recall rises without lowering precision\". Measured on the dev partition ({r['dev_records']:,} records, "
             f"{r['true_pairs']:,} true pairs) with `{r['model']}` (33M parameters, CPU, {r['embed_seconds']} s to embed every name; "
             "no GPU or hosted model is needed).", "",
             f"The SQL passes already reach recall **{r['recall_now']}** with candidate precision {r['candidate_precision_now']}; "
             f"**{r['missed_true_pairs']}** true pairs are missed. Those are the only pairs a new pass could add.", "",
             "## Does it rank the missed partner near the top?", "",
             "Share of the missed pairs whose partner is within the K nearest neighbours of the record, by name.", "",
             "| K | sentence embedding | string similarity (rapidfuzz WRatio) |", "|---|---|---|"]
    for k, v in r["partner_within_top_k"].items():
        lines.append(f"| {k} | {v['embedding']:.1%} | {v['string_similarity']:.1%} |")
    lines += ["", "Plain string similarity retrieves the missed partner far more often than the embedding does: a name is a short "
              "string where spelling carries the signal, and a general-purpose embedding model smooths it away.", "",
              "## What would a kNN pass cost?", "",
              "| neighbours | min cosine | new candidate pairs | of which true | precision of the new pairs | recall gain |",
              "|---|---|---|---|---|---|"]
    for k in r["knn_pass"]:
        lines.append(f"| {k['k']} | {k['min_similarity']} | {k['new_pairs']:,} | {k['true_new_pairs']} | {k['precision_of_new_pairs']:.2%} | "
                     f"+{k['recall_gain']:.2%} |")
    best = max(r["knn_pass"], key=lambda k: k["true_new_pairs"])
    lines += ["", "## Decision", "",
              f"**Not adopted.** The best setting adds {best['new_pairs']:,} candidate pairs (the set has {r['candidates']:,}) to recover "
              f"{best['true_new_pairs']} true ones, a recall gain of {best['recall_gain']:.2%}; nearly all of the new pairs are different people, "
              "so candidate precision falls and the scoring model would spend its time rejecting them. That fails the plan's rule. "
              "No pgvector extension, migration or embedding dependency was added to the pipeline.", "",
              f"What the {r['missed_true_pairs']} missed pairs look like (a pair can count in several rows): "
              + "; ".join(f"{v} where {k}" for k, v in r["missed_profile"].items()) + ".", "",
              "Reproduce: `pip install fastembed`, load the data (`python -m linkage load`), block the dev partition on its own "
              "(`python -m linkage block --partition dev`; a database blocked across all partitions also holds cross-partition pairs, "
              "which the script ignores), then run `python backend/experiments/semantic_blocking.py`."]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--database-url", default=config.database_url())
    ap.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "evaluation")
    args = ap.parse_args()
    result = run(args.database_url)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "semantic_blocking.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (args.out_dir / "semantic_blocking.md").write_text(to_markdown(result), encoding="utf-8")
    print(to_markdown(result))
