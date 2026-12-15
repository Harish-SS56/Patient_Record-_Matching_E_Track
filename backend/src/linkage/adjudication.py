"""Does the language-model copilot help? An offline experiment on the dev partition, scored against ground truth.

For every pair the model is unsure about (the review band), the copilot gives a verdict in several variants:
  * blind: the copilot sees only the two records, never the matching model's score
  * informed: it also sees the model's score and reasons
and these are compared with what the model alone would say. Pairs the copilot answers "unsure" count as abstentions.
A second experiment applies the verdicts as must-link / cannot-link constraints and measures the pairwise F1 that would
result, to show both the upside and the cost of trusting the language model.

The language model is never on the scoring path: the sealed-test predictions come from the matching model alone. This
experiment only measures whether advice to human reviewers is worth having.
"""
from __future__ import annotations

import json
import random
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import psycopg

from . import config, db, truth
from .assistant import copilot, llm
from .evaluate import pairwise_prf
from .model import PairModel
from .pipeline import build_frame, cluster_frame

# name, language model, shown the model score, reasoning effort, pairs (None = whole band). One set per provider: a Groq
# run measures Groq's models, and writes its own report next to the Anthropic one instead of replacing it.
VARIANTS_BY_PROVIDER = {
    "anthropic": [
        {"name": "haiku_blind", "llm": "claude-haiku-5-5", "informed": False, "effort": "low", "sample": None},
        {"name": "haiku_informed", "llm": "claude-haiku-5-5", "informed": True, "effort": "low", "sample": None},
        {"name": "opus_blind", "llm": "claude-opus-5-5", "informed": False, "effort": "medium", "sample": None},
        {"name": "opus_informed", "llm": "claude-opus-5-5", "informed": True, "effort": "medium", "sample": None},
    ],
    "groq": [
        {"name": "gptoss120_blind", "llm": "openai/gpt-oss-120b", "informed": False, "effort": "medium", "sample": None},
        {"name": "gptoss120_informed", "llm": "openai/gpt-oss-120b", "informed": True, "effort": "medium", "sample": None},
        {"name": "gptoss20_blind", "llm": "openai/gpt-oss-20b", "informed": False, "effort": "medium", "sample": None},
    ],
}
VARIANTS = VARIANTS_BY_PROVIDER[config.llm_provider()]


def _ask(url: str, model: PairModel, variant: dict, a: int, b: int) -> dict:
    try:
        with db.connect(url, autocommit=True) as conn:
            out = copilot.suggest(conn, model, a, b, with_model_score=variant["informed"], origin="experiment",
                                  llm_model=variant["llm"], effort=variant["effort"])
        return {"verdict": out["verdict"], "confidence": out["confidence"]}
    except (llm.AssistantUnavailable, LookupError, psycopg.Error) as exc:
        return {"verdict": "error", "confidence": "low", "error": str(exc)[:120]}


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    """95% Wilson interval for a proportion."""
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [round(max(0.0, centre - half), 4), round(min(1.0, centre + half), 4)]


def _score(items: list[dict]) -> dict:
    """Accuracy of verdicts against the truth for a list of {verdict, confidence, truth: bool}."""
    answered = [i for i in items if i["verdict"] in ("same", "different")]
    right = [i for i in answered if (i["verdict"] == "same") == i["truth"]]
    hi = [i for i in answered if i["confidence"] == "high"]
    hi_right = [i for i in hi if (i["verdict"] == "same") == i["truth"]]
    tp = sum(1 for i in answered if i["verdict"] == "same" and i["truth"])
    fp = sum(1 for i in answered if i["verdict"] == "same" and not i["truth"])
    fn = sum(1 for i in answered if i["verdict"] == "different" and i["truth"])
    tn = sum(1 for i in answered if i["verdict"] == "different" and not i["truth"])
    return {"pairs": len(items), "answered": len(answered), "unsure": sum(1 for i in items if i["verdict"] == "unsure"),
            "errors": sum(1 for i in items if i["verdict"] == "error"),
            "coverage": round(len(answered) / max(1, len(items) - sum(1 for i in items if i["verdict"] == "error")), 4), "accuracy_when_answered": round(len(right) / max(1, len(answered)), 4),
            "accuracy_ci": wilson(len(right), len(answered)),
            "high_confidence": len(hi), "accuracy_high_confidence": round(len(hi_right) / max(1, len(hi)), 4),
            "confusion": {"same_and_truly_same": tp, "same_but_different": fp, "different_but_truly_same": fn,
                          "different_and_truly_different": tn}}


