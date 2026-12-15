"""Onboarding a new source: spec validation, heuristic mapping, the data-quality check, the language-model path (faked) and
linking a late batch through the real incremental linker."""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from linkage import config, incremental, ingest, onboarding, training
from linkage.assistant import llm
from linkage.normalize import normalise
from linkage.sources import ADAPTERS
from linkage.sources.declarative import SourceSpec, build_adapter, load_specs, save_spec

LAB = """PATIENT_REF;PATIENT_NAME;BIRTH;SEX_CODE;TEL;ADDRESS_LINE;INS_REF;COLLECTED
LAB-1;Rajesh K Kumar;09.04.1978;1;+1 981 234 5678;12 Park Road, Pune, MH 411001;****7788;2025/03/04
LAB-2;Anita Rao;21.11.1990;2;;;****1234;2025/03/05
LAB-3;Mohan Das;15.01.1966;1;(555) 010 2345;9 Lake View, Pune, MH 411002;****5566;2025/03/06
LAB-4;Sunita Roy;30.07.1985;2;5550109999;;;2025/03/07
"""


@pytest.fixture()
def lab_file(tmp_path):
    p = tmp_path / "lab.csv"
    p.write_text(LAB, encoding="utf-8")
    return p


def good_spec(**over) -> SourceSpec:
    base = dict(code="LAB", description="Lab feed", filename="lab.csv", delimiter=";", key_column="PATIENT_REF", name_layout="first_last",
                full_name_column="PATIENT_NAME", dob_column="BIRTH", dob_format="%d.%m.%Y", sex_column="SEX_CODE",
                sex_values=[{"raw": "1", "value": "M"}, {"raw": "2", "value": "F"}], phone_column="TEL", address_layout="one_line",
                address_column="ADDRESS_LINE", member_column="INS_REF", member_keep="suffix", record_date_column="COLLECTED",
                record_date_format="%Y/%m/%d")
    return SourceSpec(**{**base, **over})


# ---- the spec ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("bad", [
    dict(code="lab"), dict(delimiter="::"), dict(name_layout="separate"), dict(full_name_column=None),
    dict(address_column=None), dict(dob_format=None), dict(member_column=None), dict(dob_format="%Q%%"),
    dict(dob_format="%d.%m"), dict(record_date_format="no directives"),   # unknown directive, no year, no date at all
])
def test_spec_rejects_inconsistent_choices(bad):
    with pytest.raises(ValidationError):
        good_spec(**bad)


def test_spec_round_trips_through_json_and_builds_an_adapter(tmp_path):
    spec = good_spec()
    save_spec(spec, tmp_path)
    assert load_specs(tmp_path)["LAB"] == spec
    row = {"PATIENT_REF": "LAB-1", "PATIENT_NAME": "Rajesh K Kumar", "BIRTH": "09.04.1978", "SEX_CODE": "1", "TEL": "98123 45678",
           "ADDRESS_LINE": "12 Park Road, Pune, MH 411001", "INS_REF": "****7788", "COLLECTED": "2025/03/04"}
    rec = normalise(build_adapter(spec).parse(row), "LAB")
    assert (rec.given, rec.family, rec.middle_initial, str(rec.dob), rec.sex) == ("rajesh", "kumar", "K", "1978-04-09", "M")
    assert rec.member_suffix == "7788" and rec.member_prefix is None and rec.postal == "411001" and rec.city == "pune"


# ---- profile and heuristics ---------------------------------------------------------------------------------------
def test_heuristic_proposal_reads_a_new_layout(lab_file):
    spec, report, how = onboarding.propose(lab_file, "LAB", use_llm=False)
    assert how == "heuristics" and report["ok"]
    assert (spec.delimiter, spec.key_column, spec.name_layout, spec.full_name_column) == (";", "PATIENT_REF", "first_last", "PATIENT_NAME")
    assert (spec.dob_column, spec.dob_format, spec.address_layout, spec.member_keep) == ("BIRTH", "%d.%m.%Y", "one_line", "suffix")
    assert {(v.raw, v.value) for v in spec.sex_values} == {("1", "M"), ("2", "F")}
    assert report["rows"] == 4 and report["fill"]["dob"] == 1.0


