"""Load source files into the insert-only source_record table."""
from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable
from pathlib import Path

import psycopg

from .normalize import NormalisedRecord, normalise
from .sources import ADAPTERS

COLUMNS = ("source_system_id, source_record_key, ingest_batch, partition, record_date, given_norm, given_canon, "
           "family_norm, middle_initial, dob, sex, phone10, street_norm, city_norm, state_norm, postal, "
           "member_prefix, member_suffix, external_health_id, raw")


def source_ids(conn: psycopg.Connection) -> dict[str, int]:
    return {code: sid for code, sid in conn.execute("SELECT code, source_system_id FROM source_system")}


def _row(rec: NormalisedRecord, sid: int, batch: str, partition: str | None) -> tuple:
    return (sid, rec.source_record_key, batch, partition, rec.record_date, rec.given, rec.given_canon, rec.family,
            rec.middle_initial, rec.dob, rec.sex, rec.phone10, rec.street, rec.city, rec.state, rec.postal,
            rec.member_prefix, rec.member_suffix, rec.external_health_id, json.dumps(rec.raw, default=str))


BUILTIN = ("HOSP", "CLINIC", "PHARM", "CLAIMS")


def default_sources(data_dir: Path) -> list[str]:
    """The four built-in sources always (a missing file is an error); onboarded sources only when their file is present."""
    return [c for c, a in ADAPTERS.items() if c in BUILTIN or (Path(data_dir) / a.filename).exists()]


def iter_normalised(data_dir: Path, sources: Iterable[str] | None = None):
    for code in sources or default_sources(data_dir):
        for staged in ADAPTERS[code].read(data_dir):
            yield normalise(staged, code)


def ingest_directory(
    conn: psycopg.Connection,
    data_dir: Path,
    *,
    batch: str = "initial",
    partition_of: Callable[[str, str], str | None] | None = None,
    sources: Iterable[str] | None = None,
) -> Counter:
    """COPY every record of the chosen sources in one transaction. Returns row counts per source."""
    sids = source_ids(conn)
    counts: Counter = Counter()
    with conn.transaction():
        with conn.cursor() as cur:
            with cur.copy(f"COPY source_record ({COLUMNS}) FROM STDIN") as copy:
                for rec in iter_normalised(data_dir, sources):
                    part = partition_of(rec.source, rec.source_record_key) if partition_of else None
                    copy.write_row(_row(rec, sids[rec.source], batch, part))
                    counts[rec.source] += 1
    return counts


def insert_record(conn: psycopg.Connection, rec: NormalisedRecord, *, batch: str, partition: str | None = None) -> int:
    """Insert one record (API / late batches) and return its record_id."""
    sid = source_ids(conn)[rec.source]
    row = _row(rec, sid, batch, partition)
    placeholders = ", ".join(["%s"] * len(row))
    cur = conn.execute(f"INSERT INTO source_record ({COLUMNS}) VALUES ({placeholders}) RETURNING record_id", row)
    return cur.fetchone()[0]
