"""Settings, read from the environment (and a git-ignored .env at the repo root).

Only DATABASE_URL matters for the pipeline. Secrets such as ANTHROPIC_API_KEY are read by the
optional reviewer-assist module and never printed or logged.
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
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
@dataclass(frozen=True)
class Provider:
    name: str
    label: str
    kind: str                     # "anthropic" or "openai" (any OpenAI-compatible chat-completions server)
    key_env: str
    model: str
    base_url: str | None = None
    key_optional: bool = False    # a local server (Ollama, LM Studio) needs no key

    @property
    def api_key(self) -> str | None:
        return os.environ.get(self.key_env) or None


# Every provider is optional. Models can be changed with <NAME>_MODEL. The Hugging Face and NVIDIA defaults are starting
# points, not verified claims: run `python -m linkage llm-check` after adding a key to see which capabilities work.
_PRESETS: dict[str, dict] = {
    "anthropic": dict(label="Anthropic", kind="anthropic", key_env="ANTHROPIC_API_KEY", model="claude-opus-5-5"),
    "groq": dict(label="Groq", kind="openai", key_env="GROQ_API_KEY", base_url="https://api.groq.com/openai/v1", model="openai/gpt-oss-120b"),
    # Google Gemini through its OpenAI-compatible endpoint. One slot per key (GEMINI_API_KEY_1 .. _5): each free-tier key has its own
    # quota, so when one key runs out or is refused the chain moves to the next. The model is set once with GEMINI_MODEL.
    **{f"gemini{i}": dict(label=f"Gemini (key {i})", kind="openai", key_env=f"GEMINI_API_KEY_{i}",
                          base_url="https://generativelanguage.googleapis.com/v1beta/openai", model="gemini-3.5-flash-lite")
       for i in range(1, 6)},
    "nvidia": dict(label="NVIDIA NIM", kind="openai", key_env="NVIDIA_API_KEY", base_url="https://integrate.api.nvidia.com/v1",
                   model="meta/llama-3.3-70b-instruct"),
    "huggingface": dict(label="Hugging Face", kind="openai", key_env="HF_TOKEN", base_url="https://router.huggingface.co/v1",
                        model="openai/gpt-oss-120b"),
    # any other OpenAI-compatible server: OpenRouter, Ollama (http://localhost:11434/v1), vLLM, LM Studio ...
    "custom": dict(label="Custom endpoint", kind="openai", key_env="LLM_API_KEY", base_url=None, model="", key_optional=True),
}
_GEMINI_SLOTS = tuple(f"gemini{i}" for i in range(1, 6))
_DEFAULT_ORDER = ("anthropic", *_GEMINI_SLOTS, "groq", "nvidia", "huggingface", "custom")
_ENV_PREFIX = {"anthropic": "ANTHROPIC", "groq": "GROQ", "nvidia": "NVIDIA", "huggingface": "HF", "custom": "LLM",
               **dict.fromkeys(_GEMINI_SLOTS, "GEMINI")}
_ALIASES = {"gemini": list(_GEMINI_SLOTS)}      # LLM_PROVIDER=gemini or LLM_PROVIDERS=gemini,groq means "every Gemini key, in order"


def _expand(names: list[str]) -> list[str]:
    out: list[str] = []
    for n in names:
        out.extend(_ALIASES.get(n, [n]))
    return out


def provider(name: str) -> Provider:
    preset = _PRESETS[name]
    model = os.environ.get(f"{_ENV_PREFIX[name]}_MODEL") or preset["model"]
    base = os.environ.get("LLM_BASE_URL") if name == "custom" else preset.get("base_url")
    return Provider(name=name, label=preset["label"], kind=preset["kind"], key_env=preset["key_env"], model=model, base_url=base,
                    key_optional=preset.get("key_optional", False))


def _usable(p: Provider) -> bool:
    if p.name == "custom":
        return bool(p.base_url and p.model)
    return bool(p.api_key)


def provider_chain() -> list[Provider]:
    """Providers to try, in order. LLM_PROVIDERS="groq,nvidia" fixes the list; otherwise LLM_PROVIDER (if set) goes first and
    every other provider that has a key follows in the default order, so a provider whose quota runs out hands over to the next."""
    listed = _expand([n.strip().lower() for n in os.environ.get("LLM_PROVIDERS", "").split(",") if n.strip()])
    first = _expand([os.environ.get("LLM_PROVIDER", "").strip().lower()]) if os.environ.get("LLM_PROVIDER", "").strip() else []
    names = listed or first + [n for n in _DEFAULT_ORDER if n not in first]
    seen: list[str] = []
    for n in names:
        if n in _PRESETS and n not in seen:
            seen.append(n)
    return [p for p in (provider(n) for n in seen) if _usable(p)]


def llm_provider() -> str:
    """Name of the provider tried first (shown in the UI). 'anthropic' when nothing is configured."""
    chain = provider_chain()
    return chain[0].name if chain else "anthropic"


_PRIMARY = provider_chain()[0] if provider_chain() else provider("anthropic")
COPILOT_MODEL = os.environ.get("COPILOT_MODEL", _PRIMARY.model)     # the Claude default was chosen by docs/evaluation/llm_adjudication.md
AGENT_MODEL = os.environ.get("AGENT_MODEL", _PRIMARY.model)
COPILOT_EFFORT = os.environ.get("COPILOT_EFFORT", "medium")   # low | medium | high
AGENT_MAX_ROUNDS = int(os.environ.get("AGENT_MAX_ROUNDS", "8"))
ASSISTANT_RATE_PER_MIN = int(os.environ.get("ASSISTANT_RATE_PER_MIN", "30"))   # calls to the language model, all clients


def assistant_enabled() -> bool:
    """True when at least one provider is configured. Keys are never logged or returned."""
    return bool(provider_chain())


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
