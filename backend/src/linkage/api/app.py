"""FastAPI service: match a record, ingest and link a record, review uncertain pairs.

OpenAPI is generated from these routes (/docs, /openapi.json). The React app in frontend/ is built to
static files and served from this same process when frontend/dist exists.
"""
from __future__ import annotations

import json
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .. import __version__, config, db, incremental, matcher, training
from .. import features as F
from ..blocking import PASS_BITS
from ..model import PairModel
from ..normalize import normalise_input
from ..reasons import top_reasons
from .schemas import (DecisionIn, EntityMatch, LinkResponse, MatchRequest, MatchResponse, RecordIn, RecordMatch,
                      RecordView, Reason, ReviewItem, ReviewQueue)

RECORD_SQL = """
SELECT r.record_id, s.code, r.source_record_key, r.given_norm, r.family_norm, r.middle_initial, r.dob, r.sex,
       r.phone10, r.street_norm, r.city_norm, r.state_norm, r.postal, r.external_health_id, l.entity_id
FROM source_record r
JOIN source_system s USING (source_system_id)
LEFT JOIN record_entity_link l ON l.record_id = r.record_id AND l.is_current
WHERE r.record_id = ANY(%s)"""


def _view(row: tuple) -> RecordView:
    keys = ("record_id", "source_system", "source_record_key", "given_name", "family_name", "middle_initial", "dob",
            "sex", "phone", "street", "city", "state", "postal", "external_health_id", "entity_id")
    return RecordView(**dict(zip(keys, row)))


def _views(conn: psycopg.Connection, ids: list[int]) -> dict[int, RecordView]:
    return {r[0]: _view(r) for r in conn.execute(RECORD_SQL, (ids,)).fetchall()} if ids else {}


def _pass_names(mask: int) -> list[str]:
    return [n for n, bit in PASS_BITS.items() if mask & bit]


