"""Generate the kickoff fifth source (TELEHEALTH) and late-batch dataset without disturbing
the sealed initial 200,000-record dataset in ../data/raw.

    python -m synth.kickoff --out ../data

Writes:
  * ../data/kickoff/telehealth.tsv      (tab-delimited, DD.MM.YYYY, extra field abha_id)
  * ../data/truth/kickoff_truth.csv     (evaluation only)
  * ../data/truth/kickoff_split.csv     (entity-disjoint split via split.assign)
"""
from __future__ import annotations

import argparse
import csv
import random
import time
from datetime import date, timedelta
from pathlib import Path

from . import config as C
from . import split as S
from .noise import Noise
from .people import Builder, Person, _rand_date, build_pools, generate_people

TELEHEALTH_COLUMNS = [
    "portal_visit_id",
    "full_name",
    "dob_dmy",
    "gender",
    "phone",
    "street_addr",
    "city",
    "state",
    "pin_zip",
    "member_ref",
    "abha_id",
    "submitted_at",
]

TRUTH_COLUMNS = [
    "source",
    "source_record_key",
    "entity_id",
    "household_id",
    "relation",
    "lookalike",
    "locale",
    "noise_tags",
]

TELEHEALTH_SOURCE_MULT = {
    "given_typo": 1.1,
    "family_typo": 1.1,
    "nickname": 1.3,
    "dob_swap_dm": 1.4,
    "phone_missing": 0.6,
    "addr_missing": 0.9,
    "member_missing": 1.2,
    "placeholder": 0.8,
}


def _dmy_dot(d: date | None) -> str:
    return d.strftime("%d.%m.%Y") if d else ""


def _abha_for(person: Person, rng: random.Random) -> str:
    """Deterministic 14-digit ABHA-style ID derived from a person's entity_id."""
    h_rng = random.Random(f"abha:{C.SEED}:{person.entity_id}")
    a = h_rng.randint(1000, 9999)
    b = h_rng.randint(1000, 9999)
    c = h_rng.randint(1000, 9999)
    # 10% chance of missing ABHA id in raw portal submissions
    if rng.random() < 0.10:
        return ""
    return f"91-{a:04d}-{b:04d}-{c:04d}"


def format_telehealth(rec: dict, abha_id: str) -> dict:
    a = rec["addr"] or {"line1": "", "unit": "", "city": "", "state": "", "zip": ""}
    street = a["line1"] + (f" {a['unit']}" if a["unit"] else "")
    m = rec["member"]
    name_parts = [rec["given"]]
    if rec["middle"]:
        name_parts.append(rec["middle"][0])
    name_parts.append(rec["family"])
    return {
        "full_name": " ".join(p for p in name_parts if p),
        "dob_dmy": _dmy_dot(rec["dob"]),
        "gender": rec["gender"] or "",
        "phone": rec["phone"] or "",
        "street_addr": street,
        "city": a["city"],
        "state": a["state"],
        "pin_zip": a["zip"],
        "member_ref": m[-6:] if m else "",
        "abha_id": abha_id,
        "submitted_at": rec["record_date"].isoformat(),
    }


def _new_entities(pools: dict, n_new_households: int, rng: random.Random) -> list[Person]:
    b = Builder(rng, pools)
    b.n_entities = 900_000
    b.n_households = 900_000
    people: list[Person] = []
    for _ in range(n_new_households):
        people.extend(b.household())
    return people


def run(out_dir: str, *, n_existing: int = 4000, n_new_households: int = 400) -> dict:
    t0 = time.time()
    pools = build_pools(random.Random(C.SEED))
    existing_people = generate_people(random.Random(C.SEED), pools)

    rng = random.Random(C.SEED + 100)
    noise = Noise(random.Random(C.SEED + 101))
    # Populate TELEHEALTH multipliers on the local Noise instance without mutating config.SOURCES
    for loc in C.LOCALE_MULT:
        for k, base in C.NOISE_BASE.items():
            noise._base[(k, "TELEHEALTH", loc)] = (
                base * TELEHEALTH_SOURCE_MULT.get(k, 1.0) * C.LOCALE_MULT[loc].get(k, 1.0)
            )

    new_people = _new_entities(pools, n_new_households, random.Random(C.SEED + 102))
    sampled_existing = rng.sample(existing_people, min(n_existing, len(existing_people)))

    candidates: list[tuple[Person, bool]] = [(p, False) for p in sampled_existing] + [(p, True) for p in new_people]
    rng.shuffle(candidates)

    rows = []
    truth = []
    splits = []
    for idx, (p, is_new) in enumerate(candidates, start=1):
        # Late batch records arrive near the end of the observation window
        late_start = max(p.first_seen, C.WINDOW_END - timedelta(days=30))
        d = _rand_date(rng, late_start, C.WINDOW_END)
        family = p.family
        tags: list[str] = ["late_batch"]
        if is_new:
            tags.append("unseen_entity")
        if p.maiden and p.name_change and d < p.name_change:
            family = p.maiden
            tags.append("maiden_name")
        phone = p.phones[-1][1] if p.phones else None
        addr = dict(p.addresses[-1][1])
        rec = {
            "given": p.given,
            "middle": p.middle,
            "family": family,
            "dob": p.dob,
            "gender": p.gender,
            "phone": phone,
            "addr": addr,
            "locale": p.locale,
            "member": (p.payer + p.member_base + p.member_suffix) if p.member_suffix else None,
            "record_date": d,
        }
        tags += noise.corrupt(rec, "TELEHEALTH")
        row = format_telehealth(rec, _abha_for(p, rng))
        key = f"TELEHEALTH-{idx:07d}"
        row["portal_visit_id"] = key
        rows.append(row)
        truth.append({
            "source": "TELEHEALTH",
            "source_record_key": key,
            "entity_id": p.entity_id,
            "household_id": p.household_id,
            "relation": p.relation,
            "lookalike": p.lookalike,
            "locale": p.locale,
            "noise_tags": ";".join(tags),
        })
        splits.append(["TELEHEALTH", key, S.assign(p.household_id)])

    out = Path(out_dir)
    (out / "kickoff").mkdir(parents=True, exist_ok=True)
    (out / "truth").mkdir(parents=True, exist_ok=True)

    tsv_path = out / "kickoff" / "telehealth.tsv"
    with tsv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=TELEHEALTH_COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    with (out / "truth" / "kickoff_truth.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=TRUTH_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(truth)

    with (out / "truth" / "kickoff_split.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["source", "source_record_key", "split"])
        w.writerows(splits)

    return {
        "records": len(rows),
        "existing_entity_records": len(sampled_existing),
        "new_entity_records": len(new_people),
        "file": str(tsv_path),
        "seconds": round(time.time() - t0, 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../data")
    ap.add_argument("--existing", type=int, default=4000)
    ap.add_argument("--new-households", type=int, default=400)
    args = ap.parse_args()
    print(run(args.out, n_existing=args.existing, n_new_households=args.new_households))


if __name__ == "__main__":
    main()
