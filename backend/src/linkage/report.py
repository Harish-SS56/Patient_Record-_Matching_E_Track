"""Evaluation report for one partition: blocking, baselines E0/E1, the model E2, and error analysis.

Reads ground truth through linkage.truth. The sealed test partition needs final=True so that nobody
looks at it by accident while still tuning.
"""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np
import psycopg

from . import baselines, blocking, truth
from . import features as F
from .evaluate import blocking_report, error_pairs, pairwise_prf
from .ingest import source_ids
from .model import PairModel
from .pipeline import PairFrame, _components_only, build_frame, cluster_frame, sweep_threshold
from .training import THRESHOLD_GRID


def tune_e1(conn: psycopg.Connection, stats: F.NameStats) -> float:
    """E1's threshold is chosen on dev, like the model's."""
    frame = build_frame(conn, "dev", stats, log=lambda *_: None)
    labels = truth.record_labels(conn, "dev")
    scores = baselines.rule_score(frame.X)
    curve = sweep_threshold(frame, scores, labels, lambda X: baselines.rule_score(X), stats, THRESHOLD_GRID, refine=False)
    return max(curve, key=lambda r: (r["f1"], r["t"]))["t"]


def _pair_text(R: F.Records, a: int, b: int) -> dict:
    def row(rid: int) -> dict:
        i = R.index[rid]
        return {"record_id": rid, "given": R.given[i], "family": R.family[i], "middle": R.middle[i],
                "dob": "-".join(f"{x:02d}" for x in R.dob[i]) if R.dob[i] else None, "sex": R.sex[i],
                "phone": R.phone[i], "street": R.street[i], "city": R.city[i], "postal": R.postal[i]}
    return {"a": row(a), "b": row(b)}


def error_analysis(frame: PairFrame, pred: dict[int, int], labels: dict[int, str], scores: np.ndarray,
                   tags: dict[int, dict], source_code: dict[int, str], t_link: float, examples: int = 12) -> dict:
    fp, fn = error_pairs(pred, labels)
    cand = {(a, b): s for a, b, s in zip(frame.a.tolist(), frame.b.tolist(), scores.tolist())}
    sp = lambda a, b: " / ".join(sorted((source_code[a], source_code[b])))      # noqa: E731

    # ---- false positives: which kind of lookalike did we merge? -------------------------------------------
    fp_kind = Counter()
    for a, b in fp:
        ta, tb = tags[a], tags[b]
        same_house = ta["household"] == tb["household"]
        same_name = frame.R.given[frame.R.index[a]] == frame.R.given[frame.R.index[b]] and \
            frame.R.family[frame.R.index[a]] == frame.R.family[frame.R.index[b]]
        kind = (ta["lookalike"] or "unlabelled") if same_house else "different household"
        if same_name:
            kind += " + same name"
        fp_kind[kind] += 1

    # ---- false negatives: blocking miss vs scored too low vs split by clustering ---------------------------
    fn_cause = Counter()
    fn_tags = Counter()
    for a, b in fn:
        s = cand.get((a, b))
        if s is None:
            fn_cause["not proposed by blocking"] += 1
        elif s < t_link:
            fn_cause["scored below threshold"] += 1
        else:
            fn_cause["scored above threshold but split by clustering"] += 1
        for t in set(tags[a]["noise_tags"]) | set(tags[b]["noise_tags"]):
            fn_tags[t] += 1
        if not tags[a]["noise_tags"] and not tags[b]["noise_tags"]:
            fn_tags["(no noise tag on either record)"] += 1

    # base rate of each tag across ALL true pairs, to see which noise really causes misses
    base = Counter()
    n_true = 0
    by_entity = defaultdict(list)
    for rid, e in labels.items():
        by_entity[e].append(rid)
    for members in by_entity.values():
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                n_true += 1
                a, b = members[i], members[j]
                for t in set(tags[a]["noise_tags"]) | set(tags[b]["noise_tags"]):
                    base[t] += 1
    tag_table = []
    for t, c in fn_tags.most_common(12):
        tag_table.append({"tag": t, "missed_pairs": c, "share_of_misses": c / len(fn) if fn else 0.0,
                          "miss_rate_when_present": c / base[t] if base.get(t) else None})

    by_source_fn = Counter(sp(a, b) for a, b in fn)
    by_source_fp = Counter(sp(a, b) for a, b in fp)

    def ex(pairs, kind):
        out = []
        for a, b in pairs[:examples]:
            d = _pair_text(frame.R, a, b)
            d.update({"kind": kind, "score": cand.get((a, b)),
                      "tags": sorted(set(tags[a]["noise_tags"]) | set(tags[b]["noise_tags"]))})
            out.append(d)
        return out

    # most confident mistakes first
    fp_sorted = sorted(fp, key=lambda p: -cand.get(p, 0.0))
    fn_sorted = sorted(fn, key=lambda p: -cand.get(p, 0.0))
    return {
        "false_positive_pairs": len(fp), "false_negative_pairs": len(fn), "true_pairs": n_true,
        "fp_by_lookalike": dict(fp_kind.most_common()), "fn_by_cause": dict(fn_cause.most_common()),
        "fn_by_noise_tag": tag_table, "fn_by_source_pair": dict(by_source_fn.most_common()),
        "fp_by_source_pair": dict(by_source_fp.most_common()),
        "fp_examples": ex(fp_sorted, "false positive"), "fn_examples": ex(fn_sorted, "false negative"),
    }


