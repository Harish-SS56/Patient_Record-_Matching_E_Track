"""FastAPI dependencies shared by the route modules."""
from __future__ import annotations

from fastapi import HTTPException, Request

from .. import db
from ..model import PairModel


def get_conn(request: Request):
    # autocommit: every write path opens its own explicit conn.transaction()
    with db.connect(request.app.state.database_url, autocommit=True) as conn:
        yield conn


def need_model(request: Request) -> PairModel:
    if request.app.state.model is None:
        raise HTTPException(503, "no active model: run `python -m linkage train` and restart")
    return request.app.state.model
