"""Generate the synthetic patient dataset.

    python -m synth.generate --out data

Same seed and same package versions give byte-identical output. People, record selection and
noise use separate random streams, so tuning a noise rate never reshuffles who exists.
"""
from __future__ import annotations

import argparse
import csv
import random
import time
from pathlib import Path

from . import config as C
from .formats import COLUMNS, DELIM, FILES, FORMATTERS, KEY_COL
from .noise import Noise
from .people import Person, _rand_date, build_pools, generate_people

TRUTH_COLUMNS = ["source", "source_record_key", "entity_id", "household_id", "relation",
                 "lookalike", "locale", "noise_tags"]


def make_record(person: Person, src: str, noise: Noise, rng: random.Random) -> tuple:
    d = _rand_date(rng, person.first_seen, person.last_seen)
    tags = []
    family = person.family
    if person.maiden and person.name_change and d < person.name_change:
        family = person.maiden
        tags.append("maiden_name")
    phone = None
    valid = [n for f, n in person.phones if f <= d]
    if valid:
        phone = valid[-1]
        if phone != person.phones[-1][1]:
            tags.append("old_phone")
    valid_addr = [a for f, a in person.addresses if f <= d]
    addr = dict(valid_addr[-1])
    if valid_addr[-1] is not person.addresses[-1][1]:
        tags.append("old_address")
    rec = {
        "given": person.given, "middle": person.middle, "family": family, "dob": person.dob,
        "gender": person.gender, "phone": phone, "addr": addr, "locale": person.locale,
        "member": (person.payer + person.member_base + person.member_suffix) if person.member_suffix else None,
        "record_date": d,
    }
    tags += noise.corrupt(rec, src)
    row, extra = FORMATTERS[src](rec)
    return row, tags + extra


def run(out_dir: str) -> dict:
    t0 = time.time()

    pools = build_pools(random.Random(C.SEED))
    people = generate_people(random.Random(C.SEED), pools)
    noise = Noise(random.Random(C.SEED + 1))
    rec_rng = random.Random(C.SEED + 2)

    records = []
    for p in people:
        for _ in range(p.n_records):
            src = rec_rng.choice(p.sources)
            row, tags = make_record(p, src, noise, rec_rng)
            records.append((src, row, p, tags))

    # Shuffle before assigning keys so a record key can never reveal its entity or household.
    random.Random(C.SEED + 3).shuffle(records)
    counters = {s: 0 for s in C.SOURCES}
    rows = {s: [] for s in C.SOURCES}
    truth = []
    for src, row, p, tags in records:
        counters[src] += 1
        key = f"{src}-{counters[src]:07d}"
        row[KEY_COL[src]] = key
        rows[src].append(row)
        truth.append({"source": src, "source_record_key": key, "entity_id": p.entity_id,
                      "household_id": p.household_id, "relation": p.relation,
                      "lookalike": p.lookalike, "locale": p.locale, "noise_tags": ";".join(tags)})

    out = Path(out_dir)
    (out / "raw").mkdir(parents=True, exist_ok=True)
    (out / "truth").mkdir(parents=True, exist_ok=True)
    for src in C.SOURCES:
        with open(out / "raw" / FILES[src], "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS[src], delimiter=DELIM[src], lineterminator="\n")
            w.writeheader()
            w.writerows(rows[src])
    truth.sort(key=lambda t: (t["source"], t["source_record_key"]))
    with open(out / "truth" / "entity_truth.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=TRUTH_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(truth)

    return {"records": len(records), "entities": len(people),
            "households": len({p.household_id for p in people}), "per_source": counters,
            "seconds": round(time.time() - t0, 1)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="../data")
    print(run(ap.parse_args().out))


if __name__ == "__main__":
    main()
