"""Preprocessing audit: what does each raw field become, and what is silently dropped on the way?

Reads the raw files through the real adapters and the real normaliser (no database, no labels), then reports per source and field:
how many values were present after the adapter, how many survived normalisation, and why the ones that did not were dropped.
It also checks the things a downstream model silently depends on: unparsed dates, duplicate keys, malformed rows, and that every
cleaning function is idempotent (cleaning a cleaned value changes nothing).

    python backend/experiments/preprocessing_audit.py [--data-dir data/raw] [--out-dir docs/evaluation]

Output: preprocessing_audit.md and .json. Run it again after any change to normalize.py or an adapter and read the diff.
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
from linkage import config, lexicon  # noqa: E402
from linkage import normalize as N  # noqa: E402
from linkage.sources import ADAPTERS  # noqa: E402

FIELDS = {  # staged field -> (cleaner, normalised attribute)
    "given": (N.clean_name, "given"), "family": (N.clean_name, "family"), "middle": (N.clean_name, "middle_initial"),
    "dob": (None, "dob"), "sex": (N.clean_sex, "sex"), "phone": (N.clean_phone, "phone10"), "street": (N.clean_street, "street"),
    "city": (N.clean_city, "city"), "state": (N.clean_state, "state"), "postal": (N.clean_postal, "postal"),
    "member_prefix": (N.clean_member_fragment, "member_prefix"), "member_suffix": (N.clean_member_fragment, "member_suffix"),
}
IDEMPOTENT = {"name": N.clean_name, "street": N.clean_street, "city": N.clean_city, "phone": N.clean_phone, "postal": N.clean_postal,
              "sex": N.clean_sex, "member": N.clean_member_fragment}

MAX_SHAPES = 4


def _shape(value) -> str:
    s = re.sub(r"[A-Za-z]", "a", re.sub(r"\d", "9", str(value).strip()))
    return re.sub(r"a+", "a", s)[:40] or "(blank)"


def _reason(field: str, value, staged: dict) -> str:
    """Why a present value normalised to missing, in words where the cause is a rule and as the value or shape where it is not."""
    if field == "dob":
        today = staged.get("record_date")
        if value in (date(1900, 1, 1), date(1970, 1, 1)):
            return f"system default date {value}"
        if value < N.MIN_DOB:
            return "before 1901"
        if today and value > today:
            return "after the record's own date"
        return "after today (no record date)"
    if field in ("phone", "postal"):
        digits = re.sub(r"\D", "", str(value))
        if digits and len(set(digits)) == 1:
            return f"one repeated digit ({digits[0]})"
        if field == "phone" and digits in N.PLACEHOLDER_PHONES:
            return "placeholder number"
        return f"{len(digits)} digits"
    if field in ("sex", "state", "given", "family", "middle", "street", "city"):
        return str(value).strip().lower()[:25] or "(blank)"
    return _shape(value)


def _date_keys(row: dict) -> list[str]:
    return [k for k in row if k and re.search(r"dob|birth", k, re.I)]


def audit(data_dir: Path) -> dict:
    out: dict = {"sources": {}, "idempotence": {}}
    idem_bad: dict[str, list] = collections.defaultdict(list)
    idem_checked: collections.Counter = collections.Counter()
    for code, adapter in ADAPTERS.items():
        path = data_dir / adapter.filename
        if not path.exists():
            continue
        stats = {f: {"present": 0, "kept": 0, "dropped_shapes": collections.Counter()} for f in FIELDS}
        keys: collections.Counter = collections.Counter()
        malformed, dob_unparsed, dob_unparsed_shapes, padded = 0, 0, collections.Counter(), 0
        sex_values: collections.Counter = collections.Counter()
        state_values: collections.Counter = collections.Counter()
        n = 0
        with path.open(newline="", encoding=adapter.encoding) as fh:
            for row in csv.DictReader(fh, delimiter=adapter.delimiter):
                n += 1
                if None in row or any(v is None for v in row.values()):
                    malformed += 1
                staged = adapter.parse(row)
                staged["raw"] = dict(row)
                keys[staged["key"]] += 1
                padded += any(isinstance(v, str) and v != v.strip() for v in row.values())
                dk = _date_keys(row)
                if dk and staged.get("dob") is None and any((row.get(k) or "").strip() for k in dk):
                    dob_unparsed += 1
                    dob_unparsed_shapes[_shape(next(row[k] for k in dk if (row.get(k) or "").strip()))] += 1
                rec = N.normalise(staged, code)
                for f, (_, attr) in FIELDS.items():
                    v = staged.get(f)
                    if v is None or (isinstance(v, str) and not v.strip()):
                        continue
                    stats[f]["present"] += 1
                    if getattr(rec, attr) is not None:
                        stats[f]["kept"] += 1
                    else:
                        stats[f]["dropped_shapes"][_reason(f, v, staged)] += 1
                if staged.get("sex"):
                    sex_values[str(staged["sex"]).strip().lower()] += 1
                if rec.state:
                    state_values[rec.state] += 1
                for kind, fn, value in (("name", N.clean_name, staged.get("given")), ("name", N.clean_name, staged.get("family")),
                                        ("street", N.clean_street, staged.get("street")), ("city", N.clean_city, staged.get("city")),
                                        ("phone", N.clean_phone, staged.get("phone")), ("postal", N.clean_postal, staged.get("postal")),
                                        ("sex", N.clean_sex, staged.get("sex")),
                                        ("member", N.clean_member_fragment, staged.get("member_prefix")),
                                        ("member", N.clean_member_fragment, staged.get("member_suffix"))):
                    first = fn(value) if value is not None else None
                    if first is not None:
                        idem_checked[kind] += 1
                        if fn(first) != first:
                            idem_bad[kind].append((str(value), first, fn(first)))
        out["sources"][code] = {
            "records": n, "duplicate_keys": sum(1 for c in keys.values() if c > 1), "malformed_rows": malformed,
            "values_with_leading_or_trailing_space": padded, "dob_present_but_unparsed": dob_unparsed,
            "dob_unparsed_shapes": dict(dob_unparsed_shapes.most_common(MAX_SHAPES)),
            "fields": {f: {"present": s["present"], "kept": s["kept"], "dropped": s["present"] - s["kept"],
                           "dropped_shapes": dict(s["dropped_shapes"].most_common(MAX_SHAPES))}
                       for f, s in stats.items() if s["present"]},
            "sex_values": dict(sex_values.most_common(8)), "states_top": dict(state_values.most_common(6)),
            "states_distinct": len(state_values),
        }
    out["idempotence"] = {k: {"checked": idem_checked[k], "violations": len(idem_bad[k]), "examples": idem_bad[k][:3]} for k in IDEMPOTENT}
    out["abbreviation_tables"] = {"street_rules": len(lexicon.STREET_CANON), "nickname_groups": len(getattr(lexicon, "NICKNAMES", {}))}
    return out


def to_markdown(r: dict) -> str:
    lines = ["# Preprocessing audit", "",
             "Every raw file read through its adapter and the normaliser, no labels used (`backend/experiments/preprocessing_audit.py`). "
             "`present` = the adapter produced a non-blank value; `kept` = it survived normalisation; `dropped` = present but normalised "
             "to missing. A drop is correct when the value is a placeholder or cannot be valid (a system default date, an all-zero phone "
             "number, a number a digit short); the last column gives the cause and the count.", ""]
    for code, s in r["sources"].items():
        lines += [f"## {code} ({s['records']:,} rows)", "",
                  f"Duplicate record keys: {s['duplicate_keys']}. Rows with the wrong number of columns: {s['malformed_rows']}. "
                  f"Rows with a value padded by spaces: {s['values_with_leading_or_trailing_space']:,}. "
                  f"Date of birth present in the file but not parsed by the adapter: {s['dob_present_but_unparsed']}"
                  + (f" (shapes {s['dob_unparsed_shapes']})" if s["dob_unparsed_shapes"] else "") + ".", "",
                  "| field | present | kept | dropped | why (cause: count) |", "|---|---|---|---|---|"]
        for f, d in s["fields"].items():
            shapes = "; ".join(f"`{k}`: {v:,}" for k, v in d["dropped_shapes"].items()) or "-"
            lines.append(f"| {f} | {d['present']:,} | {d['kept']:,} | {d['dropped']:,} ({d['dropped'] / d['present']:.1%}) | {shapes} |")
        lines += ["", f"Sex values in the file: {s['sex_values']}. Distinct states after cleaning: {s['states_distinct']} "
                      f"(most common {s['states_top']}).", ""]
    lines += ["## Idempotence: cleaning a cleaned value must change nothing", "", "| cleaner | values checked | violations |", "|---|---|---|"]
    for k, d in r["idempotence"].items():
        lines.append(f"| {k} | {d['checked']:,} | {d['violations']} |")
    bad = [(k, d["examples"]) for k, d in r["idempotence"].items() if d["violations"]]
    if bad:
        lines += ["", "Examples (raw, cleaned once, cleaned twice): " + "; ".join(f"{k}: {e}" for k, e in bad)]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data-dir", type=Path, default=config.DATA_DIR)
    ap.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "evaluation")
    args = ap.parse_args()
    result = audit(args.data_dir)
    text = to_markdown(result)
    print(text)
    (args.out_dir / "preprocessing_audit.md").write_text(text, encoding="utf-8")
    (args.out_dir / "preprocessing_audit.json").write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
