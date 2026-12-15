"""Settings, read from the environment (and a git-ignored .env at the repo root).

Only DATABASE_URL matters for the pipeline. Secrets such as ANTHROPIC_API_KEY are read by the
optional reviewer-assist module and never printed or logged.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from dotenv import load_dotenv

# backend/src/linkage/config.py -> repo root is three levels above the package directory
PACKAGE_DIR = Path(__file__).resolve().parent
BACKEND_DIR = PACKAGE_DIR.parents[1]
REPO_ROOT = BACKEND_DIR.parent

load_dotenv(REPO_ROOT / ".env", override=False)

DEFAULT_DATABASE_URL = "postgresql://linkage:linkage@localhost:5432/linkage"


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


MIGRATIONS_DIR = Path(os.environ.get("MIGRATIONS_DIR", BACKEND_DIR / "db" / "migrations"))
DATA_DIR = Path(os.environ.get("DATA_DIR", REPO_ROOT / "data"))
ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", BACKEND_DIR / "models"))
PREDICTIONS_DIR = Path(os.environ.get("PREDICTIONS_DIR", REPO_ROOT / "predictions"))
DOCS_DIR = REPO_ROOT / "docs"
FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST", REPO_ROOT / "frontend" / "dist"))

def _git_sha() -> str:
    """Docker builds pass GIT_SHA; a plain checkout asks git; anything else is 'unknown'."""
    if os.environ.get("GIT_SHA"):
        return os.environ["GIT_SHA"]
    try:
        out = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                             text=True, timeout=3, check=True)
        return out.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


GIT_SHA = _git_sha()
