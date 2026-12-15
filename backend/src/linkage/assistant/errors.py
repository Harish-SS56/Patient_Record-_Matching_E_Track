"""Errors raised by the language-model layer."""
from __future__ import annotations

# kind tells the failover layer what to do next:
#   quota / auth -> the provider will keep failing for a while: skip it for a longer cool-down
#   rate / down  -> try the next provider now, this one is worth another go in a minute
#   bad_output / other -> try the next provider, no cool-down
KINDS = ("quota", "auth", "rate", "down", "bad_output", "other")


class AssistantUnavailable(RuntimeError):
    """The language model cannot answer right now. The message is written for the person using the product."""

    def __init__(self, message: str, kind: str = "other"):
        super().__init__(message)
        self.kind = kind if kind in KINDS else "other"
