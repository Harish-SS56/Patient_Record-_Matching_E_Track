"""FastAPI service: match a record, ingest and link a record, review uncertain pairs.

OpenAPI is generated from these routes (/docs, /openapi.json). The React app in frontend/ is built to
static files and served from this same process when frontend/dist exists.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool

from .. import __version__, auth, config, db, incremental, matcher, training
from .. import features as F
from .. import review as review_queue_sql
from ..assistant import docs_index
from ..blocking import PASS_BITS
from ..model import PairModel
from ..normalize import normalise_input
from ..observability import RequestContextMiddleware, configure_logging, log
from ..reasons import top_reasons
from . import assistant as assistant_routes
from . import auth_routes
from .deps import get_conn, guard, need_model
from .schemas import (
    DecisionIn,
    EntityMatch,
    LinkResponse,
    MatchRequest,
    MatchResponse,
    Reason,
    RecordIn,
    RecordMatch,
    RecordView,
    ReviewItem,
    ReviewQueue,
)
from .spa import SPAStaticFiles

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


def _bootstrap_admin(app: FastAPI) -> None:
    """BOOTSTRAP_ADMIN_USERNAME / BOOTSTRAP_ADMIN_PASSWORD create the first account when it does not exist yet (idempotent)."""
    username, password = os.environ.get("BOOTSTRAP_ADMIN_USERNAME"), os.environ.get("BOOTSTRAP_ADMIN_PASSWORD")
    if not (username and password and app.state.pool):
        return
    try:
        with app.state.pool.connection() as conn:
            if auth.lookup_active(conn, username) is None and not conn.execute(
                    "SELECT 1 FROM app_user WHERE lower(username) = lower(%s)", (username,)).fetchone():
                auth.create_user(conn, username, password, "admin", "Administrator")
                log.info("bootstrap administrator created", extra={"fields": {"username": username}})
    except (psycopg.Error, ValueError) as exc:
        log.error("bootstrap administrator not created: %s", exc)


def create_app(database_url: str | None = None, model_dir: Path | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        auth.check_configuration()
        app.state.database_url = database_url or config.database_url()
        app.state.model = None
        app.state.model_version_id = None
        app.state.model_info = None
        app.state.pool = None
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
        except psycopg.Error as exc:
            log.error("start-up could not load the model: %s", exc.__class__.__name__)   # /health reports the database problem
        # one pool for the whole process: opening a connection per request costs a TCP + auth round trip each time
        app.state.pool = ConnectionPool(app.state.database_url, min_size=1, max_size=config.DB_POOL_MAX, open=False,
                                        kwargs={"autocommit": True}, name="api", timeout=10,
                                        check=ConnectionPool.check_connection)
        try:
            app.state.pool.open(wait=True, timeout=10)
        except Exception as exc:       # noqa: BLE001 - the API still starts so /health can say what is wrong
            log.error("connection pool could not open: %s", exc.__class__.__name__)
        _bootstrap_admin(app)
        if model_dir is None:                       # real start-up (tests pass their own model_dir)
            try:
                with db.connect(app.state.database_url, autocommit=True) as conn:
                    docs_index.sync(conn)           # the assistant answers questions from the project docs
            except (psycopg.Error, OSError) as exc:
                log.warning("document index not refreshed: %s", exc.__class__.__name__)
            if config.assistant_enabled():
                threading.Thread(target=assistant_routes.warm_up, args=(app.state.database_url, app.state.model),
                                 daemon=True).start()
        yield
        if app.state.pool is not None:
            app.state.pool.close()

    app = FastAPI(
        title="Patient record matching API",
        version=__version__,
        description="Find likely matches for a patient record, link new records to entities, review uncertain pairs.",
        lifespan=lifespan,
        dependencies=[Depends(guard)],       # every /v1 route needs a credential when enforcement is on (see auth.py)
    )
    # Browsers calling from another origin (for example the UI on Vercel) must be listed in CORS_ORIGINS.
    app.add_middleware(CORSMiddleware, allow_origins=config.cors_origins(), allow_methods=["GET", "POST", "OPTIONS"],
                       allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Request-ID"],
                       expose_headers=["X-Request-ID"], max_age=600)
    app.add_middleware(RequestContextMiddleware)      # outermost: request id, access log, security headers

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        """Never show a stack trace or an internal message; the request id lets an operator find the log line."""
        rid = getattr(request.state, "request_id", "-")
        log.error("unhandled error on %s %s", request.method, request.url.path, exc_info=exc, extra={"fields": {"request_id": rid}})
        return JSONResponse({"detail": "internal error", "request_id": rid}, status_code=500, headers={"X-Request-ID": rid})

    # ---- operations -------------------------------------------------------------------------------------
    @app.get("/health", tags=["ops"])
    def health(request: Request):
        try:
            with db.connect(request.app.state.database_url, autocommit=True) as conn:     # a fresh connection: the pool may hide an outage
                pending = db.pending_migrations(conn)
        except psycopg.Error as exc:
            raise HTTPException(503, f"database unavailable: {exc.__class__.__name__}") from exc
        if pending:       # serving against an old schema fails request by request with opaque errors; say so once, here
            raise HTTPException(503, f"database schema is behind: run `python -m linkage migrate` ({len(pending)} pending, next {pending[0]})")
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
        sparse = matcher.is_sparse(rec)
        out = []
        for g in groups:
            recs = [RecordMatch(record=views[c.record_id], score=round(c.score, 4),
                                decision=matcher.decide(c.score, model.thresholds, sparse=sparse), blocking_passes=_pass_names(c.passes),
                                reasons=[Reason(**r) for r in c.reasons]) for c in g["records"][:5]]
            out.append(EntityMatch(entity_id=g["entity_id"], score=round(g["best_score"], 4),
                                   decision=matcher.decide(g["best_score"], model.thresholds, sparse=sparse), records=recs))
        return MatchResponse(model=model.name, thresholds=model.thresholds, candidates_scored=len(cands), matches=out,
                             took_ms=round((time.perf_counter() - t0) * 1000, 1), limited_evidence=sparse,
                             note=matcher.LIMITED_EVIDENCE if sparse else None)

    @app.post("/v1/records", response_model=LinkResponse, status_code=201, tags=["matching"],
              summary="Store a new record and link it to an entity (incremental linking)")
    def add_record(body: RecordIn, request: Request, conn: psycopg.Connection = Depends(get_conn),
                   model: PairModel = Depends(need_model), user: auth.Principal = Depends(auth.require_role("reviewer"))):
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
        total, pairs = review_queue_sql.queue_pairs(conn, request.app.state.model_version_id, model.thresholds, limit, offset)
        ids = sorted({i for a, b, _, _ in pairs for i in (a, b)})
        views = _views(conn, ids)
        items = []
        suggestions = assistant_routes.cached_suggestions(conn, [(a, b) for a, b, _, _ in pairs], request.app.state.model_version_id)
        if pairs:
            R = F.Records.load(conn, ids=ids)
            X = F.pair_features(R, [a for a, _, _, _ in pairs], [b for _, b, _, _ in pairs], model.stats)
            contrib = model.contributions(X)
            for (a, b, s, rr), xr, cr in zip(pairs, X, contrib):
                ea, eb = views[a].entity_id, views[b].entity_id
                items.append(ReviewItem(record_a=views[a], record_b=views[b], score=round(s, 4),
                                        same_entity=ea is not None and ea == eb, suggestion=suggestions.get((a, b)),
                                        review_reason=rr,
                                        reasons=[Reason(**r) for r in top_reasons(model.feature_names, xr, cr, k=6)]))
        return ReviewQueue(total=total, items=items)

    @app.post("/v1/review/decisions", tags=["review"],
              summary="Record a reviewer's verdict; the entities are repaired in the same transaction")
    def decide(body: DecisionIn, request: Request, conn: psycopg.Connection = Depends(get_conn),
               user: auth.Principal = Depends(auth.require_role("reviewer"))):
        # a signed-in user is the reviewer of record; the name in the body is only used when nobody is signed in
        reviewer = body.reviewer if user.via == "anonymous" else user.username
        if not reviewer:
            raise HTTPException(422, "reviewer is required when the API is open")
        try:
            return incremental.apply_decision(conn, body.record_a, body.record_b, body.verdict, reviewer,
                                              body.note, request.app.state.model_version_id)
        except psycopg.errors.ForeignKeyViolation as exc:
            raise HTTPException(404, "one of the records does not exist") from exc

    # ---- metrics ----------------------------------------------------------------------------------------
    @app.get("/v1/metrics", tags=["ops"], summary="Evaluation results: dev report with curves, robustness study, AI experiment")
    def metrics(request: Request):
        def read(name: str):
            path = config.DOCS_DIR / "evaluation" / name
            return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

        report = read("results_dev.json")
        if report and "error_analysis" in report:      # the example pairs are for the markdown report, not the charts
            report["error_analysis"] = {k: v for k, v in report["error_analysis"].items() if not k.endswith("_examples")}
        model = request.app.state.model
        return {"model": request.app.state.model_info, "model_metrics": model.metrics if model else None,
                "dev_report": report, "robustness": read("robustness.json"), "ai_experiment": read("llm_adjudication.json")}

    app.include_router(auth_routes.router)
    app.include_router(assistant_routes.router)

    if config.FRONTEND_DIST.exists():
        app.mount("/", SPAStaticFiles(directory=config.FRONTEND_DIST, html=True), name="ui")
    return app


app = create_app()
