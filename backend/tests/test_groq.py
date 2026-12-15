"""The Groq adapter: request translation, structured output, streamed tool calls, errors and provider choice.

No test reaches the network: httpx is replaced by small fakes, so the suite stays free and deterministic.
"""
from __future__ import annotations

import json
from types import SimpleNamespace

import httpx
import pytest

from linkage import config
from linkage.assistant import copilot, groq, llm
from linkage.assistant.errors import AssistantUnavailable

KEY = "gsk_test_key_do_not_leak"


class FakeResponse:
    def __init__(self, status=200, payload=None, text=None, lines=None, headers=None):
        self.status_code = status
        self._payload = payload
        self.text = text if text is not None else json.dumps(payload or {})
        self._lines = lines or []
        self.headers = httpx.Headers(headers or {})

    def json(self):
        return self._payload

    def read(self):
        return self.text.encode()

    def iter_lines(self):
        return iter(self._lines)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def completion(content, finish="stop", prompt=10, out=5):
    return {"choices": [{"message": {"content": content}, "finish_reason": finish}],
            "usage": {"prompt_tokens": prompt, "completion_tokens": out}}


VERDICT = {"verdict": "same", "confidence": "high", "rationale": "Same date of birth.", "evidence_for": ["dob"],
           "evidence_against": [], "check_next": None}


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setattr(groq.time, "sleep", lambda s: None)
    return groq.GroqClient(KEY)


def test_messages_are_translated_to_the_openai_shape():
    history = [
        {"role": "user", "content": "How many records?"},
        {"role": "assistant", "content": [SimpleNamespace(type="text", text="Checking."),
                                          SimpleNamespace(type="tool_use", id="c1", name="sql_query", input={"query": "select 1"})]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": '{"rows": [[1]]}', "is_error": False}]},
    ]
    out = groq.to_openai_messages("be brief", history)
    assert out[0] == {"role": "system", "content": "be brief"}
    assert out[1] == {"role": "user", "content": "How many records?"}
    assert out[2]["tool_calls"][0] == {"id": "c1", "type": "function", "function": {"name": "sql_query", "arguments": '{"query": "select 1"}'}}
    assert out[3] == {"role": "tool", "tool_call_id": "c1", "content": '{"rows": [[1]]}'}


def test_parse_sends_the_schema_and_effort_and_returns_a_validated_object(client, monkeypatch):
    sent = {}

    def fake_post(url, headers, json, timeout):
        sent.update(json=json, headers=headers)
        return FakeResponse(payload=completion(__import__("json").dumps(VERDICT), prompt=1000, out=250))
    monkeypatch.setattr(groq.httpx, "post", fake_post)
    res = client.messages.parse(model="openai/gpt-oss-120b", max_tokens=4000, system="judge", messages=[{"role": "user", "content": "x"}],
                                output_format=copilot.PairVerdict, output_config={"effort": "medium"})
    assert res.parsed_output.verdict == "same" and res.stop_reason == "end_turn"
    assert (res.usage.input_tokens, res.usage.output_tokens) == (1000, 250)
    assert sent["json"]["response_format"]["json_schema"]["name"] == "PairVerdict"
    assert sent["json"]["reasoning_effort"] == "medium" and sent["json"]["max_completion_tokens"] == 4000
    assert sent["headers"]["Authorization"] == f"Bearer {KEY}"


def test_parse_asks_once_more_when_the_answer_does_not_fit_the_schema(client, monkeypatch):
    answers = iter([completion("not json at all"), completion(json.dumps(VERDICT))])
    bodies = []

    def fake_post(url, headers, json, timeout):
        bodies.append(len(json["messages"]))
        return FakeResponse(payload=next(answers))
    monkeypatch.setattr(groq.httpx, "post", fake_post)
    res = client.messages.parse(model="openai/gpt-oss-20b", max_tokens=100, messages=[{"role": "user", "content": "x"}],
                                output_format=copilot.PairVerdict)
    assert res.parsed_output is not None and bodies == [1, 3]        # the repair turn carries the bad answer and the complaint


def test_parse_gives_up_with_none_after_two_bad_answers(client, monkeypatch):
    monkeypatch.setattr(groq.httpx, "post", lambda *a, **k: FakeResponse(payload=completion("{}")))
    res = client.messages.parse(model="openai/gpt-oss-120b", max_tokens=100, messages=[{"role": "user", "content": "x"}],
                                output_format=copilot.PairVerdict)
    assert res.parsed_output is None


def sse(*chunks):
    return [f"data: {json.dumps(c)}" for c in chunks] + ["data: [DONE]"]


def test_stream_yields_text_as_it_arrives_and_collects_tool_calls(client, monkeypatch):
    lines = sse({"choices": [{"delta": {"content": "Let me "}}]},
                {"choices": [{"delta": {"content": "check."}}]},
                {"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c9", "function": {"name": "sql_query", "arguments": '{"query": '}}]}}]},
                {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": '"select 1"}'}}]}}]},
                {"choices": [{"delta": {}, "finish_reason": "tool_calls"}], "usage": {"prompt_tokens": 50, "completion_tokens": 20}})
    monkeypatch.setattr(groq.httpx, "stream", lambda *a, **k: FakeResponse(lines=lines))
    with client.messages.stream(model="m", max_tokens=100, system="s", tools=[{"name": "sql_query", "description": "d", "input_schema": {"type": "object"}}],
                                messages=[{"role": "user", "content": "q"}]) as stream:
        text = [e.text for e in stream if e.type == "text"]
        final = stream.get_final_message()
    assert "".join(text) == "Let me check."
    assert final.stop_reason == "tool_use" and (final.usage.input_tokens, final.usage.output_tokens) == (50, 20)
    use = [b for b in final.content if b.type == "tool_use"][0]
    assert (use.id, use.name, use.input) == ("c9", "sql_query", {"query": "select 1"})


