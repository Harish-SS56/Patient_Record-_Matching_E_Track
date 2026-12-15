"""CLAIMS: comma-separated, uppercase names truncated (last 14, first 10 characters), YYYYMMDD
dates, numeric gender code, state and zip only. member_number keeps the FIRST 8 characters."""
from __future__ import annotations

from .base import SourceAdapter, blank_to_none, parse_date

GENDER = {"1": "M", "2": "F", "0": None}


def parse(row: dict) -> dict:
    return {
        "key": row["claim_pt_id"],
        "given": blank_to_none(row["patient_first"]),
        "family": blank_to_none(row["patient_last"]),
        "dob": parse_date(row["dob"], "%Y%m%d"),
        "sex": GENDER.get((row["gender_code"] or "").strip()),
        "phone": blank_to_none(row["phone"]),
        "state": blank_to_none(row["state"]),
        "postal": blank_to_none(row["zip"]),
        "member_prefix": blank_to_none(row["member_number"]),
        "record_date": parse_date(row["service_date"], "%Y%m%d"),
    }


ADAPTER = SourceAdapter(code="CLAIMS", filename="claims.csv", delimiter=",", parse=parse,
                        description="Claims (names truncated, member number = first 8 characters)")
