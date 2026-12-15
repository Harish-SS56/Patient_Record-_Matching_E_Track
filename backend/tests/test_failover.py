"""Provider configuration, failover between providers, and the plain-words fallback for servers without JSON-schema mode."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from linkage import config
from linkage.assistant import copilot, failover, llm
from linkage.assistant import openai_compat as oc
from linkage.assistant.errors import AssistantUnavailable
from test_groq import VERDICT, FakeResponse, completion, sse

ALL_ENV = ("LLM_PROVIDER", "LLM_PROVIDERS", "ANTHROPIC_API_KEY", "GROQ_API_KEY", "NVIDIA_API_KEY", "HF_TOKEN", "LLM_BASE_URL",
           "LLM_MODEL", "LLM_API_KEY", "GROQ_MODEL", "HF_MODEL", "NVIDIA_MODEL", "GEMINI_MODEL",
           *(f"GEMINI_API_KEY_{i}" for i in range(1, 6)))


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for k in ALL_ENV:
        monkeypatch.delenv(k, raising=False)
    failover.reset_cooldowns()
    monkeypatch.setattr(oc.time, "sleep", lambda s: None)
    yield
    failover.reset_cooldowns()


# ---- configuration ---------------------------------------------------------------------------------------------------
def test_nothing_configured_means_the_assistant_is_off():
    assert config.provider_chain() == [] and not config.assistant_enabled()
    with pytest.raises(AssistantUnavailable, match="GROQ_API_KEY"):
        llm.client()


def test_every_provider_with_a_key_joins_the_chain_in_default_order(monkeypatch):
    for k in ("HF_TOKEN", "GROQ_API_KEY", "ANTHROPIC_API_KEY", "NVIDIA_API_KEY"):
        monkeypatch.setenv(k, "k")
    assert [p.name for p in config.provider_chain()] == ["anthropic", "groq", "nvidia", "huggingface"]
    assert config.llm_provider() == "anthropic"


def test_each_gemini_key_is_its_own_provider_so_the_chain_moves_to_the_next_key(monkeypatch):
    for i in (1, 2, 4):                                   # slot 3 has no key and is skipped
        monkeypatch.setenv(f"GEMINI_API_KEY_{i}", f"k{i}")
    monkeypatch.setenv("GROQ_API_KEY", "g")
    chain = config.provider_chain()
    assert [p.name for p in chain] == ["gemini1", "gemini2", "gemini4", "groq"]
    assert [p.api_key for p in chain[:3]] == ["k1", "k2", "k4"]
    assert chain[0].base_url == "https://generativelanguage.googleapis.com/v1beta/openai" and chain[0].model == "gemini-3.5-flash-lite"
    assert chain[0].label == "Gemini (key 1)" and chain[2].label == "Gemini (key 4)"


def test_gemini_model_is_set_once_for_every_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY_1", "a")
    monkeypatch.setenv("GEMINI_API_KEY_2", "b")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash-lite")
    assert {p.model for p in config.provider_chain()} == {"gemini-2.5-flash-lite"}


def test_gemini_alias_means_every_gemini_key_in_order(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY_1", "a")
    monkeypatch.setenv("GEMINI_API_KEY_2", "b")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "c")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    assert [p.name for p in config.provider_chain()] == ["gemini1", "gemini2", "anthropic"]
    monkeypatch.setenv("LLM_PROVIDERS", "gemini")
    assert [p.name for p in config.provider_chain()] == ["gemini1", "gemini2"]


def test_gemini_errors_are_told_apart(monkeypatch):
    explain = oc._explain
    assert explain(400, '{"error":{"message":"API key not valid. Please pass a valid API key.","status":"INVALID_ARGUMENT"}}', "Gemini (key 2)",
                   "GEMINI_API_KEY_2")[1] == "auth"
    per_day = '{"error":{"code":429,"status":"RESOURCE_EXHAUSTED","message":"Quota exceeded for metric GenerateRequestsPerDayPerProjectPerModel-FreeTier"}}'
    assert explain(429, per_day)[1] == "quota"
    per_minute = '{"error":{"code":429,"status":"RESOURCE_EXHAUSTED","message":"Quota exceeded for metric GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}}'
    assert explain(429, per_minute)[1] == "rate"


def test_llm_provider_goes_first_and_the_rest_stay_as_fallbacks(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    assert [p.name for p in config.provider_chain()] == ["groq", "anthropic"]


def test_llm_providers_fixes_the_list_and_skips_unconfigured_names(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("HF_TOKEN", "k")
    monkeypatch.setenv("LLM_PROVIDERS", "huggingface, nvidia, groq")
    assert [p.name for p in config.provider_chain()] == ["huggingface", "groq"]      # nvidia has no key


def test_a_custom_endpoint_needs_a_url_and_model_but_no_key(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:11434/v1")
    assert config.provider_chain() == []                                              # no model yet
    monkeypatch.setenv("LLM_MODEL", "qwen2.5:3b")
    chain = config.provider_chain()
    assert [p.name for p in chain] == ["custom"] and chain[0].api_key is None and chain[0].model == "qwen2.5:3b"


def test_models_can_be_overridden_per_provider(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "k")
    monkeypatch.setenv("HF_MODEL", "meta-llama/Llama-3.3-70B-Instruct")
    assert config.provider("huggingface").model == "meta-llama/Llama-3.3-70B-Instruct"
    assert config.provider("huggingface").base_url == "https://router.huggingface.co/v1"


# ---- failover --------------------------------------------------------------------------------------------------------
class Scripted:
    """A fake provider client: `messages.parse` returns or raises what the script says."""

    def __init__(self, outcome):
        self.outcome, self.calls = outcome, []
        self.messages = self

    def parse(self, **kw):
        self.calls.append(kw)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return SimpleNamespace(parsed_output=self.outcome, stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1, output_tokens=1))


def chain_of(monkeypatch, scripted: dict):
    providers = [config.Provider(n, n.title(), "openai", "K", f"{n}-model", "http://x") for n in scripted]
    fc = failover.FailoverClient(providers)
    monkeypatch.setattr(fc, "client_for", lambda p: scripted[p.name])
    return fc


def ask(fc, model="asked-model"):
    return fc.messages.parse(model=model, max_tokens=10, messages=[{"role": "user", "content": "q"}], output_format=copilot.PairVerdict)


def test_the_first_provider_answers_with_the_model_the_caller_asked_for(monkeypatch):
    a, b = Scripted("ok-a"), Scripted("ok-b")
    r = ask(chain_of(monkeypatch, {"first": a, "second": b}))
    assert r.parsed_output == "ok-a" and r.provider == "first" and r.model_used == "asked-model" and not b.calls


def test_a_spent_quota_hands_over_to_the_next_provider_with_its_own_model(monkeypatch):
    a, b = Scripted(AssistantUnavailable("daily limit", "quota")), Scripted("ok-b")
    fc = chain_of(monkeypatch, {"first": a, "second": b})
    r = ask(fc)
    assert r.provider == "second" and r.model_used == "second-model" and b.calls[0]["model"] == "second-model"
    assert failover.cooling("first") > 600                          # quota: skipped for half an hour
    ask(fc)
    assert len(a.calls) == 1, "the provider that just ran out is not asked again straight away"


def test_a_rate_limit_is_a_short_cooldown_and_bad_output_none(monkeypatch):
    a, b = Scripted(AssistantUnavailable("slow down", "rate")), Scripted(None)
    chain_of(monkeypatch, {"first": a, "second": b})
    ask(chain_of(monkeypatch, {"first": a, "second": b}))
    assert 0 < failover.cooling("first") <= 60
    assert failover.cooling("second") == 0


def test_when_every_provider_fails_the_error_names_them_all(monkeypatch):
    fc = chain_of(monkeypatch, {"first": Scripted(AssistantUnavailable("no credit", "quota")),
                                "second": Scripted(AssistantUnavailable("key rejected", "auth"))})
    with pytest.raises(AssistantUnavailable) as err:
        ask(fc)
    assert "First: no credit" in str(err.value) and "Second: key rejected" in str(err.value)


def test_providers_that_cool_down_are_still_tried_when_nothing_else_is_left(monkeypatch):
    a = Scripted("recovered")
    fc = chain_of(monkeypatch, {"only": a})
    failover._mark("only", "quota")
    assert ask(fc).parsed_output == "recovered"


def test_strict_clients_use_one_provider_only(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    monkeypatch.setenv("HF_TOKEN", "k")
    assert len(llm.client().chain) == 2 and [p.name for p in llm.client(strict=True).chain] == ["groq"]


class StreamScript:
    def __init__(self, events=None, fail=None, fail_after=False):
        self.events, self.fail, self.fail_after = events or [], fail, fail_after
        self.messages = self

    def stream(self, **kw):
        outer = self

        class S:
            def __enter__(s):
                return s

            def __exit__(s, *a):
                return False

            def __iter__(s):
                if outer.fail and not outer.fail_after:
                    raise outer.fail
                for e in outer.events:
                    yield SimpleNamespace(type="text", text=e)
                if outer.fail:
                    raise outer.fail

            def get_final_message(s):
                return SimpleNamespace(content=[], stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1, output_tokens=1))
        return S()


def test_a_stream_that_fails_before_any_text_moves_to_the_next_provider(monkeypatch):
    a = StreamScript(fail=AssistantUnavailable("daily limit", "quota"))
    b = StreamScript(events=["Hel", "lo"])
    fc = chain_of(monkeypatch, {"first": a, "second": b})
    with fc.messages.stream(model="m", max_tokens=5, messages=[{"role": "user", "content": "q"}]) as s:
        text = [e.text for e in s]
        final = s.get_final_message()
    assert "".join(text) == "Hello" and final.provider == "second"


def test_a_stream_is_not_switched_after_text_was_shown(monkeypatch):
    a = StreamScript(events=["Part"], fail=AssistantUnavailable("dropped", "down"), fail_after=True)
    b = StreamScript(events=["other"])
    fc = chain_of(monkeypatch, {"first": a, "second": b})
    seen = []
    with pytest.raises(AssistantUnavailable, match="dropped"):
        with fc.messages.stream(model="m", max_tokens=5, messages=[{"role": "user", "content": "q"}]) as s:
            for e in s:
                seen.append(e.text)
    assert seen == ["Part"]


def test_history_blocks_made_by_one_client_are_readable_by_another():
    blocks = [SimpleNamespace(type="text", text="thinking"), SimpleNamespace(type="tool_use", id="t1", name="sql_query", input={"q": 1})]
    out = failover.plain_messages([{"role": "assistant", "content": blocks}, {"role": "user", "content": "plain"}])
    assert out[0]["content"] == [{"type": "text", "text": "thinking"}, {"type": "tool_use", "id": "t1", "name": "sql_query", "input": {"q": 1}}]
    assert out[1]["content"] == "plain"


# ---- plain-words fallback for servers without json_schema ------------------------------------------------------------
def test_a_server_that_rejects_json_schema_is_asked_in_plain_words_and_remembered(monkeypatch):
    sent = []

    def fake_post(url, **kw):
        sent.append(kw["json"])
        if "response_format" in kw["json"]:
            return FakeResponse(400, text="response_format json_schema is not supported by this model")
        return FakeResponse(payload=completion("Sure:\n```json\n" + json.dumps(VERDICT) + "\n```"))
    monkeypatch.setattr(oc.httpx, "post", fake_post)
    c = oc.OpenAICompatClient("k", base_url="https://example.test/v1", label="Example", key_env="EXAMPLE_KEY")
    r = c.messages.parse(model="m", max_tokens=100, system="judge", messages=[{"role": "user", "content": "x"}], output_format=copilot.PairVerdict)
    assert r.parsed_output.verdict == "same"
    assert "response_format" in sent[0] and "response_format" not in sent[1]
    assert "JSON schema" in sent[1]["messages"][0]["content"] and "judge" in sent[1]["messages"][0]["content"]
    c.messages.parse(model="m", max_tokens=100, messages=[{"role": "user", "content": "x"}], output_format=copilot.PairVerdict)
    assert "response_format" not in sent[2], "the client remembers the server has no schema mode"


def test_the_endpoint_and_label_follow_the_provider(monkeypatch):
    urls = []
    monkeypatch.setattr(oc.httpx, "post", lambda url, **kw: urls.append(url) or FakeResponse(401, text="no"))
    c = oc.OpenAICompatClient("k", base_url="https://router.huggingface.co/v1/", label="Hugging Face", key_env="HF_TOKEN")
    with pytest.raises(AssistantUnavailable, match=r"Hugging Face API key was rejected. Check HF_TOKEN") as err:
        c.messages.parse(model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}], output_format=copilot.PairVerdict)
    assert urls == ["https://router.huggingface.co/v1/chat/completions"] and err.value.kind == "auth"


def test_a_keyless_local_server_sends_no_authorization_header(monkeypatch):
    seen = {}
    monkeypatch.setattr(oc.httpx, "post", lambda url, **kw: seen.update(kw) or FakeResponse(payload=completion(json.dumps(VERDICT))))
    oc.OpenAICompatClient(None, base_url="http://localhost:11434/v1", label="Local", key_env="LLM_API_KEY").messages.parse(
        model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}], output_format=copilot.PairVerdict)
    assert seen["headers"] == {}


def test_streaming_through_the_failover_client_works_end_to_end(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    lines = sse({"choices": [{"delta": {"content": "Hi"}, "finish_reason": "stop"}]})
    monkeypatch.setattr(oc.httpx, "stream", lambda *a, **k: FakeResponse(lines=lines))
    with llm.client().messages.stream(model="m", max_tokens=5, messages=[{"role": "user", "content": "q"}]) as s:
        assert [e.text for e in s] == ["Hi"]
        assert s.get_final_message().content[0].text == "Hi"


# ---- Gemini 3: the thought signature of a tool call must be sent back on the next step ----------------------------------------
SIGNATURE = {"google": {"thought_signature": "sig-abc"}}
HISTORY = [{"role": "user", "content": "q"},
           {"role": "assistant", "content": [SimpleNamespace(type="tool_use", id="c1", name="sql_query", input={"query": "select 1"},
                                                              extra_content=SIGNATURE)]},
           {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "1"}]}]


def test_the_signature_is_echoed_only_when_the_server_needs_it():
    sent = oc.to_openai_messages(None, HISTORY, keep_extra=True)
    assert sent[1]["tool_calls"][0]["extra_content"] == SIGNATURE
    plain = oc.to_openai_messages(None, HISTORY)                    # Groq, NVIDIA, Hugging Face: the field is not sent
    assert "extra_content" not in plain[1]["tool_calls"][0]
    no_sig = [HISTORY[0], {"role": "assistant", "content": [{"type": "tool_use", "id": "c2", "name": "t", "input": {}}]}]
    assert "extra_content" not in oc.to_openai_messages(None, no_sig, keep_extra=True)[1]["tool_calls"][0]


def test_only_gemini_endpoints_keep_the_signature():
    gemini = oc.OpenAICompatClient("k", base_url="https://generativelanguage.googleapis.com/v1beta/openai")
    groq_like = oc.OpenAICompatClient("k", base_url="https://api.groq.com/openai/v1")
    assert gemini.keep_extra and not groq_like.keep_extra


def test_a_streamed_tool_call_carries_its_signature_into_the_final_message(monkeypatch):
    lines = sse({"choices": [{"delta": {"tool_calls": [{"index": 0, "id": "c1", "extra_content": SIGNATURE,
                                                         "function": {"name": "sql_query", "arguments": "{}"}}]}, "finish_reason": "tool_calls"}]})
    monkeypatch.setattr(oc.httpx, "stream", lambda *a, **k: FakeResponse(lines=lines))
    client = oc.OpenAICompatClient("k", base_url="https://generativelanguage.googleapis.com/v1beta/openai")
    with client.messages.stream(model="m", max_tokens=10, messages=[{"role": "user", "content": "q"}]) as s:
        final = s.get_final_message()
    assert final.content[0].extra_content == SIGNATURE


def test_a_tool_calls_thought_signature_survives_the_message_conversion():
    """Gemini 3 answers HTTP 400 on the step after a tool call unless the signature it attached comes back with the call."""
    sig = {"google": {"thought_signature": "abc"}}
    block = SimpleNamespace(type="tool_use", id="call_1", name="system_overview", input={}, extra_content=sig)
    plain = SimpleNamespace(type="tool_use", id="call_2", name="x", input={})                  # a provider with no signature
    out = failover.plain_messages([{"role": "assistant", "content": [block, plain]}])[0]["content"]
    assert out[0]["extra_content"] == sig and "extra_content" not in out[1]
    sent = oc.to_openai_messages(None, [{"role": "assistant", "content": out}], keep_extra=True)[0]["tool_calls"]
    assert sent[0]["extra_content"] == sig and "extra_content" not in sent[1]
    assert "extra_content" not in oc.to_openai_messages(None, [{"role": "assistant", "content": out}])[0]["tool_calls"][0]   # other servers