def test_stream_without_tool_calls_ends_the_turn(client, monkeypatch):
    lines = sse({"choices": [{"delta": {"content": "Done."}, "finish_reason": "stop"}]})
    monkeypatch.setattr(groq.httpx, "stream", lambda *a, **k: FakeResponse(lines=lines))
    final = client.messages.stream(model="m", max_tokens=10, messages=[{"role": "user", "content": "q"}]).get_final_message()
    assert final.stop_reason == "end_turn" and final.content[0].text == "Done."


def test_a_streamed_request_waits_out_a_short_rate_limit_but_not_a_daily_one(client, monkeypatch):
    ok_lines = sse({"choices": [{"delta": {"content": "Hello."}, "finish_reason": "stop"}]})
    replies = iter([FakeResponse(429, text="tokens per minute (TPM)", headers={"retry-after": "2"}), FakeResponse(lines=ok_lines)])
    slept = []
    monkeypatch.setattr(groq.time, "sleep", slept.append)
    monkeypatch.setattr(groq.httpx, "stream", lambda *a, **k: next(replies))
    final = client.messages.stream(model="m", max_tokens=10, messages=[{"role": "user", "content": "q"}]).get_final_message()
    assert final.content[0].text == "Hello." and slept == [2]

    calls = []

    def daily(*a, **k):
        calls.append(1)
        return FakeResponse(429, text="requests per day (RPD) reached", headers={"retry-after": "7200"})
    monkeypatch.setattr(groq.httpx, "stream", daily)
    with pytest.raises(AssistantUnavailable, match="daily request limit"):
        client.messages.stream(model="m", max_tokens=10, messages=[{"role": "user", "content": "q"}]).get_final_message()
    assert len(calls) == 1


def test_a_rate_limit_with_a_short_wait_is_retried_and_a_daily_limit_is_not(client, monkeypatch):
    replies = iter([FakeResponse(429, text="rate limit", headers={"retry-after": "1"}), FakeResponse(payload=completion(json.dumps(VERDICT)))])
    monkeypatch.setattr(groq.httpx, "post", lambda *a, **k: next(replies))
    ok = client.messages.parse(model="m", max_tokens=10, messages=[{"role": "user", "content": "q"}], output_format=copilot.PairVerdict)
    assert ok.parsed_output is not None

    calls = []

    def daily(*a, **k):
        calls.append(1)
        return FakeResponse(429, text="Rate limit reached ... requests per day (RPD)", headers={"retry-after": "7200"})
    monkeypatch.setattr(groq.httpx, "post", daily)
    with pytest.raises(AssistantUnavailable, match="daily request limit"):
        client.messages.parse(model="m", max_tokens=10, messages=[{"role": "user", "content": "q"}], output_format=copilot.PairVerdict)
    assert len(calls) == 1                                           # no pointless waiting inside a request


@pytest.mark.parametrize("status,words", [(401, "key was rejected"), (413, "too large"), (503, "had an error")])
def test_errors_become_readable_messages_without_the_key(client, monkeypatch, status, words):
    monkeypatch.setattr(groq.httpx, "post", lambda *a, **k: FakeResponse(status, text=f"upstream said no {KEY}"))
    with pytest.raises(AssistantUnavailable, match=words) as err:
        client.messages.parse(model="m", max_tokens=10, messages=[{"role": "user", "content": "q"}], output_format=copilot.PairVerdict)
    assert KEY not in str(err.value)


def test_a_network_failure_is_reported_not_raised_raw(client, monkeypatch):
    def boom(*a, **k):
        raise httpx.ConnectError("no route")
    monkeypatch.setattr(groq.httpx, "post", boom)
    with pytest.raises(AssistantUnavailable, match="Could not reach"):
        client.messages.parse(model="m", max_tokens=10, messages=[{"role": "user", "content": "q"}], output_format=copilot.PairVerdict)


def test_provider_choice_follows_the_environment(monkeypatch):
    for k in ("LLM_PROVIDER", "ANTHROPIC_API_KEY", "GROQ_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert config.llm_provider() == "anthropic" and not config.assistant_enabled()
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    assert config.llm_provider() == "groq" and config.assistant_enabled()          # only a Groq key: use it
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    assert config.llm_provider() == "anthropic"                                    # both keys: Anthropic unless told otherwise
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    assert config.llm_provider() == "groq" and isinstance(llm.client(), groq.GroqClient)
    monkeypatch.delenv("GROQ_API_KEY")
    with pytest.raises(AssistantUnavailable, match="GROQ_API_KEY"):
        llm.client()
