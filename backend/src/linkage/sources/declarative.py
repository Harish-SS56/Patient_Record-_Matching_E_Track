"""A source described by data instead of code.

Most sources differ from the existing ones only in layout: which column holds what, how dates are written, whether the
name is one column or two. SourceSpec captures exactly those choices in a small, validated, human-readable JSON file, and
build_adapter() turns it into the same SourceAdapter the hand-written sources use. A spec can be written by hand, proposed
by the onboarding assistant (onboarding.py) or reviewed and edited; either way a person approves it before it is saved.

Specs live in backend/sources.d/<CODE>.json and are loaded when linkage.sources is imported.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .. import config
from .base import SourceAdapter, blank_to_none, parse_date
from .clinic import split_address, split_name

DELIMITERS = {",", "|", "\t", ";"}


def _check_date_format(fmt: str) -> None:
    """Reject a date format that cannot write a date and read it back.

    Writing alone is not a test: on Windows an unknown directive such as %Q makes strftime raise, but on Linux it is copied
    to the output unchanged. strptime rejects it on every platform, and the round trip also catches formats that drop the
    year, month or day.
    """
    sample = date(2001, 2, 3)
    try:
        back = datetime.strptime(sample.strftime(fmt), fmt).date()
    except ValueError as exc:
        raise ValueError(f"bad date format {fmt!r}") from exc
    if back != sample:
        raise ValueError(f"date format {fmt!r} does not keep the year, month and day")


class SexValue(BaseModel):
    raw: str = Field(description="The value as written in the file, for example 'F' or '2'")
    value: Literal["M", "F"]


class SourceSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]*$", max_length=20, description="Short upper-case source code, for example LAB")
    description: str = Field(max_length=300)
    filename: str = Field(description="File name inside the data directory")
    delimiter: str = Field(description="One of: comma, pipe, tab, semicolon (as the character)")
    encoding: str = "utf-8"
    key_column: str = Field(description="Column that uniquely identifies a row in this source")

    name_layout: Literal["separate", "last_comma_first", "first_last", "none"]
    given_column: str | None = None
    family_column: str | None = None
    middle_column: str | None = None
    full_name_column: str | None = None

    dob_column: str | None = None
    dob_format: str | None = Field(None, description="strptime format, for example %d.%m.%Y")
    sex_column: str | None = None
    sex_values: list[SexValue] = Field(default_factory=list, description="Every distinct raw value that means M or F")
    phone_column: str | None = None

    address_layout: Literal["separate", "one_line", "none"] = "none"
    street_column: str | None = None
    city_column: str | None = None
    state_column: str | None = None
    postal_column: str | None = None
    address_column: str | None = Field(None, description="One column like 'street, city, STATE 12345' (one_line layout)")

    member_column: str | None = None
    member_keep: Literal["prefix", "suffix", "full", "none"] = Field(
        "none", description="Which part of the insurance member number this column holds. 'none' when it is unclear.")
    record_date_column: str | None = None
    record_date_format: str | None = None
    notes: str = Field("", description="Assumptions and open questions for the reviewer")

    @model_validator(mode="after")
    def _consistent(self) -> SourceSpec:
        if self.delimiter not in DELIMITERS:
            raise ValueError(f"delimiter must be one of {sorted(DELIMITERS)}")
        if self.name_layout == "separate" and not (self.given_column or self.family_column):
            raise ValueError("name_layout 'separate' needs given_column and/or family_column")
        if self.name_layout in ("last_comma_first", "first_last") and not self.full_name_column:
            raise ValueError(f"name_layout '{self.name_layout}' needs full_name_column")
        if self.address_layout == "one_line" and not self.address_column:
            raise ValueError("address_layout 'one_line' needs address_column")
        if self.dob_column and not self.dob_format:
            raise ValueError("dob_column needs dob_format")
        if self.record_date_column and not self.record_date_format:
            raise ValueError("record_date_column needs record_date_format")
        if self.member_keep != "none" and not self.member_column:
            raise ValueError("member_keep needs member_column")
        for fmt in (self.dob_format, self.record_date_format):
            if fmt:
                _check_date_format(fmt)
        return self

    def columns_used(self) -> list[str]:
        cols = [self.key_column, self.given_column, self.family_column, self.middle_column, self.full_name_column,
                self.dob_column, self.sex_column, self.phone_column, self.street_column, self.city_column,
                self.state_column, self.postal_column, self.address_column, self.member_column, self.record_date_column]
        return [c for c in cols if c]


def _get(row: dict, column: str | None) -> str | None:
    return blank_to_none(row.get(column)) if column else None


def make_parser(spec: SourceSpec):
    sex = {v.raw.strip().upper(): v.value for v in spec.sex_values}

    def parse(row: dict) -> dict:
        out: dict = {"key": row[spec.key_column]}
        if spec.name_layout == "separate":
            out.update(given=_get(row, spec.given_column), family=_get(row, spec.family_column), middle=_get(row, spec.middle_column))
        elif spec.name_layout == "last_comma_first":
            given, family, middle = split_name(_get(row, spec.full_name_column))
            out.update(given=given, family=family, middle=middle)
        elif spec.name_layout == "first_last":
            given, family, middle = split_name(_get(row, spec.full_name_column) and _no_comma(_get(row, spec.full_name_column)))
            out.update(given=given, family=family, middle=middle)
        if spec.dob_column:
            out["dob"] = parse_date(row.get(spec.dob_column), spec.dob_format)
        if spec.sex_column:
            raw = _get(row, spec.sex_column)
            out["sex"] = sex.get(raw.upper()) if raw else None
        out["phone"] = _get(row, spec.phone_column)
        if spec.address_layout == "separate":
            out.update(street=_get(row, spec.street_column), city=_get(row, spec.city_column),
                       state=_get(row, spec.state_column), postal=_get(row, spec.postal_column))
        elif spec.address_layout == "one_line":
            out.update(split_address(_get(row, spec.address_column)))
        member = _get(row, spec.member_column)
        if member and spec.member_keep != "none":
            cleaned = re.sub(r"[^A-Za-z0-9]", "", member.lstrip("Xx*"))      # masked leading characters carry no information
            if spec.member_keep == "prefix":
                out["member_prefix"] = member
            elif spec.member_keep == "suffix":
                out["member_suffix"] = cleaned
            else:
                full = re.sub(r"[^A-Za-z0-9]", "", member).upper()
                out["member_prefix"], out["member_suffix"] = full[:8], full[-8:]
        if spec.record_date_column:
            out["record_date"] = parse_date(row.get(spec.record_date_column), spec.record_date_format)
        return out

    return parse


def _no_comma(value: str) -> str:
    """'Raj, Ishita' written in a 'first last' column is unusual; keep what split_name does for no-comma values."""
    return value.replace(",", " ")


def build_adapter(spec: SourceSpec) -> SourceAdapter:
    return SourceAdapter(code=spec.code, filename=spec.filename, delimiter=spec.delimiter, parse=make_parser(spec),
                         encoding=spec.encoding, description=spec.description)


def load_specs(directory: Path | None = None) -> dict[str, SourceSpec]:
    directory = directory or config.SOURCES_DIR
    specs: dict[str, SourceSpec] = {}
    for path in sorted(directory.glob("*.json")) if directory.exists() else []:
        spec = SourceSpec.model_validate(json.loads(path.read_text(encoding="utf-8")))
        specs[spec.code] = spec
    return specs


def save_spec(spec: SourceSpec, directory: Path | None = None) -> Path:
    directory = directory or config.SOURCES_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{spec.code}.json"
    path.write_text(json.dumps(spec.model_dump(), indent=2) + "\n", encoding="utf-8")
    return path
