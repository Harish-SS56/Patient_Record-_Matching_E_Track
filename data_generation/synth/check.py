"""Difficulty and quality report used to calibrate the generator.

    python -m synth.check --data data

Calibration looks at the DEV split only. The sealed test split is never read here unless
--include-test is passed, so noise rates are never tuned against it.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from .formats import FILES, KEY_COL

RAW = {s: dict(sep="|" if f.endswith(".psv") else ",") for s, f in FILES.items()}


def _letters(s: str) -> str:
    return re.sub(r"[^a-z]", "", s.lower())


def _parse(src: str, df: pd.DataFrame) -> pd.DataFrame:
    """Minimal per-source parsing: just enough to run the exact-match baseline."""
    key = df[KEY_COL[src]]
    if src == "HOSP":
        given, family, dob = df.first_name, df.last_name, df.dob
    elif src == "CLINIC":
        parts = df.patient_name.str.split(",", n=1, expand=True).fillna("")
        family = parts[0]
        given = parts[1].str.strip().str.split(" ").str[0]
        dob = pd.to_datetime(df.birth_date, format="%m/%d/%Y", errors="coerce").dt.strftime("%Y-%m-%d").fillna("")
    elif src == "PHARM":
        toks = df.name.str.split(" ")
        given, family = toks.str[0], toks.str[-1].where(toks.str.len() > 1, "")
        dob = pd.to_datetime(df.dob, format="%d/%m/%Y", errors="coerce").dt.strftime("%Y-%m-%d").fillna("")
    else:
        given, family = df.patient_first, df.patient_last
        dob = pd.to_datetime(df.dob, format="%Y%m%d", errors="coerce").dt.strftime("%Y-%m-%d").fillna("")
    return pd.DataFrame({"source": src, "source_record_key": key, "given": given.map(_letters),
                         "family": family.map(_letters), "dob": dob.fillna("")})


def _comb2(n: pd.Series) -> int:
    n = n.to_numpy(dtype=np.int64)
    return int((n * (n - 1) // 2).sum())


def pair_prf(df: pd.DataFrame, cluster: str) -> dict:
    tp = _comb2(df.groupby([cluster, "entity_id"]).size())
    pred = _comb2(df.groupby(cluster).size())
    true = _comb2(df.groupby("entity_id").size())
    p, r = tp / pred if pred else 0.0, tp / true if true else 0.0
    return {"tp_pairs": tp, "pred_pairs": pred, "true_pairs": true, "precision": round(p, 4),
            "recall": round(r, 4), "f1": round(2 * p * r / (p + r), 4) if p + r else 0.0}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="../data")
    ap.add_argument("--include-test", action="store_true")
    args = ap.parse_args()
    data = Path(args.data)
    truth = pd.read_csv(data / "truth" / "entity_truth.csv", dtype=str, keep_default_na=False)
    split = pd.read_csv(data / "truth" / "split.csv", dtype=str)
    truth = truth.merge(split, on=["source", "source_record_key"])
    keep = ["dev", "test"] if args.include_test else ["dev"]
    truth = truth[truth.split.isin(keep)]

    raws, parsed = [], []
    for src, f in FILES.items():
        df = pd.read_csv(data / "raw" / f, dtype=str, keep_default_na=False, **RAW[src])
        df = df[df[KEY_COL[src]].isin(set(truth.source_record_key))]
        raws.append((src, df))
        parsed.append(_parse(src, df))
    d = truth.merge(pd.concat(parsed), on=["source", "source_record_key"])

    out: dict = {"splits_included": keep, "records": len(d), "entities": d.entity_id.nunique()}

    # E0: exact match on normalised given + family + date of birth
    ok = (d.given != "") & (d.family != "") & (d.dob != "")
    d["e0"] = np.where(ok, d.given + "|" + d.family + "|" + d.dob, "solo:" + d.index.astype(str))
    out["e0_exact_name_dob"] = pair_prf(d, "e0")

    # hard negatives: different entities sharing names or birth date
    def cross_entity_pairs(keys: pd.Series) -> int:
        g = d.assign(k=keys)
        return _comb2(g.groupby("k").size()) - _comb2(g.groupby(["k", "entity_id"]).size())

    out["cross_entity_pairs_same_name"] = cross_entity_pairs(d.given + "|" + d.family)
    out["cross_entity_pairs_same_family_dob"] = cross_entity_pairs(d.family + "|" + d.dob)
    out["cross_entity_pairs_same_name_dob"] = cross_entity_pairs(d.given + "|" + d.family + "|" + d.dob)

    # entities by kind
    ent = d.drop_duplicates("entity_id")
    out["entities_by_lookalike"] = ent.lookalike.replace("", "none").value_counts().to_dict()
    out["records_by_locale"] = d.locale.value_counts().to_dict()
    out["records_per_entity_mean"] = round(len(d) / d.entity_id.nunique(), 3)

    # tag prevalence (share of records carrying each tag)
    tags = d.noise_tags.str.split(";").explode()
    tags = tags[tags != ""]
    out["tag_share_of_records"] = (tags.value_counts() / len(d)).round(4).to_dict()
    out["records_with_any_tag"] = round(float((d.noise_tags != "").mean()), 4)

    # blank rate per source and field
    miss = {}
    for src, df in raws:
        miss[src] = {c: round(float((df[c] == "").mean()), 3) for c in df.columns if c != KEY_COL[src]}
    out["blank_rate_by_source"] = miss
    out["records_by_source"] = d.source.value_counts().to_dict()

    Path(data / ("stats_dev_test.json" if args.include_test else "stats_dev.json")).write_text(
        json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
