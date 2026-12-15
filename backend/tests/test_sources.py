"""One sample row per source. To add a source: add its adapter, then add a row here."""
from __future__ import annotations

from datetime import date

import pytest

from linkage.normalize import normalise
from linkage.sources import ADAPTERS
from linkage.sources.base import SourceAdapter, parse_date
from linkage.sources.clinic import split_address, split_name
from linkage.sources.telehealth import split_full_name

SAMPLES = {
    "HOSP": ({"mrn": "HOSP-1", "last_name": "Sanchez", "first_name": "Tonyy", "middle_name": "Raymond",
              "dob": "1979-03-24", "sex": "M", "phone": "", "addr_line1": "249 Fox Passage", "addr_line2": "",
              "city": "Stewartton", "state": "MN", "postal_code": "10131", "member_id": "12345678",
              "visit_date": "2025-12-11"},
             dict(given="tonyy", family="sanchez", dob=date(1979, 3, 24), sex="M", member_suffix="12345678")),
    "CLINIC": ({"reg_no": "CLINIC-1", "patient_name": "VAUGHN, CHRISTOPHER J", "birth_date": "10/15/2000",
                "gender": "Male", "contact_no": "307-520-1167",
                "address": "3906 BERGER CANYON, WEST CHRISTOPHER, MI 64709", "insurance_no": "XXXXXX1234",
                "reg_date": "05/29/2019"},
               dict(given="christopher", family="vaughn", middle_initial="J", dob=date(2000, 10, 15), sex="M",
                    phone10="3075201167", state="mi", postal="64709", member_suffix="1234")),
    "PHARM": ({"rx_id": "PHARM-1", "name": "Joseph Hamilton", "dob": "14/09/1972", "sex": "M", "mobile": "+13724964803",
               "street": "2359 Anne Motorway", "city": "West Jamesfort", "state": "SD", "zip": "83477",
               "plan_id": "MCD534", "fill_date": "2018-09-05"},
              dict(given="joseph", family="hamilton", dob=date(1972, 9, 14), phone10="3724964803")),
    "CLAIMS": ({"claim_pt_id": "CLAIMS-1", "patient_last": "SMITH", "patient_first": "JENNIFER", "dob": "19800326",
                "gender_code": "2", "phone": "7927198094", "state": "AK", "zip": "35775",
                "member_number": "MCD53497", "service_date": "20211111"},
               dict(given="jennifer", family="smith", dob=date(1980, 3, 26), sex="F", phone10="7927198094")),
    "TELEHEALTH": ({"portal_visit_id": "TELEHEALTH-1", "full_name": "Asha M Rao", "dob_dmy": "02.03.1991",
                    "gender": "F", "phone": "+91 98765 43210", "street_addr": "14 MG Road", "city": "Bengaluru",
                    "state": "Karnataka", "pin_zip": "560001", "member_ref": "78WXYZ",
                    "abha_id": "91-1234-5678-9012", "submitted_at": "2026-12-01"},
                   dict(given="asha", family="rao", middle_initial="M", dob=date(1991, 3, 2), sex="F",
                        phone10="9876543210", postal="560001", member_suffix="78WXYZ",
                        external_health_id="91123456789012")),
}


@pytest.mark.parametrize("code", sorted(SAMPLES))
def test_adapter_normalises_sample_row(code):
    row, expected = SAMPLES[code]
    rec = normalise(ADAPTERS[code].parse(row), code)
    for field, value in expected.items():
        got = getattr(rec, field)
        assert (got.lower() if isinstance(got, str) and isinstance(value, str) and value.islower() else got) == value, field
    assert rec.source == code and rec.source_record_key == row[next(iter(row))]


def test_every_registered_source_has_a_sample():
    assert set(ADAPTERS) == set(SAMPLES)


def test_clinic_name_and_address_splitting():
    assert split_name("RAI, BALVAN") == ("BALVAN", "RAI", None)
    assert split_name("VAUGHN, CHRISTOPHER J") == ("CHRISTOPHER", "VAUGHN", "J")
    assert split_name("") == (None, None, None)
    a = split_address("59, HANS PTH, THOOTHUKUDI, KERALA 813647")
    assert a["postal"] == "813647" and a["state"] == "KERALA" and a["city"] == "THOOTHUKUDI"


def test_telehealth_full_name_splitting():
    assert split_full_name("Asha M Rao") == ("Asha", "Rao", "M")
    assert split_full_name("Asha Rao") == ("Asha", "Rao", None)
    assert split_full_name("Asha") == ("Asha", None, None)
    assert split_full_name("") == (None, None, None)


def test_bad_dates_become_missing_not_errors():
    assert parse_date("31/31/2020", "%d/%m/%Y") is None
    assert parse_date("", "%Y-%m-%d") is None


def test_a_fifth_source_needs_only_an_adapter():
    """A new source with different delimiter, date format and an extra field flows through normalise()."""
    def parse(row: dict) -> dict:
        return {"key": row["id"], "given": row["first"], "family": row["last"],
                "dob": parse_date(row["born"], "%d.%m.%Y"), "phone": row["tel"], "sex": row["sex"],
                "member_prefix": row["insurer_ref"][:8]}

    adapter = SourceAdapter(code="PORTAL", filename="portal.tsv", delimiter="\t", parse=parse)
    staged = adapter.parse({"id": "P-1", "first": "Asha", "last": "Rao", "born": "02.03.1991", "tel": "+91 98765 43210",
                            "sex": "F", "insurer_ref": "ABCD1234XYZ", "consent_flag": "Y"})
    rec = normalise(staged, "PORTAL")
    assert rec.dob == date(1991, 3, 2) and rec.phone10 == "9876543210" and rec.member_prefix.lower() == "abcd1234"
