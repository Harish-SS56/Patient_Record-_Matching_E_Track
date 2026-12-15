"""Try the configured providers in order, so a quota or an outage at one does not switch the assistant off.

`FailoverClient` offers the same two calls as the Anthropic client (`messages.parse`, `messages.stream`). A provider that
fails is remembered for a while (a spent daily quota or a rejected key is skipped for longer than a rate limit) and the
next one is tried. The model asked for by the caller applies to the first provider only; every other provider uses its own
configured model. Nothing here decides anything about patients: it only chooses who answers a question.
"""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import anthropic

from .. import config
from ..observability import log
from .errors import AssistantUnavailable

COOLDOWN_SECONDS = {"quota": 30 * 60, "auth": 60 * 60, "rate": 60, "down": 60, "bad_output": 0, "other": 0}
_down_until: dict[str, float] = {}
_lock = threading.Lock()


def reset_cooldowns() -> None:
    with _lock:
        _down_until.clear()


def cooling(name: str) -> float:
    """Seconds until this provider is tried first again (0 when it is available)."""
    with _lock:
        return max(0.0, _down_until.get(name, 0.0) - time.monotonic())


def _mark(name: str, kind: str) -> None:
    seconds = COOLDOWN_SECONDS.get(kind, 0)
    if seconds:
        with _lock:
            _down_until[name] = time.monotonic() + seconds


