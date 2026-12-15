"""Registry of source adapters. To add a source: write sources/<name>.py with an ADAPTER, import it
here, add one row to source_system in a new migration, and add a sample row to tests/test_sources.py."""
from __future__ import annotations

from . import claims, clinic, hosp, pharm, telehealth
from .base import SourceAdapter

ADAPTERS: dict[str, SourceAdapter] = {
    a.code: a for a in (hosp.ADAPTER, clinic.ADAPTER, pharm.ADAPTER, claims.ADAPTER, telehealth.ADAPTER)
}

__all__ = ["ADAPTERS", "SourceAdapter"]
