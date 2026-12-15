"""The one error the assistant layer raises when a language model cannot be used (no key, no credit, rate limit, network)."""
from __future__ import annotations


class AssistantUnavailable(RuntimeError):
    """No API key configured, or the API could not be reached. The message is meant to be shown to a person."""
