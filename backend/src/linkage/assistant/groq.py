"""Groq (an OpenAI-compatible chat-completions API) behind the small part of the Anthropic client the assistant uses.

The copilot, the chat agent and source onboarding call two methods, `messages.parse(...)` (one structured answer) and
`messages.stream(...)` (a tool-using conversation). This class offers the same two methods and returns objects with the same
attributes, so none of that code knows which provider answers. It is selected with `LLM_PROVIDER=groq` (or by having only a
`GROQ_API_KEY`). The key is read from the environment, sent only in the Authorization header and never logged.

Failures are raised as `AssistantUnavailable` (assistant/errors.py) with a message a reader can act on, which is what the routes already turn into
a 503 or an error event.
"""
from __future__ import annotations

import json
import time
from types import SimpleNamespace

import httpx
from pydantic import BaseModel, ValidationError

from .errors import AssistantUnavailable

URL = "https://api.groq.com/openai/v1/chat/completions"
_STOP = {"stop": "end_turn", "length": "max_tokens", "tool_calls": "tool_use"}


def _explain(status: int, body: str) -> str:
    low = body.lower()
    if status in (401, 403):
        return "The Groq API key was rejected. Check GROQ_API_KEY."
    if status == 429 and ("per day" in low or "rpd" in low):
        return "The Groq key's daily request limit is used up; it resets within a day (a paid Groq tier lifts it)."
    if status == 429:
        return "The Groq service is rate limited right now (the free tier has small per-minute limits). Try again in a minute."
    if status == 413 or "too large" in low or "context length" in low:
        return "The request was too large for the Groq model (free-tier token limit). Ask a narrower question."
    if "tool_use_failed" in low or "failed to call a function" in low or "json_validate_failed" in low:
        return "The model produced a malformed tool call or answer. Try again."
    if status >= 500:
        return "The Groq service had an error. Try again in a moment."
    return f"The Groq request failed (HTTP {status})."


def to_openai_messages(system: str | None, messages: list[dict]) -> list[dict]:
    """Anthropic-style history (text, assistant blocks, tool_result blocks) -> OpenAI chat messages."""
    out: list[dict] = [{"role": "system", "content": system}] if system else []
    for m in messages:
        role, content = m["role"], m["content"]
        if isinstance(content, str):
            out.append({"role": role, "content": content})
            continue
        if role == "assistant":
            text = "".join(getattr(b, "text", "") for b in content if getattr(b, "type", "") == "text")
            calls = [{"id": b.id, "type": "function", "function": {"name": b.name, "arguments": json.dumps(b.input)}}
                     for b in content if getattr(b, "type", "") == "tool_use"]
            msg: dict = {"role": "assistant", "content": text or None}
            if calls:
                msg["tool_calls"] = calls
            out.append(msg)
        else:                                            # a user turn made of tool results (and possibly text)
            for b in content:
                if isinstance(b, dict) and b.get("type") == "tool_result":
                    out.append({"role": "tool", "tool_call_id": b["tool_use_id"], "content": str(b["content"])})
                elif isinstance(b, dict) and b.get("type") == "text":
                    out.append({"role": "user", "content": b["text"]})
    return out


def _tools(schemas: list[dict] | None) -> list[dict]:
    return [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""),
                                              "parameters": t["input_schema"]}} for t in schemas or []]


class GroqClient:
    def __init__(self, api_key: str, *, timeout: float = 90.0, max_retries: int = 2):
        self._key, self._timeout, self._retries = api_key, timeout, max_retries
        self.messages = _Messages(self)

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._key}"}

    def _body(self, model: str, max_tokens: int, effort: str | None, **extra) -> dict:
        body: dict = {"model": model, "max_completion_tokens": max_tokens, **extra}
        if effort in ("low", "medium", "high") and model.startswith("openai/gpt-oss"):
            body["reasoning_effort"] = effort
        return body

    @staticmethod
    def wait_seconds(headers: httpx.Headers, attempt: int) -> float | None:
        """Seconds to wait before a retry: the server's own hint if it gave one, else a short back-off. None when the hint is
        longer than half a minute (a daily limit): waiting that long inside a request is pointless, so the error is shown."""
        for name in ("retry-after", "x-ratelimit-reset-tokens"):
            raw = headers.get(name, "").strip().rstrip("s")
            try:
                seconds = float(raw)
            except ValueError:
                continue
            return None if seconds > 30 else max(seconds, 0.5)
        return float(2 ** attempt)

    def post(self, body: dict) -> dict:
        for attempt in range(self._retries + 1):
            try:
                r = httpx.post(URL, headers=self._headers(), json=body, timeout=self._timeout)
            except httpx.TimeoutException as exc:
                raise AssistantUnavailable("The Groq service timed out. Try again.") from exc
            except httpx.HTTPError as exc:
                raise AssistantUnavailable("Could not reach the Groq service. Check the network connection.") from exc
            if r.status_code == 200:
                return r.json()
            wait = self.wait_seconds(r.headers, attempt) if r.status_code in (429, 500, 502, 503) else None
            if wait is not None and attempt < self._retries:
                time.sleep(wait)
                continue
            raise AssistantUnavailable(_explain(r.status_code, r.text))
        raise AssistantUnavailable("The Groq service did not answer.")          # pragma: no cover - loop always returns or raises


