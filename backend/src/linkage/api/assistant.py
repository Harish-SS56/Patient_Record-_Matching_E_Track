"""Routes for the AI layer and the views built on it: pair explanation, entity graph, statistics, copilot, chat.

None of these routes changes an entity. The language model only advises; the review decision route in app.py is the one
way a link changes, and it needs a human reviewer name.
"""
from __future__ import annotations

import json
import threading
import time
from collections import deque

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from .. import config, db, matcher, stats
from ..assistant import agent, context, copilot, llm, tools
from ..model import PairModel
from ..observability import log
from .deps import get_conn, need_model
from .schemas import PairExplanation, Reason, Suggestion

router = APIRouter()

_calls: deque[float] = deque()
_calls_lock = threading.Lock()


def _rate_limit(per_minute: int | None = None) -> None:
    """The API has no login, so cap how fast any client can spend the language-model budget."""
    limit = per_minute or config.ASSISTANT_RATE_PER_MIN
    now = time.monotonic()
    with _calls_lock:
        while _calls and now - _calls[0] > 60:
            _calls.popleft()
        if len(_calls) >= limit:
            raise HTTPException(429, "too many assistant requests; wait a minute and retry")
        _calls.append(now)


def _assistant_guard() -> None:
    if not config.assistant_enabled():
        raise HTTPException(503, "AI assistance is not configured: set a provider key in .env (ANTHROPIC_API_KEY, GROQ_API_KEY or LLM_BASE_URL with LLM_API_KEY)")


def _entity_root(conn: psycopg.Connection, entity_id: int) -> int:
    for _ in range(20):                      # a merged-away entity points at its survivor
        row = conn.execute("SELECT merged_into FROM entity WHERE entity_id = %s", (entity_id,)).fetchone()
        if row is None or row[0] is None:
            break
        entity_id = row[0]
    return entity_id


def _latest_decisions(conn: psycopg.Connection, pairs: list[tuple[int, int]]) -> dict[tuple[int, int], dict]:
    if not pairs:
        return {}
    rows = conn.execute(
        "SELECT DISTINCT ON (d.record_a, d.record_b) d.record_a, d.record_b, d.verdict, d.reviewer, d.created_at "
        "FROM review_decision d JOIN unnest(%s::bigint[], %s::bigint[]) AS q(a, b) ON d.record_a = q.a AND d.record_b = q.b "
        "ORDER BY d.record_a, d.record_b, d.created_at DESC", ([a for a, _ in pairs], [b for _, b in pairs])).fetchall()
    return {(a, b): {"verdict": v, "reviewer": who, "at": at.isoformat()} for a, b, v, who, at in rows}


def cached_suggestions(conn: psycopg.Connection, pairs: list[tuple[int, int]], model_version_id: int | None) -> dict:
    """The newest stored copilot or agent suggestion for each pair, in one query."""
    if not pairs:
        return {}
    rows = conn.execute(
        "SELECT DISTINCT ON (s.record_a, s.record_b) s.record_a, s.record_b, s.verdict, s.confidence, s.rationale, s.evidence, "
        "s.llm_model, s.created_at FROM assistant_suggestion s JOIN unnest(%s::bigint[], %s::bigint[]) AS q(a, b) "
        "ON s.record_a = q.a AND s.record_b = q.b WHERE s.origin IN ('copilot', 'agent') "
        "ORDER BY s.record_a, s.record_b, s.created_at DESC", ([a for a, _ in pairs], [b for _, b in pairs])).fetchall()
    return {(a, b): Suggestion(verdict=v, confidence=c, rationale=r, evidence_for=ev.get("evidence_for", []),
                               evidence_against=ev.get("evidence_against", []), check_next=ev.get("check_next"), cached=True,
                               llm_model=m, created_at=at.isoformat())
            for a, b, v, c, r, ev, m, at in rows}


# ---- views ------------------------------------------------------------------------------------------------------
@router.get("/v1/stats", tags=["ops"], summary="What is in the database and how the review process is going")
def get_stats(request: Request, conn: psycopg.Connection = Depends(get_conn)):
    model = request.app.state.model
    return stats.overview(conn, request.app.state.model_info, model.thresholds if model else None,
                          request.app.state.model_version_id)


@router.get("/v1/pairs/{record_a}/{record_b}", response_model=PairExplanation, tags=["records"],
            summary="The model's score for any two stored records, with the reasons")
def explain_pair(record_a: int, record_b: int, request: Request, conn: psycopg.Connection = Depends(get_conn),
                 model: PairModel = Depends(need_model)):
    from .app import _views
    if record_a == record_b:
        raise HTTPException(422, "pick two different records")
    a, b = sorted((record_a, record_b))
    views = _views(conn, [a, b])
    if a not in views or b not in views:
        raise HTTPException(404, "one of the records does not exist")
    asm = context.assess_pair(conn, model, a, b, reasons=8)
    ea, eb = views[a].entity_id, views[b].entity_id
    return PairExplanation(record_a=views[a], record_b=views[b], score=asm["score"], decision=asm["decision"],
                           same_entity=ea is not None and ea == eb, reasons=[Reason(**r) for r in asm["reasons"]],
                           human_decision=_latest_decisions(conn, [(a, b)]).get((a, b)),
                           suggestion=cached_suggestions(conn, [(a, b)], request.app.state.model_version_id).get((a, b)))


@router.get("/v1/entities/{entity_id}/graph", tags=["records"],
            summary="Records of an entity as a graph: model score on every pair")
