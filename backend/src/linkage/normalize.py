"""Turn the staged fields of any source into one NormalisedRecord.

Adapters (linkage.sources) handle format-specific parsing: delimiters, name layouts, date formats,
address layouts. This module handles cleaning that is the same for every source: case, accents,
punctuation, placeholders, phone digits, street abbreviations, member-number fragments.

Everything here is a pure function with no I/O, so it is cheap to unit-test.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

from . import lexicon

MIN_DOB = date(1901, 1, 1)
PLACEHOLDER_PHONES = {"0000000000", "1234567890", "9999999999", "1111111111", "0123456789"}

# Characters NFKD cannot decompose, folded before the ASCII step so that "Søren" gives "soren" rather than "sren". Typographic
# apostrophes and dashes become the plain ones: the ASCII step used to delete them, so "D’Alia" and "D'Alia" cleaned differently
# in streets and "Hubli–Dharwad" ran together while "Hubli-Dharwad" did not.
_FOLD = {ord(k): v for k, v in {
    "ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ð": "d", "Ð": "D", "ħ": "h", "Ħ": "H", "ı": "i",
    "þ": "th", "Þ": "th", "ß": "ss", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE",
    "’": "'", "‘": "'", "ʼ": "'", "`": "'", "´": "'",
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "―": "-", "−": "-",
}.items()}
_EXTENSION = re.compile(r"\s*(?:ext\.?|extn\.?|extension|x|#)\s*\d{1,6}\s*$", re.I)
_NON_ALPHA = re.compile(r"[^a-z ]")
_NON_ALNUM = re.compile(r"[^a-z0-9 ]")
_DIGITS = re.compile(r"\D")
_UNIT_MARKERS = {"apt", "ste", "unit", "fl", "flat", "bldg", "rm", "room"}


@dataclass(slots=True)
class NormalisedRecord:
    source: str
    source_record_key: str
    record_date: date | None = None
    given: str | None = None
    given_canon: str | None = None
    family: str | None = None
    middle_initial: str | None = None
    dob: date | None = None
    sex: str | None = None
    phone10: str | None = None
    street: str | None = None
    city: str | None = None
    state: str | None = None
    postal: str | None = None
    member_prefix: str | None = None
    member_suffix: str | None = None
    external_health_id: str | None = None
    raw: dict = field(default_factory=dict)


def _ascii_lower(value) -> str:
    s = unicodedata.normalize("NFKD", str(value).translate(_FOLD)).encode("ascii", "ignore").decode()
    return s.lower()


def clean_name(value) -> str | None:
    if value is None:
        return None
    s = _ascii_lower(value).replace("-", " ").replace("'", "")
    s = _NON_ALPHA.sub(" ", s)
    tokens = [t for t in s.split() if t not in lexicon.HONORIFICS]
    s = " ".join(tokens)
    if not s or s in lexicon.NAME_PLACEHOLDERS:
        return None
    return s


def clean_sex(value) -> str | None:
    if value is None:
        return None
    s = str(value).strip().lower()
    if s in {"m", "male", "1", "man"}:
        return "M"
    if s in {"f", "female", "2", "woman"}:
        return "F"
    return None


def clean_dob(value: date | None, today: date | None = None) -> date | None:
    if value is None:
        return None
    today = today or date.today()
    if value < MIN_DOB or value > today:
        return None
    if value == date(1900, 1, 1) or value == date(1970, 1, 1):   # system default dates
        return None
    return value


def clean_phone(value) -> str | None:
    if value is None:
        return None
    digits = _DIGITS.sub("", _EXTENSION.sub("", str(value)))      # "555-123-4567 ext. 89": the extension is not part of the number
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits[0] in "01":                  # US country code 1, or the trunk 0 Indian numbers are dialled with
        digits = digits[1:]
    if len(digits) != 10 or digits in PLACEHOLDER_PHONES or len(set(digits)) == 1:
        return None
    return digits


def clean_street(value) -> str | None:
    if value is None:
        return None
    s = _ascii_lower(value).replace("'", "").replace("#", " apt ")
    s = _NON_ALNUM.sub(" ", s)
    tokens = [lexicon.STREET_CANON.get(t, t) for t in s.split()]
    for i, t in enumerate(tokens):          # drop a trailing unit designator, keep a leading "flat 12"
        if i > 0 and t in _UNIT_MARKERS:
            tokens = tokens[:i]
            break
    s = " ".join(tokens)
    if not s or s in lexicon.ADDRESS_PLACEHOLDERS:
        return None
    return s


def clean_city(value) -> str | None:
    if value is None:
        return None
    s = _NON_ALPHA.sub(" ", _ascii_lower(value).replace("'", "").replace("-", " "))
    s = " ".join(s.split())
    return s if s and s not in lexicon.ADDRESS_PLACEHOLDERS else None


def clean_state(value) -> str | None:
    return clean_city(value)


def clean_postal(value) -> str | None:
    if value is None:
        return None
    digits = _DIGITS.sub("", str(value))
    if len(digits) == 9:                                            # US ZIP+4: the first five digits are the ZIP
        digits = digits[:5]
    return digits if len(digits) in (5, 6) and len(set(digits)) > 1 else None


def clean_member_fragment(value, min_len: int = 3) -> str | None:
    if value is None:
        return None
    s = re.sub(r"[^A-Z0-9]", "", str(value).upper())
    return s if len(s) >= min_len else None


def clean_external_health_id(value) -> str | None:
    """Normalise 14-digit ABHA / external health IDs; reject invalid lengths or repeated digits."""
    if value is None:
        return None
    digits = _DIGITS.sub("", str(value))
    return digits if len(digits) == 14 and len(set(digits)) > 1 else None


def normalise(staged: dict, source: str) -> NormalisedRecord:
    """`staged` holds the fields an adapter extracted (strings, plus parsed dates)."""
    given = clean_name(staged.get("given"))
    middle = clean_name(staged.get("middle"))
    rec = NormalisedRecord(
        source=source,
        source_record_key=str(staged["key"]),
        record_date=staged.get("record_date"),
        given=given,
        given_canon=lexicon.canonical_given(given),
        family=clean_name(staged.get("family")),
        middle_initial=middle[0].upper() if middle else None,
        dob=clean_dob(staged.get("dob"), staged.get("record_date") or None),
        sex=clean_sex(staged.get("sex")),
        phone10=clean_phone(staged.get("phone")),
        street=clean_street(staged.get("street")),
        city=clean_city(staged.get("city")),
        state=clean_state(staged.get("state")),
        postal=clean_postal(staged.get("postal")),
        member_prefix=clean_member_fragment(staged.get("member_prefix")),
        member_suffix=clean_member_fragment(staged.get("member_suffix")),
        external_health_id=clean_external_health_id(staged.get("external_health_id")),
        raw=staged.get("raw", {}),
    )
    return rec


def normalise_input(fields: dict, source: str = "API", key: str = "-") -> NormalisedRecord:
    """Normalise a record given in the canonical input shape (used by the API; sources use adapters).

    fields: given_name, family_name, middle_name, dob (date), sex, phone, address_line1, city, state,
    postal_code, member_id (full number) or member_prefix / member_suffix (fragments), record_date.
    """
    member_id = clean_member_fragment(fields.get("member_id"))
    prefix = fields.get("member_prefix") or (member_id[:8] if member_id else None)
    suffix = fields.get("member_suffix") or (member_id[-8:] if member_id else None)
    return normalise({
        "key": key, "given": fields.get("given_name"), "family": fields.get("family_name"),
        "middle": fields.get("middle_name"), "dob": fields.get("dob"), "sex": fields.get("sex"),
        "phone": fields.get("phone"), "street": fields.get("address_line1"), "city": fields.get("city"),
        "state": fields.get("state"), "postal": fields.get("postal_code"),
        "member_prefix": prefix, "member_suffix": suffix,
        "external_health_id": fields.get("external_health_id"),
        "record_date": fields.get("record_date"),
        "raw": fields.get("raw", {}),
    }, source)