def convert_anthropic_error(exc: anthropic.APIError) -> AssistantUnavailable:
    text = str(exc).lower()
    if isinstance(exc, anthropic.BadRequestError) and "credit balance" in text:
        return AssistantUnavailable("The Anthropic account has no credit left.", "quota")
    if isinstance(exc, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return AssistantUnavailable("The Anthropic API key was rejected. Check ANTHROPIC_API_KEY.", "auth")
    if isinstance(exc, anthropic.RateLimitError):
        return AssistantUnavailable("The Anthropic service is rate limited right now. Try again in a minute.", "rate")
    if isinstance(exc, (anthropic.APIConnectionError, anthropic.APITimeoutError)):
        return AssistantUnavailable("Could not reach the Anthropic service. Check the network connection.", "down")
    if isinstance(exc, anthropic.InternalServerError):
        return AssistantUnavailable("The Anthropic service had an error. Try again in a moment.", "down")
    return AssistantUnavailable(f"The Anthropic request failed ({exc.__class__.__name__}).", "other")


def _build(p: config.Provider):
    if p.kind == "anthropic":
        return anthropic.Anthropic(max_retries=2, timeout=90.0)
    from .openai_compat import OpenAICompatClient
    return OpenAICompatClient(p.api_key, base_url=p.base_url or "", label=p.label, key_env=p.key_env)


def plain_messages(messages: list[dict]) -> list[dict]:
    """Assistant content blocks made by one provider's client must be readable by another's: turn plain objects into dicts."""
    out = []
    for m in messages:
        content = m["content"]
        if isinstance(content, list):
            blocks = []
            for b in content:
                if isinstance(b, dict) or hasattr(b, "model_dump"):
                    blocks.append(b)
                elif getattr(b, "type", "") == "tool_use":
                    block = {"type": "tool_use", "id": b.id, "name": b.name, "input": b.input}
                    if getattr(b, "extra_content", None):        # Gemini 3's thought signature: the next request fails without it
                        block["extra_content"] = b.extra_content
                    blocks.append(block)
                else:
                    blocks.append({"type": "text", "text": getattr(b, "text", "")})
            m = {**m, "content": blocks}
        out.append(m)
    return out


class FailoverClient:
    def __init__(self, chain: list[config.Provider] | None = None):
        self.chain = chain if chain is not None else config.provider_chain()
        if not self.chain:
            raise AssistantUnavailable("AI assistance is not configured: set a provider key in .env (ANTHROPIC_API_KEY, GEMINI_API_KEY_1, "
                                       "GROQ_API_KEY, NVIDIA_API_KEY, HF_TOKEN, or LLM_BASE_URL with LLM_MODEL)")
        self._clients: dict[str, object] = {}
        self.messages = _Messages(self)

    def client_for(self, p: config.Provider):
        if p.name not in self._clients:
            self._clients[p.name] = _build(p)
        return self._clients[p.name]

    def order(self) -> list[config.Provider]:
        """Available providers first (in the configured order), then the ones cooling down, as a last resort."""
        return [p for p in self.chain if not cooling(p.name)] + [p for p in self.chain if cooling(p.name)]

    def model_for(self, p: config.Provider, asked: str) -> str:
        return asked if p is self.chain[0] else p.model

    def exhausted(self, failures: list[tuple[config.Provider, AssistantUnavailable]]) -> AssistantUnavailable:
        if len(failures) == 1:
            return failures[0][1]
        why = " ".join(f"{p.label}: {e}" for p, e in failures)
        return AssistantUnavailable(f"No AI provider could answer. {why}", failures[-1][1].kind)


class _Messages:
    def __init__(self, fc: FailoverClient):
        self._fc = fc

    def parse(self, *, model: str, messages: list[dict], **kwargs) -> SimpleNamespace:
        fc, failures, last = self._fc, [], None
        for p in fc.order():
            used = fc.model_for(p, model)
            try:
                resp = fc.client_for(p).messages.parse(model=used, messages=plain_messages(messages), **kwargs)
            except anthropic.APIError as exc:
                err = convert_anthropic_error(exc)
            except AssistantUnavailable as exc:
                err = exc
            else:
                last = SimpleNamespace(parsed_output=resp.parsed_output, stop_reason=getattr(resp, "stop_reason", None), usage=resp.usage,
                                       model_used=used, provider=p.name)
                if resp.parsed_output is not None:
                    return last
                err = AssistantUnavailable(f"{p.label} returned no usable answer.", "bad_output")
            failures.append((p, err))
            _mark(p.name, err.kind)
            log.warning("AI provider failed", extra={"fields": {"provider": p.name, "kind": err.kind}})
        if last is not None:
            return last                      # every provider answered but none produced a valid object: the caller reports it
        raise fc.exhausted(failures)

    def stream(self, *, model: str, messages: list[dict], **kwargs) -> _Stream:
        return _Stream(self._fc, model, messages, kwargs)


class _Stream:
    """Context manager and iterator with the surface of the Anthropic stream. Fails over only before the first event: once
    text has been shown to the person, switching providers would make the answer incoherent."""

    def __init__(self, fc: FailoverClient, model: str, messages: list[dict], kwargs: dict):
        self._fc, self._model, self._messages, self._kwargs = fc, model, messages, kwargs
        self._inner = None
        self._ctx = None
        self.provider: config.Provider | None = None
        self.model_used: str | None = None

    def __enter__(self) -> _Stream:
        return self

    def __exit__(self, *exc) -> bool:
        if self._inner is not None:
            self._inner.__exit__(*exc)
            self._inner = None
        return False

    def _open(self, p: config.Provider):
        used = self._fc.model_for(p, self._model)
        inner = self._fc.client_for(p).messages.stream(model=used, messages=plain_messages(self._messages), **self._kwargs)
        return inner, inner.__enter__(), used

    def __iter__(self):
        if self._ctx is not None:
            yield from self._ctx
            return
        failures: list[tuple[config.Provider, AssistantUnavailable]] = []
        for p in self._fc.order():
            started = False
            try:
                inner, ctx, used = self._open(p)
                self._inner, self._ctx, self.provider, self.model_used = inner, ctx, p, used
                for event in ctx:
                    started = True
                    yield event
                return
            except anthropic.APIError as exc:
                err = convert_anthropic_error(exc)
            except AssistantUnavailable as exc:
                err = exc
            if started:
                raise err                    # already showed text: report it, do not switch mid-answer
            if self._inner is not None:
                self._inner.__exit__(None, None, None)
            self._inner = self._ctx = None
            failures.append((p, err))
            _mark(p.name, err.kind)
            log.warning("AI provider failed", extra={"fields": {"provider": p.name, "kind": err.kind}})
        raise self._fc.exhausted(failures)

    def get_final_message(self) -> SimpleNamespace:
        for _ in self:                       # drain if the caller did not iterate
            pass
        try:
            final = self._ctx.get_final_message()
        except anthropic.APIError as exc:
            raise convert_anthropic_error(exc) from exc
        return SimpleNamespace(content=final.content, stop_reason=final.stop_reason, usage=final.usage,
                               model_used=self.model_used, provider=self.provider.name if self.provider else None)
