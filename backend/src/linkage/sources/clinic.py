"""CLINIC: pipe-delimited, "LAST, FIRST M", MM/DD/YYYY, one-line address, masked insurance number
("XXXXXX1234": only the last 4 characters survive)."""
from __future__ import annotations

import re

from .base import SourceAdapter, blank_to_none, parse_date

_STATE_ZIP = re.compile(r"^(?P<state>[A-Za-z][A-Za-z .]*?)?\s*(?P<zip>\d{5,6})?$")


def split_name(value: str | None) -> tuple[str | None, str | None, str | None]:
    """'RAI, BALVAN' -> (given, family, middle). A trailing single letter is a middle initial."""
    value = blank_to_none(value)
    if not value:
        return None, None, None
    if "," in value:
        family, _, rest = value.partition(",")
        tokens = rest.split()
    else:                                         # no comma: assume "FIRST LAST"
        parts = value.split()
        family, tokens = (parts[-1], parts[:-1]) if len(parts) > 1 else (value, [])
    middle = None
    if len(tokens) > 1 and len(tokens[-1].strip(".")) == 1:
        middle = tokens.pop().strip(".")
    given = " ".join(tokens) or None
    return given, blank_to_none(family), middle


def split_address(value: str | None) -> dict:
    """'59, HANS PTH, THOOTHUKUDI, KERALA 813647' -> street / city / state / postal.
    The last comma part is 'STATE ZIP', the one before it the city, everything before that the street
    (Indian street lines can themselves contain a comma)."""
    value = blank_to_none(value)
    if not value:
        return {}
    parts = [p.strip() for p in value.split(",") if p.strip()]
    if len(parts) < 2:
        return {"street": value}
    m = _STATE_ZIP.match(parts[-1])
    if not m or not (m.group("state") or m.group("zip")):
        return {"street": value}
    out = {"state": m.group("state"), "postal": m.group("zip")}
    if len(parts) >= 3:
        out["city"] = parts[-2]
        out["street"] = ", ".join(parts[:-2])
    else:
        out["city"] = parts[0]
    return out


def parse(row: dict) -> dict:
    given, family, middle = split_name(row["patient_name"])
    addr = split_address(row["address"])
    ins = blank_to_none(row["insurance_no"])
    return {
        "key": row["reg_no"],
        "given": given, "family": family, "middle": middle,
        "dob": parse_date(row["birth_date"], "%m/%d/%Y"),
        "sex": blank_to_none(row["gender"]),
        "phone": blank_to_none(row["contact_no"]),
        "street": addr.get("street"), "city": addr.get("city"),
        "state": addr.get("state"), "postal": addr.get("postal"),
        "member_suffix": ins.lstrip("Xx*") if ins else None,
        "record_date": parse_date(row["reg_date"], "%m/%d/%Y"),
    }


ADAPTER = SourceAdapter(code="CLINIC", filename="clinic.psv", delimiter="|", parse=parse,
                        description="Clinic registration (member number masked to the last 4)")
