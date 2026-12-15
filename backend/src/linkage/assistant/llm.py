"""One place that creates the Anthropic client. The key is read from the environment by the SDK and never touched here."""
from __future__ import annotations

import anthropic

from .. import config


class AssistantUnavailable(RuntimeError):
    """No API key configured, or the API could not be reached."""


def client() -> anthropic.Anthropic:
    if not config.assistant_enabled():
        raise AssistantUnavailable("AI assistance is not configured: set ANTHROPIC_API_KEY in .env (the matching itself "
                                   "works without it)")
    return anthropic.Anthropic(max_retries=2, timeout=90.0)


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
