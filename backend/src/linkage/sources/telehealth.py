"""TELEHEALTH: tab-delimited portal export, DD.MM.YYYY birth dates, ISO submitted date,
and an extra ABHA/external health identifier (14 digits, hyphenated as 91-XXXX-XXXX-XXXX).
member_ref keeps the trailing 6 characters of the member number."""
from __future__ import annotations

from .base import SourceAdapter, blank_to_none, parse_date


def split_full_name(value: str | None) -> tuple[str | None, str | None, str | None]:
    """'First [Middle] Last' -> (given, family, middle)."""
    value = blank_to_none(value)
    if not value:
        return None, None, None
    parts = value.split()
    if len(parts) == 1:
        return parts[0], None, None
    if len(parts) == 2:
        return parts[0], parts[1], None
    return parts[0], parts[-1], " ".join(parts[1:-1])


def parse(row: dict) -> dict:
    given, family, middle = split_full_name(row.get("full_name"))
    return {
        "key": row["portal_visit_id"],
        "given": given,
        "family": family,
        "middle": middle,
        "dob": parse_date(row.get("dob_dmy"), "%d.%m.%Y"),
        "sex": blank_to_none(row.get("gender")),
        "phone": blank_to_none(row.get("phone")),
        "street": blank_to_none(row.get("street_addr")),
        "city": blank_to_none(row.get("city")),
        "state": blank_to_none(row.get("state")),
        "postal": blank_to_none(row.get("pin_zip")),
        "member_suffix": blank_to_none(row.get("member_ref")),
        "external_health_id": blank_to_none(row.get("abha_id")),
        "record_date": parse_date(row.get("submitted_at"), "%Y-%m-%d"),
    }


ADAPTER = SourceAdapter(
    code="TELEHEALTH",
    filename="telehealth.tsv",
    delimiter="\t",
    parse=parse,
    description="Telehealth portal (tab-delimited, DD.MM.YYYY, ABHA external health ID)",
)
