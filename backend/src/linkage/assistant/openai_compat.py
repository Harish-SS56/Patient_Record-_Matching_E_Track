"""Any OpenAI-compatible chat-completions API (Groq, Hugging Face router, NVIDIA NIM, OpenRouter, Ollama, vLLM, ...) behind the
small part of the Anthropic client the assistant uses.

The copilot, the chat agent and source onboarding call two methods, `messages.parse(...)` (one structured answer) and
`messages.stream(...)` (a tool-using conversation). This class offers the same two methods and returns objects with the same
attributes, so none of that code knows which provider answers. Providers are configured in `config.py`; the key is read from the
environment, sent only in the Authorization header and never logged.

Failures are raised as `AssistantUnavailable` (assistant/errors.py) with a message a reader can act on and a `kind` that the
failover layer uses to decide what to try next.
"""
from __future__ import annotations

import json
import time
from types import SimpleNamespace

import httpx
from pydantic import BaseModel, ValidationError

from .errors import AssistantUnavailable

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
_STOP = {"stop": "end_turn", "length": "max_tokens", "tool_calls": "tool_use"}


def _explain(status: int, body: str, label: str = "Groq", key_env: str = "GROQ_API_KEY") -> tuple[str, str]:
    """(message, kind) for a failed request."""
    low = body.lower()
    if status in (401, 403) or "api key not valid" in low or "api_key_invalid" in low:      # Gemini answers 400 for a bad key
        return f"The {label} API key was rejected. Check {key_env}.", "auth"
    if status == 402 or "insufficient" in low and "credit" in low:
        return f"The {label} account has no credit left.", "quota"
    if status == 429 and ("per day" in low or "perday" in low or "rpd" in low or "daily" in low):
        return f"The {label} key's daily request limit is used up; it resets within a day (a paid tier lifts it).", "quota"
    if status == 429:
        return f"The {label} service is rate limited right now (free tiers have small per-minute limits). Try again in a minute.", "rate"
    if status == 413 or "too large" in low or "context length" in low:
        return f"The request was too large for the {label} model (token limit). Ask a narrower question.", "other"
    if "tool_use_failed" in low or "failed to call a function" in low or "json_validate_failed" in low:
        return "The model produced a malformed tool call or answer. Try again.", "bad_output"
    if status >= 500:
        return f"The {label} service had an error. Try again in a moment.", "down"
    return f"The {label} request failed (HTTP {status}).", "other"


def _get(block, name, default=None):
    return block.get(name, default) if isinstance(block, dict) else getattr(block, name, default)


def to_openai_messages(system: str | None, messages: list[dict], keep_extra: bool = False) -> list[dict]:
    """Anthropic-style history (text, assistant blocks, tool_result blocks) -> OpenAI chat messages.

    keep_extra echoes a tool call's `extra_content` back to the server. Gemini 3 models attach a thought signature there and answer
    HTTP 400 on the next step if it is missing; other servers are not sent a field they may not know."""
    out: list[dict] = [{"role": "system", "content": system}] if system else []
    for m in messages:
        role, content = m["role"], m["content"]
        if isinstance(content, str):
            out.append({"role": role, "content": content})
            continue
        if role == "assistant":
            text = "".join(_get(b, "text", "") for b in content if _get(b, "type", "") == "text")
            calls = [{"id": _get(b, "id"), "type": "function", "function": {"name": _get(b, "name"), "arguments": json.dumps(_get(b, "input"))},
                      **({"extra_content": _get(b, "extra_content")} if keep_extra and _get(b, "extra_content") else {})}
                     for b in content if _get(b, "type", "") == "tool_use"]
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


class OpenAICompatClient:
    def __init__(self, api_key: str | None, *, base_url: str = GROQ_BASE_URL, label: str = "Groq", key_env: str = "GROQ_API_KEY",
                 timeout: float = 90.0, max_retries: int = 2):
        self._key, self._timeout, self._retries = api_key, timeout, max_retries
        self._url = base_url.rstrip("/") + "/chat/completions"
        self.label, self.key_env = label, key_env
        self.keep_extra = "generativelanguage.googleapis.com" in base_url      # Gemini 3 needs its tool-call thought signature sent back
        self._schema_mode = True            # flips to False the first time a server rejects response_format=json_schema
        self.messages = _Messages(self)

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._key}"} if self._key else {}

    def _fail(self, status: int, text: str) -> AssistantUnavailable:
        message, kind = _explain(status, text, self.label, self.key_env)
        return AssistantUnavailable(message, kind)

    def _body(self, model: str, max_tokens: int, effort: str | None, **extra) -> dict:
        body: dict = {"model": model, "max_tokens": max_tokens, **extra}
        if effort in ("low", "medium", "high") and "gpt-oss" in model:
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
                r = httpx.post(self._url, headers=self._headers(), json=body, timeout=self._timeout)
            except httpx.TimeoutException as exc:
                raise AssistantUnavailable(f"The {self.label} service timed out. Try again.", "down") from exc
            except httpx.HTTPError as exc:
                raise AssistantUnavailable(f"Could not reach the {self.label} service. Check the network connection.", "down") from exc
            if r.status_code == 200:
                return r.json()
            wait = self.wait_seconds(r.headers, attempt) if r.status_code in (429, 500, 502, 503) else None
            if wait is not None and attempt < self._retries:
                time.sleep(wait)
                continue
            raise self._fail(r.status_code, r.text)
        raise AssistantUnavailable(f"The {self.label} service did not answer.", "down")     # pragma: no cover - loop returns or raises


