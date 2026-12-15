"""One place that creates the language-model client: Anthropic by default, Groq when `LLM_PROVIDER=groq`.

The key is read from the environment and never logged. Both clients expose the same two calls the assistant uses
(`messages.parse` and `messages.stream`), so the copilot, the chat agent and onboarding do not know which one answers.
"""
from __future__ import annotations

import os

import anthropic

from .. import config
from .errors import AssistantUnavailable   # noqa: F401  (re-exported: callers use llm.AssistantUnavailable)


def client():
    provider = config.llm_provider()
    if not config.assistant_enabled():
        key = "GROQ_API_KEY" if provider == "groq" else "ANTHROPIC_API_KEY"
        raise AssistantUnavailable(f"AI assistance is not configured: set {key} in .env (the matching itself works without it)")
    if provider == "groq":
        from .groq import GroqClient
        return GroqClient(os.environ["GROQ_API_KEY"])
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
