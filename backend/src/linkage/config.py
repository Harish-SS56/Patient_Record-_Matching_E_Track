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


def api_token() -> str | None:
    """Shared access token for /v1/*. Unset (the default) leaves the API open, which is right for a laptop demo only."""
    return os.environ.get("API_TOKEN") or None


def cors_origins() -> list[str]:
    """Origins allowed to call the API from a browser. Default: the Vite dev server. Set CORS_ORIGINS=https://app.example.com,..."""
    raw = os.environ.get("CORS_ORIGINS", "")
    listed = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    return listed or ["http://localhost:5173", "http://127.0.0.1:5173"]


DB_POOL_MAX = int(os.environ.get("DB_POOL_MAX", "10"))


def readonly_database_url() -> str | None:
    """Connection string of a database role that can only SELECT (db/readonly_role.sql), or None.

    When set, the assistant's `sql_query` tool runs on its own connection with that role, so even a query that got past the
    text guard could not write: the database refuses it.
    """
    return os.environ.get("READONLY_DATABASE_URL") or None


SOURCES_DIR = Path(os.environ.get("SOURCES_DIR", BACKEND_DIR / "sources.d"))   # declarative source specs (JSON)
MIGRATIONS_DIR = Path(os.environ.get("MIGRATIONS_DIR", BACKEND_DIR / "db" / "migrations"))
DATA_DIR = Path(os.environ.get("DATA_DIR", REPO_ROOT / "data"))
ARTIFACT_DIR = Path(os.environ.get("ARTIFACT_DIR", BACKEND_DIR / "models"))
PREDICTIONS_DIR = Path(os.environ.get("PREDICTIONS_DIR", REPO_ROOT / "predictions"))
DOCS_DIR = REPO_ROOT / "docs"
FRONTEND_DIST = Path(os.environ.get("FRONTEND_DIST", REPO_ROOT / "frontend" / "dist"))

# Optional AI assistance (reviewer copilot, chat agent). The matching pipeline never calls these models.
def llm_provider() -> str:
    """'anthropic' (default) or 'groq'. LLM_PROVIDER picks one; without it, whichever key is present (Anthropic first)."""
    choice = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if choice in ("anthropic", "groq"):
        return choice
    if not os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("GROQ_API_KEY"):
        return "groq"
    return "anthropic"


_DEFAULT_MODEL = {"anthropic": "claude-opus-5-5", "groq": "openai/gpt-oss-120b"}[llm_provider()]
COPILOT_MODEL = os.environ.get("COPILOT_MODEL", _DEFAULT_MODEL)     # anthropic default chosen by docs/evaluation/llm_adjudication.md
AGENT_MODEL = os.environ.get("AGENT_MODEL", _DEFAULT_MODEL)
COPILOT_EFFORT = os.environ.get("COPILOT_EFFORT", "medium")   # low | medium | high
AGENT_MAX_ROUNDS = int(os.environ.get("AGENT_MAX_ROUNDS", "8"))
ASSISTANT_RATE_PER_MIN = int(os.environ.get("ASSISTANT_RATE_PER_MIN", "30"))   # calls to the language model, all clients


def assistant_enabled() -> bool:
    """True when the chosen provider has a key. The key itself is never read, logged or returned."""
    return bool(os.environ.get("GROQ_API_KEY" if llm_provider() == "groq" else "ANTHROPIC_API_KEY"))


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