GroqClient = OpenAICompatClient      # the name used before other providers were added


def _extract_json(text: str) -> str:
    """The JSON object in a model's reply: strips a code fence or chatter around it."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text[text.find("{"):] if "{" in text else text
    start, end = text.find("{"), text.rfind("}")
    return text[start:end + 1] if start != -1 and end > start else text


def _rejects_schema_mode(message: str) -> bool:
    low = message.lower()
    return "http 400" in low or "http 422" in low


class _Messages:
    def __init__(self, client: GroqClient):
        self._c = client

    def parse(self, *, model: str, max_tokens: int, system: str | None = None, messages: list[dict],
              output_format: type[BaseModel], output_config: dict | None = None, **_ignored) -> SimpleNamespace:
        """One answer that must fit `output_format` (a Pydantic model); `parsed_output` is None if it never does.

        Uses the server's JSON-schema mode when it has one. Some models and servers reject that parameter; the client then
        remembers it and asks in plain words (the schema is put in the system prompt) and extracts the JSON from the reply.
        """
        schema = output_format.model_json_schema()
        effort = (output_config or {}).get("effort")
        usage = {"input_tokens": 0, "output_tokens": 0}
        stop, parsed = "end_turn", None

        def build(prompted: bool) -> dict:
            if prompted:
                rule = ("Reply with one JSON object and nothing else, matching this JSON schema:\n" + json.dumps(schema))
                return self._c._body(model, max_tokens, effort, messages=to_openai_messages((system + "\n\n" if system else "") + rule, messages, self._c.keep_extra))
            return self._c._body(model, max_tokens, effort, messages=to_openai_messages(system, messages, self._c.keep_extra),
                                 response_format={"type": "json_schema", "json_schema": {"name": output_format.__name__, "schema": schema, "strict": False}})

        prompted = not self._c._schema_mode
        body = build(prompted)
        for _attempt in range(2):                         # one repair attempt if the JSON does not validate
            try:
                data = self._c.post(body)
            except AssistantUnavailable as exc:
                if not prompted and _rejects_schema_mode(str(exc)):
                    self._c._schema_mode, prompted = False, True
                    body = build(True)
                    data = self._c.post(body)
                else:
                    raise
            choice = data["choices"][0]
            usage["input_tokens"] += data.get("usage", {}).get("prompt_tokens", 0)
            usage["output_tokens"] += data.get("usage", {}).get("completion_tokens", 0)
            stop = _STOP.get(choice.get("finish_reason"), "end_turn")
            content = (choice["message"].get("content") or "").strip()
            try:
                parsed = output_format.model_validate_json(_extract_json(content))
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
                             stream_options={"include_usage": True}, messages=to_openai_messages(system, messages, self._c.keep_extra))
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
                with httpx.stream("POST", self._c._url, headers=self._c._headers(), json=self._body, timeout=self._c._timeout) as r:
                    if r.status_code != 200:
                        text = r.read().decode("utf-8", "replace")
                        if r.status_code in (429, 500, 502, 503) and attempt < self._c._retries:
                            wait = self._c.wait_seconds(r.headers, attempt)       # nothing was shown yet, so retrying is safe
                        if wait is None:
                            raise self._c._fail(r.status_code, text)
                    else:
                        yield from self._read(r)
                        break
                if wait is not None:
                    time.sleep(wait)
        except httpx.TimeoutException as exc:
            raise AssistantUnavailable(f"The {self._c.label} service timed out. Try again.", "down") from exc
        except httpx.HTTPError as exc:
            raise AssistantUnavailable(f"Could not reach the {self._c.label} service. Check the network connection.", "down") from exc
        self._done = True

    def _read(self, r: httpx.Response):
        for line in r.iter_lines():
            if not line.startswith("data: ") or line == "data: [DONE]":
                continue
            chunk = json.loads(line[6:])
            if chunk.get("error"):
                raise self._c._fail(400, json.dumps(chunk["error"]))
            usage = chunk.get("usage") or chunk.get("x_groq", {}).get("usage")
            if usage:
                self._usage = {"input_tokens": usage.get("prompt_tokens", 0), "output_tokens": usage.get("completion_tokens", 0)}
            for choice in chunk.get("choices", []):
                delta = choice.get("delta", {})
                if delta.get("content"):
                    self._text.append(delta["content"])
                    yield SimpleNamespace(type="text", text=delta["content"])
                for call in delta.get("tool_calls") or []:
                    slot = self._calls.setdefault(call.get("index", 0), {"id": "", "name": "", "args": "", "extra": None})
                    slot["id"] = call.get("id") or slot["id"]
                    slot["extra"] = call.get("extra_content") or slot["extra"]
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
            content.append(SimpleNamespace(type="tool_use", id=slot["id"] or f"call_{i}", name=slot["name"], input=args,
                                           extra_content=slot["extra"]))
        stop = "tool_use" if self._calls else _STOP.get(self._finish or "stop", "end_turn")
        return SimpleNamespace(content=content, stop_reason=stop, usage=SimpleNamespace(**self._usage))
