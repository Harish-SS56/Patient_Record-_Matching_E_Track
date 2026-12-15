"""Sign-in routes. Everything else under /v1 is guarded by `guard` (see app.py)."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from .. import auth, config
from ..observability import log
from .deps import get_conn

router = APIRouter(tags=["auth"])

OPEN_PATHS = {"/v1/auth/login", "/v1/auth/config"}
_attempts: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()
IP_LIMIT, IP_WINDOW = 20, 300           # sign-in attempts per address per five minutes


def _throttle(request: Request) -> None:
    ip = (request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "?"))
    now = time.monotonic()
    with _lock:
        q = _attempts[ip]
        while q and now - q[0] > IP_WINDOW:
            q.popleft()
        if len(q) >= IP_LIMIT:
            raise HTTPException(429, "too many sign-in attempts; wait a few minutes", headers={"Retry-After": str(IP_WINDOW)})
        q.append(now)


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    username: str
    role: str
    display_name: str | None = None


class LoginOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class AuthConfig(BaseModel):
    login_required: bool = Field(description="The API refuses calls without a credential")
    login_enabled: bool = Field(description="The server can issue sign-in tokens (JWT_SECRET is set)")
    api_key_accepted: bool = Field(description="A shared access token (API_TOKEN) is also accepted")


@router.get("/v1/auth/config", response_model=AuthConfig, summary="Does this server require sign-in?")
def auth_config() -> AuthConfig:
    return AuthConfig(login_required=auth.enforcement_on(), login_enabled=auth.login_enabled(), api_key_accepted=bool(config.api_token()))


@router.post("/v1/auth/login", response_model=LoginOut, summary="Exchange a username and password for an access token")
def login(body: LoginIn, request: Request, conn: "psycopg.Connection" = Depends(get_conn)) -> LoginOut:
    _throttle(request)
    if not auth.login_enabled():
        raise HTTPException(503, "sign-in is not configured on this server")
    user = auth.authenticate(conn, body.username, body.password)
    if user is None:
        log.info("sign-in refused", extra={"fields": {"username": body.username[:64]}})
        raise HTTPException(401, "wrong username or password, or the account is locked", headers={"WWW-Authenticate": "Bearer"})
    token, ttl = auth.issue_token(user)
    log.info("sign-in", extra={"fields": {"username": user.username, "role": user.role}})
    return LoginOut(access_token=token, expires_in=ttl, user=UserOut(username=user.username, role=user.role, display_name=user.display_name))


@router.get("/v1/auth/me", response_model=UserOut, summary="The signed-in user")
def me(user: auth.Principal = Depends(auth.current_user)) -> UserOut:
    return UserOut(username=user.username, role=user.role, display_name=user.display_name)