def run(conn: psycopg.Connection, model: PairModel, *, partition: str = "dev", url: str | None = None, workers: int = 8,
        seed: int = 17, log=print) -> dict:
    url = url or config.database_url()
    frame = build_frame(conn, partition, model.stats, log=log)
    labels = truth.record_labels(conn, partition)
    scores = model.score(frame.X)
    t = model.thresholds
    lo, hi = t["t_review_low"], t["t_review_high"]
    band = np.where((scores >= lo) & (scores < hi))[0]
    pairs = [(int(frame.a[i]), int(frame.b[i]), float(scores[i])) for i in band]
    truth_of = {(a, b): labels[a] == labels[b] for a, b, _ in pairs}
    log(f"{len(pairs)} pairs in the review band [{lo}, {hi}); {sum(truth_of.values())} are truly the same person")

    model_only = [{"verdict": "same" if s >= t["t_link"] else "different", "confidence": "high", "truth": truth_of[(a, b)]}
                  for a, b, s in pairs]
    best_cut = max((sum((s >= c) == truth_of[(a, b)] for a, b, s in pairs), c) for c in np.linspace(lo, hi, 60))
    results: dict = {"band": [lo, hi], "pairs_in_band": len(pairs), "truly_same_in_band": sum(truth_of.values()),
                     "model_only": {**_score(model_only), "rule": f"score >= t_link ({t['t_link']})"},
                     "model_only_best_cutoff_in_hindsight": {"accuracy": round(best_cut[0] / len(pairs), 4), "cutoff": round(float(best_cut[1]), 3)},
                     "variants": {}}
    verdicts: dict[str, dict] = {}
    rng = random.Random(seed)
    for v in VARIANTS:
        chosen = pairs if v["sample"] is None else rng.sample(pairs, min(v["sample"], len(pairs)))
        log(f"asking {v['llm']} ({v['name']}) about {len(chosen)} pairs")
        with ThreadPoolExecutor(workers) as pool:
            got = list(pool.map(lambda p, v=v: _ask(url, model, v, p[0], p[1]), chosen))
        rows = [{**g, "truth": truth_of[(a, b)], "model_score": s, "pair": (a, b)} for (a, b, s), g in zip(chosen, got)]
        verdicts[v["name"]] = {r["pair"]: r for r in rows}
        same_subset = [{**m} for m, (a, b, s) in zip(model_only, pairs) if (a, b) in verdicts[v["name"]]]
        results["variants"][v["name"]] = {**{k: v[k] for k in ("llm", "informed", "effort")}, **_score(rows),
                                          "model_only_on_same_pairs": _score(same_subset)["accuracy_when_answered"],
                                          "error_samples": sorted({r["error"] for r in rows if r.get("error")})[:3]}
        log(f"  {v['name']}: {results['variants'][v['name']]['accuracy_when_answered']:.3f} accurate on "
            f"{results['variants'][v['name']]['answered']} answered")

    # effect on pairwise F1 if the verdicts were applied automatically (they are not: a human decides in the product)
    cache: dict = {}

    def f1_with(decisions: dict[tuple[int, int], str]) -> dict:
        ml = [p for p, d in decisions.items() if d == "same"]
        cl = [p for p, d in decisions.items() if d == "different"]
        res = cluster_frame(frame, scores, t["t_link"], model.score, model.stats, t_merge=t.get("t_merge"), must_link=ml,
                            cannot_link=cl, rescore_cache=cache)
        m = pairwise_prf(res.labels, labels)
        return {k: round(m[k], 5) for k in ("precision", "recall", "f1")}

    impact = {"no_review": f1_with({}),
              "oracle_reviewer_whole_band": f1_with({(a, b): "same" if truth_of[(a, b)] else "different" for a, b, _ in pairs})}
    for name in [v["name"] for v in VARIANTS if v["sample"] is None]:
        rows = verdicts[name]
        impact[f"{name}_all_answers"] = f1_with({p: r["verdict"] for p, r in rows.items() if r["verdict"] in ("same", "different")})
        impact[f"{name}_high_confidence_only"] = f1_with({p: r["verdict"] for p, r in rows.items()
                                                          if r["verdict"] in ("same", "different") and r["confidence"] == "high"})
    results["f1_if_applied_automatically"] = impact
    results["errors_by_region"] = {
        "true_pairs_scored_below_band": int(((scores < lo) & np.array([labels[a] == labels[b] for a, b in zip(frame.a.tolist(), frame.b.tolist())])).sum()),
        "false_pairs_scored_above_band": int(((scores >= hi) & np.array([labels[a] != labels[b] for a, b in zip(frame.a.tolist(), frame.b.tolist())])).sum())}
    results["notes"] = {"partition": partition, "seed": seed, "sampled_variants": {v["name"]: v["sample"] for v in VARIANTS if v["sample"]}}
    return results


