"""HOSP: comma-separated, ISO dates, separate name columns, structured address.
member_id keeps the LAST 8 characters of the member number."""
from __future__ import annotations

from .base import SourceAdapter, blank_to_none, parse_date


def parse(row: dict) -> dict:
    return {
        "key": row["mrn"],
        "given": blank_to_none(row["first_name"]),
        "family": blank_to_none(row["last_name"]),
        "middle": blank_to_none(row["middle_name"]),
        "dob": parse_date(row["dob"], "%Y-%m-%d"),
        "sex": blank_to_none(row["sex"]),            # 'U' is mapped to missing by the normaliser
        "phone": blank_to_none(row["phone"]),
        "street": blank_to_none(row["addr_line1"]),  # addr_line2 (unit) is kept only in raw
        "city": blank_to_none(row["city"]),
        "state": blank_to_none(row["state"]),
        "postal": blank_to_none(row["postal_code"]),
        "member_suffix": blank_to_none(row["member_id"]),
        "record_date": parse_date(row["visit_date"], "%Y-%m-%d"),
    }


ADAPTER = SourceAdapter(code="HOSP", filename="hosp.csv", delimiter=",", parse=parse,
                        description="Hospital registration (member id = last 8 characters)")
