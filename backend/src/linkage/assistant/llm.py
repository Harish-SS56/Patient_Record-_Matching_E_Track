"""One place that creates the language-model client: every configured provider, tried in order (see failover.py).

Keys are read from the environment and never logged. The client offers the two calls the assistant uses (`messages.parse` and
`messages.stream`), so the copilot, the chat agent and onboarding do not know which provider answers.
"""
from __future__ import annotations

import anthropic

from .errors import AssistantUnavailable  # noqa: F401  (re-exported: callers use llm.AssistantUnavailable)
from .failover import FailoverClient


def client(*, strict: bool = False) -> FailoverClient:
    """Raises AssistantUnavailable (naming the missing keys) when no provider is configured.

    strict=True uses the first provider only. An experiment that compares named models must not have another provider answer
    in the middle of it."""
    from .. import config
    chain = config.provider_chain()
    return FailoverClient(chain[:1] if strict else chain)


def explain_error(exc: Exception) -> str:
    """A reader-friendly reason for a failed language-model request (billing, key, limits, network)."""
    text = str(exc).lower()
    if isinstance(exc, anthropic.BadRequestError) and "credit balance" in text:
        return "The AI service has no credit left on this API key. Top up the Anthropic account and try again."
    if isinstance(exc, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return "The Anthropic API key was rejected. Check ANTHROPIC_API_KEY."
    if isinstance(exc, anthropic.RateLimitError):
        return "The AI service is rate limited right now. Try again in a minute."
    if isinstance(exc, (anthropic.APIConnectionError, anthropic.APITimeoutError)):
        return "Could not reach the AI service. Check the network connection."
    return f"The AI service request failed ({exc.__class__.__name__})."