def entity_graph(entity_id: int, conn: psycopg.Connection = Depends(get_conn), model: PairModel = Depends(need_model),
                 limit: int = Query(24, ge=2, le=40)):
    from .app import _views
    root = _entity_root(conn, entity_id)
    ids = [r[0] for r in conn.execute("SELECT record_id FROM record_entity_link WHERE is_current AND entity_id = %s "
                                      "ORDER BY record_id", (root,)).fetchall()]
    if not ids:
        raise HTTPException(404, "entity not found or has no records")
    total = len(ids)
    ids = ids[:limit]
    views = _views(conn, ids)
    edges = context.record_pair_graph(conn, model, ids)
    decided = _latest_decisions(conn, [(e["a"], e["b"]) for e in edges])
    for e in edges:
        e["decision"] = decided.get((e["a"], e["b"]))
        e["band"] = matcher.decide(e["score"], model.thresholds)
    return {"entity_id": root, "total_records": total, "truncated": total > len(ids),
            "nodes": [views[i] for i in ids if i in views], "edges": edges, "thresholds": model.thresholds}


# ---- assistant --------------------------------------------------------------------------------------------------
@router.get("/v1/assistant/status", tags=["assistant"])
def assistant_status(request: Request, conn: psycopg.Connection = Depends(get_conn)):
    chunks = conn.execute("SELECT count(*) FROM doc_chunk").fetchone()[0]
    from ..assistant import failover
    chain = [{"name": p.name, "label": p.label, "model": p.model, "cooling_down_seconds": round(failover.cooling(p.name))}
             for p in config.provider_chain()]
    return {"enabled": config.assistant_enabled(), "provider": config.llm_provider(), "providers": chain,
            "copilot_model": config.COPILOT_MODEL, "agent_model": config.AGENT_MODEL,
            "doc_chunks": chunks, "tools": [{"name": t.name, "description": t.description} for t in tools.TOOLS],
            "rate_limit_per_minute": config.ASSISTANT_RATE_PER_MIN}


class SuggestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record_a: int = Field(gt=0)
    record_b: int = Field(gt=0)
    with_model_score: bool = Field(False, description="Show the matching model's score and reasons to the language model. Off "
                                                      "by default: a blind second opinion was more useful in the offline experiment")
    refresh: bool = Field(False, description="Ignore a stored suggestion and ask again")


@router.post("/v1/assistant/suggest", response_model=Suggestion, tags=["assistant"],
             summary="Second opinion on a pair of records (advisory; a reviewer decides)")
def suggest(body: SuggestRequest, request: Request, conn: psycopg.Connection = Depends(get_conn),
            model: PairModel = Depends(need_model)):
    if body.record_a == body.record_b:
        raise HTTPException(422, "pick two different records")
    _assistant_guard()
    if body.refresh or not cached_suggestions(conn, [tuple(sorted((body.record_a, body.record_b)))], None):
        _rate_limit()
    try:
        out = copilot.suggest(conn, model, body.record_a, body.record_b, model_version_id=request.app.state.model_version_id,
                              with_model_score=body.with_model_score, refresh=body.refresh)
    except LookupError as exc:
        raise HTTPException(404, str(exc)) from exc
    except llm.AssistantUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    return Suggestion(**{k: v for k, v in out.items() if k in Suggestion.model_fields})


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=6000)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    messages: list[ChatMessage] = Field(min_length=1, max_length=20)


@router.post("/v1/assistant/chat", tags=["assistant"],
             summary="Chat with the records assistant; the answer streams as server-sent events")
def chat(body: ChatRequest, request: Request, model: PairModel = Depends(need_model)):
    if body.messages[-1].role != "user":
        raise HTTPException(422, "the last message must be from the user")
    _assistant_guard()
    _rate_limit()
    url = request.app.state.database_url
    mv, info = request.app.state.model_version_id, request.app.state.model_info

    def events():
        try:
            with db.connect(url, autocommit=True) as conn:
                ctx = tools.ToolContext(conn, model, mv, info)
                for ev in agent.stream_chat(ctx, [m.model_dump() for m in body.messages]):
                    yield f"data: {json.dumps(ev, default=str)}\n\n"
        except llm.AssistantUnavailable as exc:
            yield f"data: {json.dumps({'type': 'error', 'message': str(exc)})}\n\n"
        except psycopg.Error:
            yield f"data: {json.dumps({'type': 'error', 'message': 'The database is unavailable.'})}\n\n"
        except Exception:      # noqa: BLE001 - a stream that just stops looks like a hang; say something and log the cause
            log.exception("assistant stream failed")
            yield f"data: {json.dumps({'type': 'error', 'message': 'Something went wrong while answering. Try again.'})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def warm_up(conn_url: str, model) -> None:
    """Prime the structured-output schema once so the first reviewer click is not slow. Never raises."""
    try:
        llm.client().messages.parse(
            model=config.COPILOT_MODEL, max_tokens=800, system=copilot.SYSTEM, output_format=copilot.PairVerdict,
            output_config={"effort": config.COPILOT_EFFORT},
            messages=[{"role": "user", "content": copilot.build_prompt(_WARM_A, _WARM_B, None)}])
    except Exception:       # noqa: BLE001 - a failed warm-up changes nothing
        pass


_WARM_A = {"source": "HOSP", "record_date": "2020-01-01", "given_name": "ana", "middle_initial": None, "family_name": "diaz",
           "dob": "1980-02-03", "sex": "F", "phone": None, "street": None, "city": "austin", "state": "TX", "postal": None,
           "member_prefix": None, "member_suffix": None}
_WARM_B = {**_WARM_A, "source": "PHARM", "given_name": "anna"}