class _Messages:
    def __init__(self, client: GroqClient):
        self._c = client

    def parse(self, *, model: str, max_tokens: int, system: str | None = None, messages: list[dict],
              output_format: type[BaseModel], output_config: dict | None = None, **_ignored) -> SimpleNamespace:
        """One answer that must fit `output_format` (a Pydantic model); `parsed_output` is None if it never does."""
        body = self._c._body(model, max_tokens, (output_config or {}).get("effort"),
                             messages=to_openai_messages(system, messages),
                             response_format={"type": "json_schema", "json_schema": {
                                 "name": output_format.__name__, "schema": output_format.model_json_schema(), "strict": False}})
        usage = {"input_tokens": 0, "output_tokens": 0}
        stop, parsed = "end_turn", None
        for _attempt in range(2):                         # one repair attempt if the JSON does not validate
            data = self._c.post(body)
            choice = data["choices"][0]
            usage["input_tokens"] += data.get("usage", {}).get("prompt_tokens", 0)
            usage["output_tokens"] += data.get("usage", {}).get("completion_tokens", 0)
            stop = _STOP.get(choice.get("finish_reason"), "end_turn")
            content = (choice["message"].get("content") or "").strip()
            try:
                parsed = output_format.model_validate_json(content)
                break
            except (ValidationError, ValueError) as exc:
                body["messages"] = body["messages"] + [
                    {"role": "assistant", "content": content},
                    {"role": "user", "content": f"That did not match the required JSON schema ({str(exc)[:300]}). "
                                                "Answer again with only valid JSON."}]
        return SimpleNamespace(parsed_output=parsed, stop_reason=stop, usage=SimpleNamespace(**usage))

    def stream(self, *, model: str, max_tokens: int, system: str | None = None, tools: list[dict] | None = None,
               messages: list[dict], output_config: dict | None = None, **_ignored) -> _Stream:
        body = self._c._body(model, max_tokens, (output_config or {}).get("effort"), stream=True,
                             stream_options={"include_usage": True}, messages=to_openai_messages(system, messages))
        if tools:
            body["tools"] = _tools(tools)
            body["tool_choice"] = "auto"
        return _Stream(self._c, body)


class _Stream:
    """Context manager and iterator: yields text events as they arrive; `get_final_message()` has the tool calls."""

    def __init__(self, client: GroqClient, body: dict):
        self._c, self._body = client, body
        self._text: list[str] = []
        self._calls: dict[int, dict] = {}
        self._finish: str | None = None
        self._usage = {"input_tokens": 0, "output_tokens": 0}
        self._done = False

    def __enter__(self) -> _Stream:
        return self

    def __exit__(self, *exc) -> bool:
        return False

    def __iter__(self):
        if self._done:
            return
        try:
            for attempt in range(self._c._retries + 1):
                wait = None
                with httpx.stream("POST", URL, headers=self._c._headers(), json=self._body, timeout=self._c._timeout) as r:
                    if r.status_code != 200:
                        text = r.read().decode("utf-8", "replace")
                        if r.status_code in (429, 500, 502, 503) and attempt < self._c._retries:
                            wait = self._c.wait_seconds(r.headers, attempt)       # nothing was shown yet, so retrying is safe
                        if wait is None:
                            raise AssistantUnavailable(_explain(r.status_code, text))
                    else:
                        yield from self._read(r)
                        break
                if wait is not None:
                    time.sleep(wait)
        except httpx.TimeoutException as exc:
            raise AssistantUnavailable("The Groq service timed out. Try again.") from exc
        except httpx.HTTPError as exc:
            raise AssistantUnavailable("Could not reach the Groq service. Check the network connection.") from exc
        self._done = True

    def _read(self, r: httpx.Response):
        for line in r.iter_lines():
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            chunk = json.loads(line[6:])
            if chunk.get("error"):
                raise AssistantUnavailable(_explain(400, json.dumps(chunk["error"])))
            usage = chunk.get("usage") or chunk.get("x_groq", {}).get("usage")
            if usage:
                self._usage = {"input_tokens": usage.get("prompt_tokens", 0), "output_tokens": usage.get("completion_tokens", 0)}
            for choice in chunk.get("choices", []):
                delta = choice.get("delta", {})
                if delta.get("content"):
                    self._text.append(delta["content"])
                    yield SimpleNamespace(type="text", text=delta["content"])
                for call in delta.get("tool_calls") or []:
                    slot = self._calls.setdefault(call.get("index", 0), {"id": "", "name": "", "args": ""})
                    slot["id"] = call.get("id") or slot["id"]
                    fn = call.get("function") or {}
                    slot["name"] = fn.get("name") or slot["name"]
                    slot["args"] += fn.get("arguments") or ""
                if choice.get("finish_reason"):
                    self._finish = choice["finish_reason"]

    def get_final_message(self) -> SimpleNamespace:
        for _ in self:                                    # drain if the caller did not iterate
            pass
        content: list[SimpleNamespace] = []
        text = "".join(self._text)
        if text:
            content.append(SimpleNamespace(type="text", text=text))
        for i, slot in sorted(self._calls.items()):
            try:
                args = json.loads(slot["args"] or "{}")
            except json.JSONDecodeError:
                args = {}
            content.append(SimpleNamespace(type="tool_use", id=slot["id"] or f"call_{i}", name=slot["name"], input=args))
        stop = "tool_use" if self._calls else _STOP.get(self._finish or "stop", "end_turn")
        return SimpleNamespace(content=content, stop_reason=stop, usage=SimpleNamespace(**self._usage))
