"""Accounts, password hashing, signed access tokens and role checks.

Design choices (documented in docs/security.md):
  * Passwords are hashed with scrypt from the standard library (no extra dependency), with a random salt per user.
  * An access token is a short-lived HS256 JWT signed with JWT_SECRET. There is no refresh token: when it expires the user
    signs in again. Tokens carry the username and role, and the database is checked on every request, so a deactivated
    account stops working at once.
  * Login failures are counted per account; five in a row lock the account for 15 minutes. A request for an unknown user
    does the same amount of hashing work, so response time does not reveal which usernames exist.
  * AUTH_REQUIRED=true (or API_TOKEN set) turns enforcement on. With neither, the API is open, which is right for a laptop
    demo and is stated in the limitations.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import time
from dataclasses import dataclass

import jwt
import psycopg
from fastapi import Depends, HTTPException, Request

from . import config

ROLES = ("viewer", "reviewer", "admin")
_RANK = {r: i for i, r in enumerate(ROLES)}
MAX_FAILED = 5
LOCK_SECONDS = 15 * 60
_N, _R, _P = 2 ** 14, 8, 1
_DUMMY_HASH = None


@dataclass(frozen=True)
class Principal:
    username: str
    role: str
    display_name: str | None = None
    via: str = "token"        # token | api_key | anonymous

    def can(self, role: str) -> bool:
        return _RANK[self.role] >= _RANK[role]


ANONYMOUS = Principal("anonymous", "admin", None, "anonymous")   # only returned when enforcement is off


# ---- passwords ------------------------------------------------------------------------------------------------------
def hash_password(password: str) -> str:
    if len(password) < 10:
        raise ValueError("password must be at least 10 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=_N, r=_R, p=_P, dklen=32)
    return f"scrypt${_N}${_R}${_P}${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest)
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=int(n), r=int(r), p=int(p), dklen=len(expected))
        return hmac.compare_digest(got, expected)
    except (ValueError, TypeError):
        return False


def _dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password(secrets.token_urlsafe(16))
    return _DUMMY_HASH


# ---- settings -------------------------------------------------------------------------------------------------------
def auth_required() -> bool:
    return os.environ.get("AUTH_REQUIRED", "").strip().lower() in ("1", "true", "yes")


def jwt_secret() -> str | None:
    s = os.environ.get("JWT_SECRET")
    return s if s and len(s) >= 32 else None


def token_ttl_seconds() -> int:
    return int(os.environ.get("JWT_TTL_MINUTES", "480")) * 60


def login_enabled() -> bool:
    return jwt_secret() is not None


def check_configuration() -> None:
    """Called at start-up: refuse to run with enforcement on and no way to sign in or no usable secret."""
    if auth_required() and not jwt_secret() and not config.api_token():
        raise RuntimeError("AUTH_REQUIRED is set but JWT_SECRET (at least 32 characters) is not, and there is no API_TOKEN")


# ---- tokens ---------------------------------------------------------------------------------------------------------
def issue_token(user: Principal) -> tuple[str, int]:
    secret = jwt_secret()
    if not secret:
        raise HTTPException(503, "sign-in is not configured on this server (JWT_SECRET)")
    now = int(time.time())
    ttl = token_ttl_seconds()
    token = jwt.encode({"sub": user.username, "role": user.role, "iat": now, "exp": now + ttl, "iss": "linkage"}, secret, algorithm="HS256")
    return token, ttl


def read_token(token: str) -> dict | None:
    secret = jwt_secret()
    if not secret:
        return None
    try:
        return jwt.decode(token, secret, algorithms=["HS256"], issuer="linkage", options={"require": ["exp", "sub", "iss"]})
    except jwt.PyJWTError:
        return None


# ---- users (database) -----------------------------------------------------------------------------------------------
def create_user(conn: psycopg.Connection, username: str, password: str, role: str, display_name: str | None = None) -> int:
    if role not in ROLES:
        raise ValueError(f"role must be one of {', '.join(ROLES)}")
    return conn.execute(
        "INSERT INTO app_user (username, password_hash, role, display_name) VALUES (%s, %s, %s, %s) RETURNING user_id",
        (username, hash_password(password), role, display_name)).fetchone()[0]


def set_password(conn: psycopg.Connection, username: str, password: str) -> bool:
    cur = conn.execute("UPDATE app_user SET password_hash = %s, failed_attempts = 0, locked_until = NULL "
                       "WHERE lower(username) = lower(%s)", (hash_password(password), username))
    return cur.rowcount == 1


def authenticate(conn: psycopg.Connection, username: str, password: str) -> Principal | None:
    """The user if the credentials are right, else None. Records failures and enforces the lock."""
    row = conn.execute("SELECT user_id, username, password_hash, role, display_name, active, failed_attempts, "
                       "(locked_until IS NOT NULL AND locked_until > now()) FROM app_user WHERE lower(username) = lower(%s)",
                       (username,)).fetchone()
    if row is None:
        verify_password(password, _dummy_hash())          # same work as a real check
        return None
    uid, name, stored, role, display, active, failed, locked = row
    ok = verify_password(password, stored)
    if locked or not active:
        return None
    if not ok:
        conn.execute("UPDATE app_user SET failed_attempts = failed_attempts + 1, "
                     "locked_until = CASE WHEN failed_attempts + 1 >= %s THEN now() + make_interval(secs => %s) ELSE locked_until END "
                     "WHERE user_id = %s", (MAX_FAILED, LOCK_SECONDS, uid))
        return None
    conn.execute("UPDATE app_user SET failed_attempts = 0, locked_until = NULL, last_login_at = now() WHERE user_id = %s", (uid,))
    return Principal(name, role, display)


def lookup_active(conn: psycopg.Connection, username: str) -> Principal | None:
    row = conn.execute("SELECT username, role, display_name FROM app_user WHERE lower(username) = lower(%s) AND active",
                       (username,)).fetchone()
    return Principal(*row) if row else None


# ---- FastAPI dependencies -------------------------------------------------------------------------------------------
def _bearer(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    return auth[7:] if auth.lower().startswith("bearer ") else ""


def enforcement_on() -> bool:
    return auth_required() or bool(config.api_token())


def current_user(request: Request) -> Principal:
    """Who is calling. Anonymous (full rights) when enforcement is off; 401 when it is on and no valid credential came."""
    cached = getattr(request.state, "principal", None)
    if cached is not None:
        return cached
    if not enforcement_on():
        request.state.principal = ANONYMOUS
        return ANONYMOUS
    deny = HTTPException(401, "sign in to continue", headers={"WWW-Authenticate": "Bearer"})
    api_token = config.api_token()
    key = request.headers.get("x-api-key") or ""
    bearer = _bearer(request)
    if api_token:
        for sent in (key, bearer):
            if sent and hmac.compare_digest(sent.encode(), api_token.encode()):
                p = Principal("api-key", "reviewer", "Service token", "api_key")
                request.state.principal, request.state.user = p, p.username
                return p
    claims = read_token(bearer) if bearer else None
    if not claims:
        raise deny
    pool = request.app.state.pool
    with pool.connection() as conn:
        p = lookup_active(conn, claims["sub"])
    if p is None:
        raise deny
    request.state.principal, request.state.user = p, p.username
    return p


def require_role(role: str):
    def dependency(user: Principal = Depends(current_user)) -> Principal:
        if not user.can(role):
            raise HTTPException(403, f"this action needs the {role} role")
        return user
    return dependency
