"""PHARM: comma-separated, "First Last" in one column, DD/MM/YYYY, country-code phones.
plan_id keeps the FIRST 6 characters of the member number."""
from __future__ import annotations

from .base import SourceAdapter, blank_to_none, parse_date


def split_name(value: str | None) -> tuple[str | None, str | None]:
    value = blank_to_none(value)
    if not value:
        return None, None
    parts = value.split()
    if len(parts) == 1:
        return parts[0], None
    return parts[0], " ".join(parts[1:])


def parse(row: dict) -> dict:
    given, family = split_name(row["name"])
    return {
        "key": row["rx_id"],
        "given": given, "family": family,
        "dob": parse_date(row["dob"], "%d/%m/%Y"),
        "sex": blank_to_none(row["sex"]),
        "phone": blank_to_none(row["mobile"]),
        "street": blank_to_none(row["street"]),     # a "#27" unit marker is dropped by the normaliser
        "city": blank_to_none(row["city"]),
        "state": blank_to_none(row["state"]),
        "postal": blank_to_none(row["zip"]),
        "member_prefix": blank_to_none(row["plan_id"]),
        "record_date": parse_date(row["fill_date"], "%Y-%m-%d"),
    }


ADAPTER = SourceAdapter(code="PHARM", filename="pharm.csv", delimiter=",", parse=parse,
                        description="Pharmacy (plan id = first 6 characters of the member number)")