def evaluate_partition(conn: psycopg.Connection, model: PairModel, partition: str, *, final: bool = False,
                       log=print) -> dict:
    if partition == "test" and not final:
        raise PermissionError("the test partition is sealed; pass --final to score it once")
    stats = model.stats
    frame = build_frame(conn, partition, stats, log=log)
    labels = truth.record_labels(conn, partition)
    tags = truth.record_tags(conn, partition)
    sid_code = {sid: code for code, sid in source_ids(conn).items()}
    source_code = {rid: sid_code[frame.R.source[i]] for rid, i in frame.R.index.items()}

    out: dict = {"partition": partition, "model": model.name, "thresholds": model.thresholds,
                 "records": len(frame.R), "candidate_pairs": len(frame)}
    out["blocking"] = blocking_report({(a, b): p for a, b, p in zip(frame.a.tolist(), frame.b.tolist(), frame.passes.tolist())},
                                      labels, blocking.PASS_BITS)

    out["E0_exact_match"] = pairwise_prf(baselines.e0_groups(frame.R), labels)

    t_e1 = tune_e1(conn, stats)
    s1 = baselines.rule_score(frame.X)
    out["E1_rules"] = {**pairwise_prf(_components_only(frame, s1, t_e1).labels, labels), "threshold": t_e1}

    scores = model.score(frame.X)
    t = model.thresholds["t_link"]
    cl = cluster_frame(frame, scores, t, model.score, stats, t_merge=model.thresholds.get("t_merge"))
    out["E2_model_components_only"] = pairwise_prf(_components_only(frame, scores, t).labels, labels)
    out["E2_model_consistent_clusters"] = {**pairwise_prf(cl.labels, labels), "threshold": t,
                                           "components_split": len(cl.split_components),
                                           "components_over_25": len(cl.big_components)}
    y = np.fromiter((1 if labels[a] == labels[b] else 0 for a, b in zip(frame.a.tolist(), frame.b.tolist())), dtype=np.int8)
    pred_pair = scores >= t
    tp = int((pred_pair & (y == 1)).sum())
    out["pair_level"] = {"positives": int(y.sum()), "predicted_positive": int(pred_pair.sum()), "true_positive": tp,
                         "precision": tp / max(1, int(pred_pair.sum())), "recall": tp / max(1, int(y.sum()))}
    out["error_analysis"] = error_analysis(frame, cl.labels, labels, scores, tags, source_code, t)
    return out


def _rec_text(r: dict) -> str:
    name = " ".join(x for x in (r.get("given"), r.get("middle"), r.get("family")) if x) or "(no name)"
    rest = [r.get("dob"), r.get("sex"), r.get("phone"), ", ".join(x for x in (r.get("street"), r.get("city")) if x)]
    return f"{name}; " + "; ".join(str(x) for x in rest if x)