def create_app(database_url: str | None = None, model_dir: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.database_url = database_url or config.database_url()
        app.state.model = None
        app.state.model_version_id = None
        app.state.model_info = None
        try:
            with db.connect(app.state.database_url) as conn:
                if model_dir is None:
                    training.ensure_active_model(conn)      # fresh database: register the shipped artifact
                row = conn.execute("SELECT model_version_id, name, algorithm, created_at FROM model_version "
                                   "WHERE is_active").fetchone()
            if row:
                path = (model_dir or config.ARTIFACT_DIR) / row[1]
                app.state.model = PairModel.load(path)
                app.state.model_version_id = row[0]
                app.state.model_info = {"model_version_id": row[0], "name": row[1], "algorithm": row[2],
                                        "created_at": row[3].isoformat()}
        except psycopg.Error:
            pass                                    # /health reports the database problem
        yield

    app = FastAPI(
        title="Patient record matching API",
        version=__version__,
        description="Find likely matches for a patient record, link new records to entities, review uncertain pairs.",
        lifespan=lifespan,
    )
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                       allow_methods=["*"], allow_headers=["*"])

    def get_conn(request: Request):
        # autocommit: every write path opens its own explicit conn.transaction()
        with db.connect(request.app.state.database_url, autocommit=True) as conn:
            yield conn

    def need_model(request: Request) -> PairModel:
        if request.app.state.model is None:
            raise HTTPException(503, "no active model: run `python -m linkage train` and restart")
        return request.app.state.model

    # ---- operations -------------------------------------------------------------------------------------
    @app.get("/health", tags=["ops"])
    def health(request: Request):
        try:
            with db.connect(request.app.state.database_url) as conn:
                conn.execute("SELECT 1")
        except psycopg.Error as exc:
            raise HTTPException(503, f"database unavailable: {exc.__class__.__name__}") from exc
        return {"status": "ok", "model_loaded": request.app.state.model is not None}

    @app.get("/version", tags=["ops"])
    def version(request: Request):
        model = request.app.state.model
        return {"api_version": __version__, "git_sha": config.GIT_SHA, "model": request.app.state.model_info,
                "thresholds": model.thresholds if model else None}

    # ---- matching ---------------------------------------------------------------------------------------
    @app.post("/v1/match", response_model=MatchResponse, tags=["matching"],
              summary="Rank the stored entities that this record probably belongs to")
    def match(body: MatchRequest, request: Request, conn: psycopg.Connection = Depends(get_conn),
              model: PairModel = Depends(need_model)):
        t0 = time.perf_counter()
        rec = normalise_input(body.record.model_dump(), source=body.record.source_system)
        with conn.transaction():
            cands = matcher.score_probe(conn, model, rec, with_reasons=body.limit)
        groups = matcher.group_by_entity(cands)[: body.limit]
        shown = [c.record_id for g in groups for c in g["records"][:5]]
        views = _views(conn, shown)
        out = []
        for g in groups:
            recs = [RecordMatch(record=views[c.record_id], score=round(c.score, 4),
                                decision=matcher.decide(c.score, model.thresholds), blocking_passes=_pass_names(c.passes),
                                reasons=[Reason(**r) for r in c.reasons]) for c in g["records"][:5]]
            out.append(EntityMatch(entity_id=g["entity_id"], score=round(g["best_score"], 4),
                                   decision=matcher.decide(g["best_score"], model.thresholds), records=recs))
        return MatchResponse(model=model.name, thresholds=model.thresholds, candidates_scored=len(cands), matches=out,
                             took_ms=round((time.perf_counter() - t0) * 1000, 1))

    @app.post("/v1/records", response_model=LinkResponse, status_code=201, tags=["matching"],
              summary="Store a new record and link it to an entity (incremental linking)")
    def add_record(body: RecordIn, request: Request, conn: psycopg.Connection = Depends(get_conn),
                   model: PairModel = Depends(need_model)):
        key = body.source_record_key or f"API-{uuid.uuid4().hex[:12]}"
        rec = normalise_input(body.model_dump(), source=body.source_system, key=key)
        rec.raw = json.loads(body.model_dump_json())
        try:
            return incremental.link_record(conn, model, rec, batch="online",
                                           model_version_id=request.app.state.model_version_id)
        except psycopg.errors.UniqueViolation as exc:
            raise HTTPException(409, f"record {body.source_system}/{key} already exists") from exc
        except psycopg.errors.CheckViolation as exc:
            raise HTTPException(422, f"record violates a data constraint: {exc.diag.constraint_name}") from exc

    @app.get("/v1/records/{record_id}", response_model=RecordView, tags=["records"])
    def get_record(record_id: int, conn: psycopg.Connection = Depends(get_conn)):
        views = _views(conn, [record_id])
        if record_id not in views:
            raise HTTPException(404, "record not found")
        return views[record_id]

    @app.get("/v1/entities/{entity_id}", tags=["records"], summary="All records currently linked to an entity")
    def get_entity(entity_id: int, conn: psycopg.Connection = Depends(get_conn)):
        requested = entity_id
        for _ in range(20):                      # follow merged_into: a merged-away entity points at its survivor
            row = conn.execute("SELECT merged_into FROM entity WHERE entity_id = %s", (entity_id,)).fetchone()
            if row is None or row[0] is None:
                break
            entity_id = row[0]
        ids = [r[0] for r in conn.execute(
            "SELECT record_id FROM record_entity_link WHERE is_current AND entity_id = %s ORDER BY record_id",
            (entity_id,)).fetchall()]
        if not ids:
            raise HTTPException(404, "entity not found or has no records")
        views = _views(conn, ids)
        history = [{"record_id": r, "from_entity_id": f, "to_entity_id": t, "reason": why, "at": at.isoformat()}
                   for r, f, t, why, at in conn.execute(
                       "SELECT record_id, from_entity_id, to_entity_id, reason, created_at FROM link_history "
                       "WHERE to_entity_id = %s OR from_entity_id = %s ORDER BY history_id", (entity_id, entity_id)).fetchall()]
        return {"entity_id": entity_id, "requested_entity_id": requested, "records": [views[i] for i in ids],
                "history": history}

    # ---- review -----------------------------------------------------------------------------------------
    @app.get("/v1/review/queue", response_model=ReviewQueue, tags=["review"],
             summary="Uncertain pairs, most uncertain first, that nobody has decided yet")
    def review_queue(request: Request, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                     conn: psycopg.Connection = Depends(get_conn), model: PairModel = Depends(need_model)):
        mv = request.app.state.model_version_id
        low = model.thresholds.get("t_review_low", 0.1)
        high = model.thresholds.get("t_review_high", 0.9)
        where = ("((p.needs_review AND (%(mv)s::int IS NULL OR p.model_version_id IS NULL OR p.model_version_id = %(mv)s)) "
                 "OR (p.model_version_id = %(mv)s AND p.score >= %(low)s AND p.score < %(high)s)) "
                 "AND NOT EXISTS "
                 "(SELECT 1 FROM review_decision d WHERE d.record_a = p.record_a AND d.record_b = p.record_b)")
        params = {"mv": mv, "low": low, "high": high, "limit": limit, "offset": offset}
        total = conn.execute(f"SELECT count(*) FROM candidate_pair p WHERE {where}", params).fetchone()[0]
        pairs = conn.execute(
            f"SELECT p.record_a, p.record_b, p.score, p.review_reason FROM candidate_pair p WHERE {where} "
            "ORDER BY p.needs_review DESC, abs(p.score - 0.5), p.record_a, p.record_b LIMIT %(limit)s OFFSET %(offset)s",
            params,
        ).fetchall()
        ids = sorted({i for a, b, _, _ in pairs for i in (a, b)})
        views = _views(conn, ids)
        items = []
        if pairs:
            R = F.Records.load(conn, ids=ids)
            X = F.pair_features(R, [a for a, _, _, _ in pairs], [b for _, b, _, _ in pairs], model.stats)
            contrib = model.contributions(X)
            for (a, b, s, rr), xr, cr in zip(pairs, X, contrib):
                ea, eb = views[a].entity_id, views[b].entity_id
                items.append(ReviewItem(record_a=views[a], record_b=views[b], score=round(s, 4),
                                        same_entity=ea is not None and ea == eb,
                                        review_reason=rr,
                                        reasons=[Reason(**r) for r in top_reasons(model.feature_names, xr, cr, k=6)]))
        return ReviewQueue(total=total, items=items)

    @app.post("/v1/review/decisions", tags=["review"],
              summary="Record a reviewer's verdict; the entities are repaired in the same transaction")
    def decide(body: DecisionIn, request: Request, conn: psycopg.Connection = Depends(get_conn)):
        try:
            return incremental.apply_decision(conn, body.record_a, body.record_b, body.verdict, body.reviewer,
                                              body.note, request.app.state.model_version_id)
        except psycopg.errors.ForeignKeyViolation as exc:
            raise HTTPException(404, "one of the records does not exist") from exc

    # ---- metrics ----------------------------------------------------------------------------------------
    @app.get("/v1/metrics", tags=["ops"], summary="Evaluation results of the active model (dev partition)")
    def metrics(request: Request):
        path = config.DOCS_DIR / "evaluation" / "results_dev.json"
        report = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        model = request.app.state.model
        return {"model": request.app.state.model_info, "model_metrics": model.metrics if model else None,
                "dev_report": {k: v for k, v in (report or {}).items() if k != "error_analysis"} or None}

    if config.FRONTEND_DIST.exists():
        app.mount("/", StaticFiles(directory=config.FRONTEND_DIST, html=True), name="ui")
    return app


app = create_app()
