"""A fifth source for the onboarding demo: a hypothetical laboratory feed in a layout none of the four existing sources use.

Layout: semicolon-delimited; one name column "Given M Family"; DD.MM.YYYY birth dates; sex as 1/2; phone in several
formats; a one-line address; insurance reference masked to its last four characters; YYYY/MM/DD collection dates.

Most rows describe people already in the system (taken from dev-partition HOSP records, with fresh noise); the rest are
new people. A side file records which existing record each row was derived from, so linking can be scored:

    python -m synth.lab_demo --data ../data --out ../data/demo --n 400

Reads only data/raw/hosp.csv and the split file; ground-truth entity ids are not used.
"""
from __future__ import annotations

import argparse
import csv
import random
from datetime import date
from pathlib import Path

HEADER = ["PATIENT_REF", "PATIENT_NAME", "BIRTH", "SEX_CODE", "TEL", "ADDRESS_LINE", "INS_REF", "COLLECTED"]


def typo(s: str, rng: random.Random) -> str:
    if len(s) < 4:
        return s
    i = rng.randrange(1, len(s) - 1)
    kind = rng.choice(["swap", "drop", "double"])
    if kind == "swap":
        return s[:i] + s[i + 1] + s[i] + s[i + 2:]
    if kind == "drop":
        return s[:i] + s[i + 1:]
    return s[:i] + s[i] + s[i:]


def phone_style(digits: str, rng: random.Random) -> str:
    d = "".join(c for c in digits if c.isdigit())[-10:]
    if len(d) < 10:
        return digits
    return rng.choice([f"{d[:3]}-{d[3:6]}-{d[6:]}", f"({d[:3]}) {d[3:6]} {d[6:]}", f"+1 {d[:3]} {d[3:6]} {d[6:]}", d])


def render(row: dict, key: str, rng: random.Random) -> list[str]:
    given, family, middle = row["first_name"], row["last_name"], row["middle_name"]
    if rng.random() < 0.12:
        given = typo(given, rng)
    if rng.random() < 0.08:
        family = typo(family, rng)
    if rng.random() < 0.05 and given:
        given = given[0]
    name = " ".join(x for x in (given, middle[:1] if middle else "", family) if x)
    dob = row["dob"]
    birth = "" if (not dob or rng.random() < 0.03) else date.fromisoformat(dob).strftime("%d.%m.%Y")
    sex = {"M": "1", "F": "2"}.get(row["sex"], "")
    tel = "" if (not row["phone"] or rng.random() < 0.15) else phone_style(row["phone"], rng)
    addr = ""
    if row["addr_line1"] and row["city"] and rng.random() > 0.10:
        addr = f"{row['addr_line1']}, {row['city']}, {row['state']} {row['postal_code']}"
    ins = f"****{row['member_id'][-4:]}" if row["member_id"] and len(row["member_id"]) >= 4 else ""
    collected = date(2025, rng.randint(1, 12), rng.randint(1, 28)).strftime("%Y/%m/%d")
    return [key, name, birth, sex, tel, addr, ins, collected]


def run(data_dir: Path, out_dir: Path, n: int, seed: int) -> None:
    rng = random.Random(seed)
    dev_keys = {k for s, k, p in csv.reader((data_dir / "truth" / "split.csv").open(encoding="utf-8")) if s == "HOSP" and p == "dev"}
    with (data_dir / "raw" / "hosp.csv").open(newline="", encoding="utf-8") as fh:
        hosp = [r for r in csv.DictReader(fh) if r["mrn"] in dev_keys and r["last_name"] and r["first_name"]]
    known = rng.sample(hosp, int(n * 0.75))
    pool = rng.sample(hosp, 400)
    new_people = []
    for i in range(n - len(known)):          # new people: names and numbers recombined so they match nobody in particular
        a, b, c = rng.sample(pool, 3)
        new_people.append({**a, "last_name": b["last_name"], "dob": date(rng.randint(1940, 2015), rng.randint(1, 12), rng.randint(1, 28)).isoformat(),
                           "phone": "", "member_id": "", "addr_line1": c["addr_line1"], "city": c["city"], "state": c["state"], "postal_code": c["postal_code"]})
    rows = [(r, r["mrn"]) for r in known] + [(r, "") for r in new_people]
    rng.shuffle(rows)
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "lab.csv").open("w", newline="", encoding="utf-8") as fh, \
            (out_dir / "lab_expected.csv").open("w", newline="", encoding="utf-8") as ex:
        w, we = csv.writer(fh, delimiter=";"), csv.writer(ex)
        w.writerow(HEADER)
        we.writerow(["key", "derived_from_source", "derived_from_key"])
        for i, (row, derived) in enumerate(rows, 1):
            key = f"LAB-{i:05d}"
            w.writerow(render(row, key, rng))
            we.writerow([key, "HOSP" if derived else "", derived])
    print(f"wrote {out_dir / 'lab.csv'} ({len(rows)} rows: {len(known)} existing people, {len(new_people)} new) and lab_expected.csv")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=Path("../data"))
    ap.add_argument("--out", type=Path, default=Path("../data/demo"))
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=5150)
    a = ap.parse_args()
    run(a.data, a.out, a.n, a.seed)