def test_unclear_member_column_is_ignored_not_guessed(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text("id,first_name,last_name,member_no\n1,Ann,Lee,AB12\n2,Bo,Cho,CD34\n3,Cy,Dai,EF56\n", encoding="utf-8")
    spec = onboarding.propose_heuristic(onboarding.profile_file(p), "SRC")
    assert spec.member_keep == "none" and spec.member_column is None and "unclear" in spec.notes


def test_date_format_detection_resolves_or_flags_ambiguity():
    assert onboarding.detect_date_format(["13/02/1990", "01/05/1985"])[0] == "%d/%m/%Y"
    assert onboarding.detect_date_format(["02/13/1990", "05/01/1985"])[0] == "%m/%d/%Y"
    fmt, note = onboarding.detect_date_format(["01/02/1990", "03/04/1985"])
    assert fmt and "ambiguous" in note
    assert onboarding.detect_date_format(["not a date"])[0] is None


# ---- the data-quality check ---------------------------------------------------------------------------------------
def test_check_reports_problems_before_anything_is_ingested(lab_file, tmp_path):
    assert onboarding.check(good_spec(), lab_file)["ok"]
    assert not onboarding.check(good_spec(dob_format="%m/%d/%Y"), lab_file)["ok"]                  # dates do not parse
    wrong_col = onboarding.check(good_spec(full_name_column="NAME"), lab_file)
    assert not wrong_col["ok"] and "not in the file" in wrong_col["problems"][0]
    dup = tmp_path / "dup.csv"
    dup.write_text(LAB.replace("LAB-2", "LAB-1"), encoding="utf-8")
    assert "not unique" in onboarding.check(good_spec(), dup)["problems"][0]
    unused = onboarding.check(good_spec(phone_column=None), lab_file)
    assert any("columns not used" in w and "TEL" in w for w in unused["warnings"])


# ---- language-model path (fake client) ---------------------------------------------------------------------------
class FakeClient:
    def __init__(self, specs):
        self.specs, self.calls, self.messages = list(specs), 0, self

    def parse(self, **kw):
        self.calls += 1
        return SimpleNamespace(parsed_output=self.specs.pop(0), stop_reason="end_turn")


def test_llm_proposal_is_validated_and_repaired_once(lab_file, monkeypatch):
    bad = good_spec(dob_format="%m/%d/%Y")                # first attempt gets the date format wrong
    fake = FakeClient([bad, good_spec(code="WRONG", filename="x.csv")])
    monkeypatch.setattr(llm, "client", lambda: fake)
    monkeypatch.setattr(config, "assistant_enabled", lambda: True)
    spec, report, how = onboarding.propose(lab_file, "LAB", use_llm=True, log=lambda *_: None)
    assert fake.calls == 2 and spec.dob_format == "%d.%m.%Y"
    assert spec.code == "LAB" and spec.filename == "lab.csv"          # identity fields come from the caller, not the model
    assert report["ok"] and how.startswith("language model")


def test_llm_failure_falls_back_to_heuristics(lab_file, monkeypatch):
    def boom():
        raise llm.AssistantUnavailable("no credit")
    monkeypatch.setattr(llm, "client", boom)
    monkeypatch.setattr(config, "assistant_enabled", lambda: True)
    spec, report, how = onboarding.propose(lab_file, "LAB", use_llm=True, log=lambda *_: None)
    assert how == "heuristics" and report["ok"]


# ---- registering and linking ---------------------------------------------------------------------------------------
def test_register_is_idempotent_and_ids_stay_clear_of_api(conn):
    spec = good_spec()
    taken = {r[0] for r in conn.execute("SELECT source_system_id FROM source_system")}      # built-ins plus any prepared source
    first = onboarding.register(conn, spec)
    assert first not in taken and first < 9                      # a free id, below the range kept for the API source
    assert onboarding.register(conn, spec) == first              # idempotent
    assert onboarding.register(conn, good_spec(code="LAB2")) == first + 1


def test_onboarded_source_is_ingested_only_when_its_file_exists(tmp_path):
    ADAPTERS["LAB"] = build_adapter(good_spec())
    try:
        assert "LAB" not in ingest.default_sources(tmp_path)
        (tmp_path / "lab.csv").write_text(LAB, encoding="utf-8")
        assert "LAB" in ingest.default_sources(tmp_path) and {"HOSP", "CLINIC", "PHARM", "CLAIMS"} <= set(ingest.default_sources(tmp_path))
    finally:
        ADAPTERS.pop("LAB", None)


def test_late_batch_links_to_existing_entities(conn, model, lab_file):
    training.register(conn, model)
    ids = ingest.source_ids(conn)
    assert "LAB" not in ids
    spec = good_spec()
    onboarding.register(conn, spec)
    adapter = build_adapter(spec)
    # an existing patient in another system (API), then the same person arrives from the new source
    existing = ingest.insert_record(conn, normalise({"key": "A-1", "given": "Rajesh", "family": "Kumar", "dob": __import__("datetime").date(1978, 4, 9),
                                                     "sex": "M", "phone": "9812345678", "street": "12 Park Road", "city": "Pune",
                                                     "postal": "411001", "raw": {}}, "API"), batch="seed")
    eid = conn.execute("INSERT INTO entity DEFAULT VALUES RETURNING entity_id").fetchone()[0]
    conn.execute("INSERT INTO record_entity_link (record_id, entity_id, link_kind) VALUES (%s, %s, 'incremental')", (existing, eid))
    results = {}
    for staged in adapter.read(lab_file.parent):
        rec = normalise(staged, "LAB")
        results[rec.source_record_key] = incremental.link_record(conn, model, rec, batch="late")
    assert results["LAB-1"]["action"] == "attached" and results["LAB-1"]["entity_id"] == eid
    assert all(r["action"] != "attached" for k, r in results.items() if k != "LAB-1")
    assert conn.execute("SELECT count(*) FROM source_record r JOIN source_system s USING (source_system_id) WHERE s.code = 'LAB'").fetchone()[0] == 4
