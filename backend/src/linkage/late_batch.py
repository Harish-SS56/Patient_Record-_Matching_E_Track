"""Late-batch incremental ingestion and linking without re-running full clustering.

Each incoming record is normalised via its SourceAdapter and linked against already-stored
entities through `incremental.link_record` (indexed SQL blocking + calibrated model + advisory
locks), leaving existing entities and links intact unless a reviewer resolves a queued bridge.
"""
from __future__ import annotations

import csv
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import psycopg

from . import incremental
from .model import PairModel
from .normalize import NormalisedRecord, normalise
from .sources import ADAPTERS


def iter_source_file(path: Path, source: str) -> list[NormalisedRecord]:
    """Parse and normalise all records from a single source file using its registered adapter."""
    adapter = ADAPTERS[source]
    out: list[NormalisedRecord] = []
    with Path(path).open(newline="", encoding=adapter.encoding) as fh:
        for row in csv.DictReader(fh, delimiter=adapter.delimiter):
            staged = adapter.parse(row)
            staged["raw"] = dict(row)
            out.append(normalise(staged, source))
    return out


def run_late_batch(
    conn: psycopg.Connection,
    model: PairModel,
    records: list[NormalisedRecord],
    *,
    batch: str = "late_batch",
    model_version_id: int | None = None,
    partition_of: Callable[[str, str], str | None] | None = None,
    limit: int | None = None,
    log=print,
) -> dict:
    """Link a late batch record-by-record against existing stored entities."""
    selected = records[:limit] if limit is not None else records
    actions: Counter = Counter()
    linked_ids: list[int] = []
    needs_review = 0
    t0 = time.perf_counter()

    for rec in selected:
        part = partition_of(rec.source, rec.source_record_key) if partition_of else None
        res = incremental.link_record(
            conn,
            model,
            rec,
            batch=batch,
            partition=part,
            model_version_id=model_version_id,
        )
        actions[res["action"]] += 1
        linked_ids.append(res["record_id"])
        if res["needs_review"]:
            needs_review += 1

    elapsed = time.perf_counter() - t0
    n = len(selected)
    summary = {
        "batch": batch,
        "records": n,
        "actions": dict(actions),
        "needs_review": needs_review,
        "seconds": round(elapsed, 3),
        "ms_per_record": round((elapsed * 1000.0 / n) if n else 0.0, 2),
        "record_ids": linked_ids,
    }
    log(
        f"late-batch '{batch}': {n} records linked in {summary['seconds']}s "
        f"({summary['ms_per_record']} ms/rec); actions={summary['actions']}, queued={needs_review}"
    )
    return summary
