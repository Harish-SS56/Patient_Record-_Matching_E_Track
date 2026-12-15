"""The assistant's tools, defined once and used by both the chat agent and the MCP server.

Every tool is read-only with respect to the matching data: they look things up, compare, summarise and search the docs. The
only write is `propose_decision`, which stores a suggestion in assistant_suggestion; it never changes an entity. Applying a
decision is a human action on the review page.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

import psycopg

from .. import config, matcher, review, stats
from ..normalize import normalise_input
from . import context, docs_index


@dataclass
class ToolContext:
    conn: psycopg.Connection
    model: object
    model_version_id: int | None = None
    model_info: dict | None = None


@dataclass
class Tool:
    name: str
    description: str
    properties: dict
    required: list[str]
    fn: Callable[..., dict]
    summarise: Callable[[dict], str] = field(default=lambda out: "done")

    def api_schema(self) -> dict:
        return {"name": self.name, "description": self.description,
                "input_schema": {"type": "object", "properties": self.properties, "required": self.required,
                                 "additionalProperties": False}}


def _int(v, name: str) -> int:
    if isinstance(v, bool) or not isinstance(v, (int, str)) or not str(v).lstrip("-").isdigit():
        raise ValueError(f"{name} must be an integer")
    return int(v)


# ---- tools ------------------------------------------------------------------------------------------------------
def search_patients(ctx: ToolContext, limit: int = 5, **fields) -> dict:
    allowed = {"given_name", "family_name", "middle_name", "dob", "sex", "phone", "address_line1", "city", "state",
               "postal_code", "member_id"}
    fields = {k: v for k, v in fields.items() if k in allowed and v not in (None, "")}
    if not any(k in fields for k in ("given_name", "family_name", "phone", "dob")):
        raise ValueError("give at least one of given_name, family_name, phone or dob")
    if "dob" in fields:
        fields["dob"] = date.fromisoformat(str(fields["dob"]))
    rec = normalise_input(fields, source="API")
    cands = matcher.score_probe(ctx.conn, ctx.model, rec, with_reasons=3)
    sparse = matcher.is_sparse(rec)
    groups = matcher.group_by_entity(cands)[: max(1, min(int(limit), 10))]
    views = context.fetch_records(ctx.conn, [c.record_id for g in groups for c in g["records"][:3]])
    out = []
    for g in groups:
        top = g["records"][0]
        out.append({"entity_id": g["entity_id"], "best_score": round(g["best_score"], 4),
                    "decision": matcher.decide(g["best_score"], ctx.model.thresholds, sparse=sparse),
                    "records": [{**context.compact(views[c.record_id]), "score": round(c.score, 4)} for c in g["records"][:3]],
                    "why": [f"{r['text']} ({r['direction']})" for r in top.reasons]})
    res = {"candidates_scored": len(cands), "entities": out,
           "meaning": "match: link automatically; review: needs a human; no_match: a different person"}
    if sparse:
        res["limited_evidence"] = matcher.LIMITED_EVIDENCE
    return res


def get_entity(ctx: ToolContext, entity_id) -> dict:
    eid = _int(entity_id, "entity_id")
    for _ in range(20):
        row = ctx.conn.execute("SELECT merged_into FROM entity WHERE entity_id = %s", (eid,)).fetchone()
        if row is None:
            raise LookupError(f"entity {entity_id} does not exist")
        if row[0] is None:
            break
        eid = row[0]
    ids = [r[0] for r in ctx.conn.execute("SELECT record_id FROM record_entity_link WHERE is_current AND entity_id = %s "
                                          "ORDER BY record_id", (eid,)).fetchall()]
    if not ids:
        raise LookupError(f"entity {entity_id} has no records")
    views = context.fetch_records(ctx.conn, ids)
    hist = ctx.conn.execute("SELECT record_id, from_entity_id, to_entity_id, reason, created_at FROM link_history "
                            "WHERE to_entity_id = %s OR from_entity_id = %s ORDER BY history_id DESC LIMIT 10",
                            (eid, eid)).fetchall()
    return {"entity_id": eid, "requested_entity_id": int(entity_id), "record_count": len(ids),
            "records": [context.compact(views[i]) for i in ids[:25]],
            "recent_history": [{"record_id": r, "from": f, "to": t, "reason": why, "at": at.isoformat()} for r, f, t, why, at in hist]}


def get_record(ctx: ToolContext, record_id) -> dict:
    rid = _int(record_id, "record_id")
    views = context.fetch_records(ctx.conn, [rid])
    if rid not in views:
        raise LookupError(f"record {record_id} does not exist")
    return views[rid]


def compare_records(ctx: ToolContext, record_a, record_b) -> dict:
    a, b = _int(record_a, "record_a"), _int(record_b, "record_b")
    views = context.fetch_records(ctx.conn, [a, b])
    if a not in views or b not in views:
        raise LookupError("one of the records does not exist")
    asm = context.assess_pair(ctx.conn, ctx.model, a, b)
    return {"record_a": context.compact(views[a]), "record_b": context.compact(views[b]), "model_score": asm["score"],
            "decision": asm["decision"], "reasons": [f"{r['text']} ({r['direction']}, {r['effect']:+.2f})" for r in asm["reasons"]],
            "same_entity_now": views[a]["entity_id"] is not None and views[a]["entity_id"] == views[b]["entity_id"]}


def review_queue(ctx: ToolContext, limit: int = 5, offset: int = 0) -> dict:
    total, pairs = review.queue_pairs(ctx.conn, ctx.model_version_id, ctx.model.thresholds, max(1, min(int(limit), 10)), int(offset))
    views = context.fetch_records(ctx.conn, sorted({i for a, b, _, _ in pairs for i in (a, b)}))
    return {"undecided_pairs": total, "pairs": [{"record_a": context.compact(views[a]), "record_b": context.compact(views[b]),
                                                 "model_score": round(s, 4),
                                                 "flag": why} for a, b, s, why in pairs]}


def system_overview(ctx: ToolContext) -> dict:
    o = stats.overview(ctx.conn, ctx.model_info, ctx.model.thresholds, ctx.model_version_id)
    return {k: o[k] for k in ("records", "entities", "sources", "entity_sizes", "link_kinds", "review", "assistant", "model",
                              "thresholds")}


def search_docs(ctx: ToolContext, query: str, limit: int = 4) -> dict:
    hits = docs_index.search(ctx.conn, str(query), max(1, min(int(limit), 6)))
    return {"results": hits, "note": "sections of the project documentation; cite the path when you use them"}


_FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|grant|revoke|truncate|copy|call|do|vacuum|analyze|reindex|cluster|"
                        r"lock|listen|notify|set|reset|execute|prepare|pg_sleep|pg_read_file|pg_ls_dir|lo_import|lo_export|dblink|"
                        r"set_config|pg_terminate_backend|pg_cancel_backend|pg_advisory_lock)\b", re.I)
MAX_ROWS = 50


def check_readonly_sql(query: str) -> str:
    """Return the query to run, or raise ValueError. A first line of defence: the transaction is read-only anyway."""
    q = query.strip().rstrip(";").strip()
    if not q:
        raise ValueError("empty query")
    if ";" in q:
        raise ValueError("one statement only")
    if "--" in q or "/*" in q:
        raise ValueError("comments are not allowed")
    if not re.match(r"^(select|with)\b", q, re.I):
        raise ValueError("only SELECT queries are allowed")
    bad = _FORBIDDEN.search(q)
    if bad:
        raise ValueError(f"'{bad.group(0)}' is not allowed in a read-only query")
    return q


def _cell(v):
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (dict, list)):
        return json.dumps(v)[:200]
    if isinstance(v, str) and len(v) > 200:
        return v[:200] + "…"
    return v


def _run_select(conn: psycopg.Connection, q: str) -> tuple[list[str], list[tuple]]:
    with conn.transaction():
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '4s'")
        cur = conn.execute(f"SELECT * FROM ({q}) AS q LIMIT {MAX_ROWS + 1}")
        return [d.name for d in cur.description], cur.fetchall()


def sql_query(ctx: ToolContext, query: str) -> dict:
    q = check_readonly_sql(query)
    url = config.readonly_database_url()
    if url:       # a separate connection as a role that cannot write (db/readonly_role.sql); the text guard stays as well
        with psycopg.connect(url, connect_timeout=5) as ro:
            cols, rows = _run_select(ro, q)
    else:
        cols, rows = _run_select(ctx.conn, q)
    return {"columns": cols, "rows": [[_cell(v) for v in r] for r in rows[:MAX_ROWS]], "row_count": min(len(rows), MAX_ROWS),
            "truncated": len(rows) > MAX_ROWS}


def propose_decision(ctx: ToolContext, record_a, record_b, verdict: str, confidence: str, rationale: str) -> dict:
    a, b = sorted((_int(record_a, "record_a"), _int(record_b, "record_b")))
    if verdict not in ("same", "different", "unsure") or confidence not in ("low", "medium", "high"):
        raise ValueError("verdict must be same|different|unsure and confidence low|medium|high")
    if not str(rationale).strip():
        raise ValueError("a rationale is required")
    ctx.conn.execute(
        "INSERT INTO assistant_suggestion (record_a, record_b, model_version_id, llm_model, verdict, confidence, rationale, origin) "
        "VALUES (%s, %s, %s, 'agent', %s, %s, %s, 'agent')", (a, b, ctx.model_version_id, verdict, confidence, str(rationale)[:1000]))
    return {"stored": True, "applied": False, "note": "Stored as a suggestion only. A reviewer decides on the Review page."}


SCHEMA_NOTE = (
    "Tables: source_record(record_id, source_system_id, source_record_key, partition, record_date, given_norm, given_canon, "
    "family_norm, middle_initial, dob, sex, phone10, street_norm, city_norm, state_norm, postal, member_prefix, member_suffix, "
    "birth_year); source_system(source_system_id, code, description); record_entity_link(record_id, entity_id, link_score, "
    "link_kind, is_current, model_version_id); entity(entity_id, merged_into); link_history(record_id, from_entity_id, "
    "to_entity_id, reason, created_at); candidate_pair(record_a, record_b, passes, score, model_version_id); "
    "review_decision(record_a, record_b, verdict, reviewer, note, created_at); assistant_suggestion(record_a, record_b, verdict, "
    "confidence, rationale, origin, created_at). Join source_record to source_system for the source code; use is_current for the "
    "current link.")

_PERSON_PROPS = {
    "given_name": {"type": "string"}, "family_name": {"type": "string"}, "middle_name": {"type": "string"},
    "dob": {"type": "string", "description": "ISO date YYYY-MM-DD"}, "sex": {"type": "string", "enum": ["M", "F"]},
    "phone": {"type": "string"}, "address_line1": {"type": "string"}, "city": {"type": "string"}, "state": {"type": "string"},
    "postal_code": {"type": "string"}, "member_id": {"type": "string", "description": "full or partial insurance member number"},
    "limit": {"type": "integer", "description": "entities to return, 1-10 (default 5)"},
}

TOOLS: list[Tool] = [
    Tool("search_patients", "Find the stored patients (entities) that a described person probably is. Give whatever fields are "
         "known; the matcher blocks, scores and explains. Returns entities with their best-matching records, a score from 0 to 1, "
         "a decision (match / review / no_match) and the reasons.", _PERSON_PROPS, [], search_patients,
         lambda o: f"{len(o['entities'])} entities from {o['candidates_scored']} candidate records"),
    Tool("get_entity", "All records currently linked to an entity, with the recent link history. A merged-away entity resolves to "
         "the one it was merged into.", {"entity_id": {"type": "integer"}}, ["entity_id"], get_entity,
         lambda o: f"entity {o['entity_id']}: {o['record_count']} records"),
    Tool("get_record", "One stored record with its normalised fields and current entity.", {"record_id": {"type": "integer"}},
         ["record_id"], get_record, lambda o: f"record {o['record_id']}"),
    Tool("compare_records", "Compare two stored records: the matching model's score, decision and the reasons behind it, "
         "and whether they are in the same entity now.", {"record_a": {"type": "integer"}, "record_b": {"type": "integer"}},
         ["record_a", "record_b"], compare_records, lambda o: f"score {o['model_score']} ({o['decision']})"),
    Tool("review_queue", "The record pairs the model is unsure about that nobody has decided yet, most uncertain first.",
         {"limit": {"type": "integer"}, "offset": {"type": "integer"}}, [], review_queue,
         lambda o: f"{o['undecided_pairs']} undecided pairs, showing {len(o['pairs'])}"),
    Tool("system_overview", "Counts and health of the system: records per source with field completeness, entities, entity "
         "sizes, link kinds, review backlog and decisions, AI suggestion agreement, active model and thresholds.", {}, [],
         system_overview, lambda o: f"{o['records']} records, {o['entities']} entities"),
    Tool("search_docs", "Search the project documentation (architecture, data model, API, evaluation and error analysis, runbook, "
         "limitations, data description). Use it for any question about how the system works or what the results are.",
         {"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"], search_docs,
         lambda o: "; ".join(f"{r['path']} > {r['heading']}" for r in o["results"][:3]) or "no result"),
    Tool("sql_query", "Run ONE read-only SELECT against the database for analytics (counts, distributions, lists). At most "
         f"{MAX_ROWS} rows, 4 second limit. " + SCHEMA_NOTE, {"query": {"type": "string"}}, ["query"], sql_query,
         lambda o: f"{o['row_count']} rows" + (" (truncated)" if o["truncated"] else "")),
    Tool("propose_decision", "Store your suggested verdict for a pair of records so that a human reviewer sees it. It is NOT "
         "applied; only a human decision changes entities.", {"record_a": {"type": "integer"}, "record_b": {"type": "integer"},
                                                             "verdict": {"type": "string", "enum": ["same", "different", "unsure"]},
                                                             "confidence": {"type": "string", "enum": ["low", "medium", "high"]},
                                                             "rationale": {"type": "string"}},
         ["record_a", "record_b", "verdict", "confidence", "rationale"], propose_decision, lambda o: "suggestion stored (not applied)"),
]
BY_NAME = {t.name: t for t in TOOLS}


def run_tool(ctx: ToolContext, name: str, args: dict) -> tuple[dict, bool]:
    """(result, ok). Errors are returned as data so the model can recover instead of the request failing."""
    tool = BY_NAME.get(name)
    if tool is None:
        return {"error": f"unknown tool {name}"}, False
    if not isinstance(args, dict):
        return {"error": "arguments must be an object"}, False
    try:
        return tool.fn(ctx, **args), True
    except (ValueError, LookupError, TypeError) as exc:
        return {"error": str(exc)}, False
    except psycopg.Error as exc:
        return {"error": f"database error: {exc.__class__.__name__}: {str(exc).splitlines()[0][:200]}"}, False