def to_markdown(res: dict) -> str:
    """The evaluation result as a readable page (headline numbers, error taxonomy, worst mistakes)."""
    ea, b = res["error_analysis"], res["blocking"]
    L = [f"# Evaluation and error analysis: {res['partition']} partition", "",
         f"Model `{res['model']}`; thresholds {res['thresholds']}. {res['records']:,} records, {res['candidate_pairs']:,} "
         "candidate pairs. Metric: pairwise precision / recall / F1 over record pairs (see docs/evaluation/README.md).", "",
         "## Headline", "", "| method | precision | recall | F1 |", "|---|---|---|---|"]
    for key, label in (("E0_exact_match", "E0 exact match on given name + family name + date of birth"),
                       ("E1_rules", "E1 hand-weighted similarity rules"),
                       ("E2_model_components_only", "Model, connected components"),
                       ("E2_model_consistent_clusters", "Model + consistent clustering (shipped)")):
        m = res[key]
        L.append(f"| {label} | {m['precision']:.4f} | {m['recall']:.4f} | **{m['f1']:.4f}** |")
    L += ["", "## Blocking", "",
          f"Recall of the candidate set: **{b['recall']:.4f}** ({b['true_pairs']:,} true pairs, {b['candidate_pairs']:,} candidates, "
          f"reduction ratio {b['reduction_ratio']:.5f}).", "", "| pass | pairs | recall alone | precision alone | found only by this pass |",
          "|---|---|---|---|---|"]
    for name, v in b["passes"].items():
        L.append(f"| {name} | {v['pairs']:,} | {v['recall']:.4f} | {v['precision']:.4f} | {v['only_this_pass']:,} |")
    L += ["", "## What the model gets wrong", "",
          f"{ea['false_positive_pairs']} false-positive pairs and {ea['false_negative_pairs']} false-negative pairs, out of "
          f"{ea['true_pairs']:,} true pairs.", "", "### False positives: who gets merged by mistake", ""]
    L += [f"* **{k}**: {v}" for k, v in ea["fp_by_lookalike"].items()] or ["* none"]
    L += ["", "### False negatives: why a true pair was missed", ""]
    L += [f"* **{k}**: {v}" for k, v in ea["fn_by_cause"].items()] or ["* none"]
    L += ["", "### Which kinds of noise sit behind the misses", "",
          "`miss rate` is the share of true pairs carrying that noise tag that were missed.", "",
          "| noise tag | missed pairs | share of all misses | miss rate when present |", "|---|---|---|---|"]
    for t in ea["fn_by_noise_tag"]:
        L.append(f"| {t['tag']} | {t['missed_pairs']} | {t['share_of_misses']:.0%} | {t['miss_rate_when_present']:.2%} |")
    L += ["", "### By source pair", "", "| source pair | missed pairs | wrongly merged pairs |", "|---|---|---|"]
    pairs = sorted(set(ea["fn_by_source_pair"]) | set(ea["fp_by_source_pair"]))
    for p in sorted(pairs, key=lambda p: -(ea["fn_by_source_pair"].get(p, 0) + ea["fp_by_source_pair"].get(p, 0))):
        L.append(f"| {p} | {ea['fn_by_source_pair'].get(p, 0)} | {ea['fp_by_source_pair'].get(p, 0)} |")
    for title, key in (("Most confident false positives", "fp_examples"), ("Highest-scoring false negatives", "fn_examples")):
        L += ["", f"### {title}", ""]
        for e in ea[key][:6]:
            L += [f"* score {e['score']:.3f}, noise: {', '.join(e['tags']) or 'none'}", f"  * A: {_rec_text(e['a'])}",
                  f"  * B: {_rec_text(e['b'])}"]
    return "\n".join(L) + "\n"


def compare_incremental_vs_batch(
    conn: psycopg.Connection,
    model: PairModel,
    partition: str,
    *,
    final: bool = False,
    include_kickoff: bool = True,
) -> dict:
    """Compare current incremental entity links stored in the DB against a full batch re-cluster."""
    import time

    if partition == "test" and not final:
        raise PermissionError("the test partition is sealed; pass --final to score it once")
    labels = truth.record_labels(conn, partition, include_kickoff=include_kickoff)
    inc_rows = conn.execute(
        "SELECT r.record_id, l.entity_id FROM source_record r "
        "JOIN record_entity_link l ON l.record_id = r.record_id AND l.is_current "
        "WHERE r.partition = %s",
        (partition,),
    ).fetchall()
    inc_pred = dict(inc_rows)
    inc_metrics = pairwise_prf(inc_pred, labels)

    t0 = time.perf_counter()
    blocking_stats = blocking.generate_candidates(conn, partition, log=lambda *_: None)
    frame = build_frame(conn, partition, model.stats, cache=False, log=lambda *_: None)
    scores = model.score(frame.X)
    cl = cluster_frame(frame, scores, model.thresholds["t_link"], model.score, model.stats,
                       t_merge=model.thresholds.get("t_merge"))
    batch_seconds = round(time.perf_counter() - t0, 3)
    batch_metrics = pairwise_prf(cl.labels, labels)

    return {
        "partition": partition,
        "records": len(labels),
        "incremental": inc_metrics,
        "full_rerun": {**batch_metrics, "seconds": batch_seconds, "candidate_pairs": blocking_stats["candidate_pairs"]},
    }