def to_markdown(res: dict) -> str:
    m = res["model_only"]
    L = ["# Does the language-model copilot help reviewers?", "",
         f"Offline experiment on the **dev** partition. The copilot (`COPILOT_MODEL`, structured verdict, advisory only) judges the "
         f"{res['pairs_in_band']} pairs the matching model is unsure about (score between {res['band'][0]} and {res['band'][1]}); "
         f"{res['truly_same_in_band']} of them are really the same person. Ground truth is read only to score the answers.", "",
         "*Blind* variants see just the two records; *informed* variants also see the matching model's score and reasons. "
         "\"Unsure\" answers are abstentions and are left out of accuracy. The language model is never part of the scored "
         "predictions: it only advises reviewers.", "",
         "| who decides | pairs | answered | accuracy when answered (95% CI) | high-confidence answers | accuracy on those |", "|---|---|---|---|---|---|",
         f"| matching model alone ({m['rule']}) | {m['pairs']} | {m['answered']} | {m['accuracy_when_answered']:.1%} "
         f"[{m['accuracy_ci'][0]:.1%}, {m['accuracy_ci'][1]:.1%}] | - | - |",
         f"| matching model, best cut-off chosen in hindsight ({res['model_only_best_cutoff_in_hindsight']['cutoff']}) | {m['pairs']} | "
         f"{m['pairs']} | {res['model_only_best_cutoff_in_hindsight']['accuracy']:.1%} (optimistic) | - | - |"]
    names = {"haiku_blind": "Haiku 5.5, blind", "haiku_informed": "Haiku 5.5, informed", "opus_blind": "Opus 5.5, blind",
             "opus_informed": "Opus 5.5, informed"}
    names = {k: names.get(k) or f"{v['llm']}, {'informed' if v['informed'] else 'blind'}" for k, v in res["variants"].items()}
    for k, v in res["variants"].items():
        L.append(f"| {names[k]}{' (sample)' if v['pairs'] < res['pairs_in_band'] else ''} | {v['pairs']} | {v['answered']} | "
                 f"{v['accuracy_when_answered']:.1%} [{v['accuracy_ci'][0]:.1%}, {v['accuracy_ci'][1]:.1%}] | {v['high_confidence']} | "
                 f"{v['accuracy_high_confidence']:.1%} |")
    for k, v in res["variants"].items():
        if v["errors"]:
            L += ["", f"> **Incomplete:** {v['errors']} of {v['pairs']} requests for *{names[k]}* failed ({'; '.join(v['error_samples'])}). "
                  "The row covers the pairs that completed. Completed requests are cached, so re-running the command retries only "
                  "the failed ones."]
    sampled = [k for k, v in res["variants"].items() if v["pairs"] < res["pairs_in_band"]]
    if sampled:
        L += ["", "On the sampled pairs the matching model alone scores: " + ", ".join(
            f"{names[k]} {res['variants'][k]['model_only_on_same_pairs']:.1%}" for k in sampled) + "."]
    L += ["", "## What would happen if the verdicts were applied automatically", "",
          "Not what the product does (a human decides), but it shows how much trust the verdicts deserve. Each verdict becomes a "
          "must-link or cannot-link before clustering; pairwise F1 on the dev partition.", "",
          "| applied | precision | recall | F1 |", "|---|---|---|---|"]
    labels = {"no_review": "no review (model only)", "oracle_reviewer_whole_band": "perfect human reviewer, whole band",
              "haiku_blind_all_answers": "Haiku blind, every answer", "haiku_blind_high_confidence_only": "Haiku blind, high-confidence answers only",
              "haiku_informed_all_answers": "Haiku informed, every answer",
              "haiku_informed_high_confidence_only": "Haiku informed, high-confidence answers only",
              "opus_blind_all_answers": "Opus blind, every answer", "opus_blind_high_confidence_only": "Opus blind, high-confidence answers only",
              "opus_informed_all_answers": "Opus informed, every answer",
              "opus_informed_high_confidence_only": "Opus informed, high-confidence answers only"}
    for k, v in res["f1_if_applied_automatically"].items():
        base, _, kind = k.rpartition("_all_answers") if k.endswith("_all_answers") else k.rpartition("_high_confidence_only")
        labels.setdefault(k, f"{names.get(base, base)}, " + ("every answer" if k.endswith("_all_answers") else "high-confidence answers only"))
        L.append(f"| {labels[k]} | {v['precision']:.4f} | {v['recall']:.4f} | {v['f1']:.4f} |")
    e = res["errors_by_region"]
    L += ["", f"Review cannot fix everything: {e['true_pairs_scored_below_band']} truly matching pairs score below the band and "
          f"{e['false_pairs_scored_above_band']} non-matching pairs score above it, where nobody looks.", "",
          "Reproduce: `python -m linkage assistant-eval` (needs the provider's API key; results are cached in the database, so a re-run only asks about pairs that are still missing)."]
    return "\n".join(L) + "\n"


def write(res: dict) -> None:
    out = config.DOCS_DIR / "evaluation"
    suffix = "" if config.llm_provider() == "anthropic" else f"_{config.llm_provider()}"
    (out / f"llm_adjudication{suffix}.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    (out / f"llm_adjudication{suffix}.md").write_text(to_markdown(res), encoding="utf-8")
