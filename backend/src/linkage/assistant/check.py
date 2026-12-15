"""`python -m linkage llm-check`: does each configured provider actually work for what the assistant needs?

Two capabilities are probed with one tiny request each: a structured answer (the copilot and onboarding) and a tool call over a
stream (the chat agent). Keys are never printed. Run it after adding a key or changing a model, because free providers differ
in which models support tools.
"""
from __future__ import annotations

import time

from pydantic import BaseModel

from .. import config
from .errors import AssistantUnavailable
from .failover import FailoverClient


class _Answer(BaseModel):
    word: str


_TOOL = {"name": "add", "description": "Add two integers and return the sum.",
         "input_schema": {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}}, "required": ["a", "b"]}}


def check_provider(p: config.Provider) -> dict:
    fc = FailoverClient([p])
    out = {"provider": p.name, "model": p.model, "structured": None, "tools": None, "ms": None, "problem": None}
    started = time.perf_counter()
    try:
        r = fc.messages.parse(model=p.model, max_tokens=300, system="Answer with the requested JSON only.",
                              messages=[{"role": "user", "content": 'Return {"word": "ready"}.'}], output_format=_Answer,
                              output_config={"effort": "low"})
        out["structured"] = bool(r.parsed_output and r.parsed_output.word)
    except AssistantUnavailable as exc:
        out["structured"], out["problem"] = False, str(exc)
    try:
        with fc.messages.stream(model=p.model, max_tokens=400, tools=[_TOOL], output_config={"effort": "low"},
                                messages=[{"role": "user", "content": "Use the add tool to add 19 and 23."}]) as s:
            for _ in s:
                pass
            final = s.get_final_message()
        uses = [b for b in final.content if getattr(b, "type", "") == "tool_use"]
        out["tools"] = bool(uses and uses[0].name == "add")
    except AssistantUnavailable as exc:
        out["tools"], out["problem"] = False, out["problem"] or str(exc)
    out["ms"] = round((time.perf_counter() - started) * 1000)
    return out


def run(log=print) -> int:
    chain = config.provider_chain()
    if not chain:
        log("No provider is configured. Set ANTHROPIC_API_KEY, GEMINI_API_KEY_1, GROQ_API_KEY, NVIDIA_API_KEY, HF_TOKEN, or LLM_BASE_URL + LLM_MODEL.")
        return 1
    ok = False
    for p in chain:
        r = check_provider(p)
        mark = lambda v: "yes" if v else "NO"          # noqa: E731
        log(f"{p.label:<16} {p.model:<36} structured answers: {mark(r['structured'])}   tool calls: {mark(r['tools'])}   {r['ms']} ms")
        if r["problem"]:
            log(f"    {r['problem']}")
        ok = ok or bool(r["structured"])
    log("\nOrder used by the assistant: " + " -> ".join(p.label for p in chain))
    return 0 if ok else 1
