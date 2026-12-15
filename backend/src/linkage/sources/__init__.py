"""Registry of source adapters. To add a source, either describe it in a JSON spec (`python -m linkage onboard-source`,
no code needed) or write sources/<name>.py with an ADAPTER, import it here and add a sample row to tests/test_sources.py."""
from __future__ import annotations

from . import claims, clinic, hosp, pharm, telehealth
from .base import SourceAdapter
from .declarative import build_adapter, load_specs

ADAPTERS: dict[str, SourceAdapter] = {
    a.code: a for a in (hosp.ADAPTER, clinic.ADAPTER, pharm.ADAPTER, claims.ADAPTER, telehealth.ADAPTER)
}
# Sources described by a JSON spec in backend/sources.d/ (see sources/declarative.py and `onboard-source`)
for _spec in load_specs().values():
    ADAPTERS.setdefault(_spec.code, build_adapter(_spec))

__all__ = ["ADAPTERS", "SourceAdapter"]
