"""The adapter contract. Adding a source system = one new module that defines an ADAPTER and one
line in sources/__init__.py (plus a row in source_system, added by a migration).

An adapter knows only its own file layout. It returns *staged* fields (strings and parsed dates);
cleaning shared by all sources happens in linkage.normalize.
"""
from __future__ import annotations

import csv
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path


@dataclass(frozen=True)
class SourceAdapter:
    code: str                                   # matches source_system.code
    filename: str
    delimiter: str
    parse: Callable[[dict], dict]               # raw row -> staged fields (must include "key")
    encoding: str = "utf-8"
    description: str = ""

    def read(self, directory: Path) -> Iterator[dict]:
        path = Path(directory) / self.filename
        with path.open(newline="", encoding=self.encoding) as fh:
            for row in csv.DictReader(fh, delimiter=self.delimiter):
                staged = self.parse(row)
                staged["raw"] = dict(row)
                yield staged


def parse_date(value: str | None, fmt: str) -> date | None:
    if not value or not value.strip():
        return None
    try:
        return datetime.strptime(value.strip(), fmt).date()
    except ValueError:
        return None


def blank_to_none(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None
