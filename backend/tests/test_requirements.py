"""Every third-party package the application imports must be pinned in requirements.txt (what the Docker image installs).

A package that only the dev environment had (tests pull in httpx, for example) imported fine on a laptop and then failed with
ModuleNotFoundError inside the container.
"""
from __future__ import annotations

import ast
import importlib.metadata as md
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
SRC = BACKEND / "src" / "linkage"


def normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def pinned() -> set[str]:
    out = set()
    for line in (BACKEND / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.add(normalise(re.split(r"[=<>;\[ ]", line, maxsplit=1)[0]))
    return out


def imported_top_level() -> set[str]:
    mods = set()
    for path in SRC.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                mods.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                mods.add(node.module.split(".")[0])
    return {m for m in mods if m not in sys.stdlib_module_names and m != "linkage"}


def test_every_imported_package_is_pinned_for_the_container():
    providers = md.packages_distributions()
    pins = pinned()
    missing = {}
    for mod in sorted(imported_top_level()):
        dists = {normalise(d) for d in providers.get(mod, [])}
        if not dists:
            missing[mod] = "not installed in this environment"
        elif not dists & pins:
            missing[mod] = f"provided by {sorted(dists)}, none pinned in requirements.txt"
    assert not missing, missing
