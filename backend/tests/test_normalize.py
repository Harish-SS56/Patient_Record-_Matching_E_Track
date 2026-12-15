from datetime import date

import pytest

from linkage import normalize as N
from linkage.lexicon import canonical_given


@pytest.mark.parametrize("raw,expected", [
    ("  O'Brien ", "obrien"),
    ("Anne-Marie", "anne marie"),
    ("JOSÉ", "jose"),
    ("Dr. Smith", "smith"),
    ("", None),
    (None, None),
    ("unknown", None),
])
def test_clean_name(raw, expected):
    assert N.clean_name(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("M", "M"), ("male", "M"), ("Female", "F"), ("2", "F"), ("1", "M"), ("U", None), ("", None), (None, None),
])
def test_clean_sex(raw, expected):
    assert N.clean_sex(raw) == expected


def test_clean_dob_rejects_placeholders_and_impossible_dates():
    assert N.clean_dob(date(1900, 1, 1)) is None            # PHARM placeholder
    assert N.clean_dob(date(1970, 1, 1)) is None            # epoch default
    assert N.clean_dob(date(1875, 5, 5)) is None
    assert N.clean_dob(date(2030, 1, 1), today=date(2025, 1, 1)) is None   # born after the record
    assert N.clean_dob(date(1980, 3, 26)) == date(1980, 3, 26)
    assert N.clean_dob(None) is None


@pytest.mark.parametrize("raw,expected", [
    ("+91 72911 82805", "7291182805"),
    ("74836-48293", "7483648293"),
    ("(307) 520-1167", "3075201167"),
    ("+13724964803", "3724964803"),
    ("0000000000", None),                                   # CLINIC placeholder
    ("12345", None),
    (None, None),
])
def test_clean_phone(raw, expected):
    assert N.clean_phone(raw) == expected


def test_clean_street_expands_abbreviations_and_drops_units():
    a = N.clean_street("2359 Anne Motorway")
    b = N.clean_street("2359 ANNE Mtwy.")
    assert a == b == "2359 anne mtwy"
    assert N.clean_street("1379 Rachel Spurs #27") == N.clean_street("1379 Rachel Spurs")
    assert N.clean_street("420 Gandhi Nagar Apt 4B") == N.clean_street("420 Gandhi Ngr")
    assert N.clean_street("18 MG Marg") == N.clean_street("18 MG Mrg")
    assert N.clean_street("55 Lakeview Boulevard Suite 200") == N.clean_street("55 Lakeview Blvd.")
    assert N.clean_street("901 Oak Crossing") == N.clean_street("901 Oak Xing")
    assert N.clean_street("12 Hilltop Parkway Building 3") == N.clean_street("12 Hilltop Pkwy")
    assert N.clean_street("77 River View Gardens") == N.clean_street("77 River Vw Gdns")
    assert N.clean_street("UNKNOWN") is None                # HOSP placeholder


def test_clean_postal_keeps_digits_only():
    assert N.clean_postal("813 647") == "813647"
    assert N.clean_postal("") is None


def test_member_fragment_basics():
    assert N.clean_member_fragment("") is None
    assert N.clean_member_fragment(None) is None
    assert N.clean_member_fragment("  MCD53497 ").lower() == "mcd53497"


def test_clean_external_health_id():
    assert N.clean_external_health_id("91-1234-5678-9012") == "91123456789012"
    assert N.clean_external_health_id("91123456789012") == "91123456789012"
    assert N.clean_external_health_id("00000000000000") is None
    assert N.clean_external_health_id("12345") is None
    assert N.clean_external_health_id(None) is None


def test_nicknames_share_a_canonical_form():
    assert canonical_given("mike") == canonical_given("michael")
    assert canonical_given("bill") == canonical_given("william")
    assert canonical_given("zzzqx") == "zzzqx"


def test_normalise_input_splits_member_id_into_prefix_and_suffix():
    r = N.normalise_input({"given_name": "Asha", "family_name": "Rao", "member_id": "ABCD12345678WXYZ"}, "API", "k1")
    assert r.member_prefix and r.member_suffix
    assert r.member_prefix.lower().startswith("abcd1234")
    assert r.member_suffix.lower().endswith("5678wxyz")
    assert r.source == "API" and r.source_record_key == "k1"
