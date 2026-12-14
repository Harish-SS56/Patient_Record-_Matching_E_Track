"""Fast invariants for the generator, using a small dataset so the suite runs in seconds."""
import csv
import hashlib
from pathlib import Path

import pytest

from synth import config as C
from synth import generate, split


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    old = C.N_RECORDS
    C.N_RECORDS = 4000
    try:
        a, b = tmp_path_factory.mktemp("a"), tmp_path_factory.mktemp("b")
        info = generate.run(str(a))
        generate.run(str(b))
    finally:
        C.N_RECORDS = old
    return a, b, info


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_exact_record_count(built):
    assert built[2]["records"] == 4000


def test_same_seed_is_byte_identical(built):
    a, b, _ = built
    for f in sorted((a).rglob("*.*")):
        assert _digest(f) == _digest(b / f.relative_to(a)), f.name


def test_raw_files_contain_no_entity_or_household_ids(built):
    a = built[0]
    for f in (a / "raw").iterdir():
        text = f.read_text(encoding="utf-8")
        assert "E00" not in text and "H00" not in text


def test_every_record_has_one_truth_row_and_key_is_unique(built):
    a = built[0]
    with open(a / "truth" / "entity_truth.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    keys = {(r["source"], r["source_record_key"]) for r in rows}
    assert len(rows) == len(keys) == 4000


def test_split_is_household_disjoint():
    seen = {}
    for i in range(5000):
        hid = f"H{i:07d}"
        s = split.assign(hid)
        assert seen.setdefault(hid, s) == s
    share = {s: sum(split.assign(f"H{i:07d}") == s for i in range(5000)) / 5000 for s in ("dev", "test", "bulk")}
    assert abs(share["dev"] - 0.10) < 0.02 and abs(share["test"] - 0.20) < 0.02
