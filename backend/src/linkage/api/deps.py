"""FastAPI dependencies shared by the route modules."""
from __future__ import annotations

from fastapi import HTTPException, Request

from .. import auth
from ..model import PairModel


def get_conn(request: Request):
    """One pooled connection per request. Autocommit: every write path opens its own explicit conn.transaction()."""
    pool = request.app.state.pool
    if pool is None:
        raise HTTPException(503, "database unavailable")
    with pool.connection() as conn:
        yield conn


def need_model(request: Request) -> PairModel:
    if request.app.state.model is None:
        raise HTTPException(503, "no active model: run `python -m linkage train` and restart")
    return request.app.state.model


OPEN_PREFIXES = ("/v1/auth/login", "/v1/auth/config")


def guard(request: Request) -> None:
    """App-wide dependency: every /v1 route needs a valid credential when enforcement is on (sign-in itself is exempt).
    /health, /version, /docs and the UI files are never under /v1, so probes and the sign-in page still load."""
    path = request.url.path
    if path.startswith("/v1/") and not path.startswith(OPEN_PREFIXES):
        auth.current_user(request)
