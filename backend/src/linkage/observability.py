"""Request IDs, structured access logs and security headers.

Pure ASGI middleware (not BaseHTTPMiddleware) so server-sent events stream without being buffered.

Privacy rule from the design: logs carry ids, status codes and timings, never record contents. Request bodies and query
strings are not logged, and a user is identified by username only.
"""
from __future__ import annotations

import contextvars
import json
import logging
import os
import re
import sys
import time
import uuid

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
log = logging.getLogger("linkage")
access_log = logging.getLogger("linkage.access")


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {"ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"), "level": record.levelname, "logger": record.name,
               "msg": record.getMessage(), "request_id": request_id_var.get()}
        extra = getattr(record, "fields", None)
        if extra:
            out.update(extra)
        if record.exc_info:
            out["exc"] = self.formatException(record.exc_info)
        return json.dumps(out, default=str)


def configure_logging() -> None:
    """Idempotent. LOG_LEVEL (default INFO); LOG_FORMAT=text for human-readable lines."""
    root = logging.getLogger("linkage")
    if getattr(root, "_configured", False):
        return
    handler = logging.StreamHandler(sys.stderr)
    if os.environ.get("LOG_FORMAT", "json").lower() == "text":
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    else:
        handler.setFormatter(_JsonFormatter())
    root.addHandler(handler)
    root.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    root.propagate = False
    root._configured = True          # type: ignore[attr-defined]


def current_request_id() -> str:
    return request_id_var.get()


SECURITY_HEADERS = {
    b"x-content-type-options": b"nosniff",
    b"x-frame-options": b"DENY",
    b"referrer-policy": b"no-referrer",
    b"permissions-policy": b"camera=(), microphone=(), geolocation=()",
}
# The built UI is static files from the same origin. The interactive API docs load Swagger UI from a CDN, so they are exempt.
_UI_CSP = (b"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
           b"font-src 'self' data:; connect-src 'self' https:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'")
_NO_CSP_PREFIXES = ("/docs", "/redoc", "/openapi.json", "/v1/", "/health", "/version")


class RequestContextMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        incoming = headers.get(b"x-request-id", b"").decode("latin-1")
        rid = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(rid)
        scope.setdefault("state", {})["request_id"] = rid       # the 500 handler runs outside this middleware
        path = scope.get("path", "")
        started = time.perf_counter()
        status = {"code": 500}

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                out = list(message.get("headers") or [])
                names = {k.lower() for k, _ in out}
                out.append((b"x-request-id", rid.encode()))
                for k, v in SECURITY_HEADERS.items():
                    if k not in names:
                        out.append((k, v))
                if scope.get("scheme") == "https" or headers.get(b"x-forwarded-proto") == b"https":
                    out.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
                if not path.startswith(_NO_CSP_PREFIXES) and b"content-security-policy" not in names:
                    out.append((b"content-security-policy", _UI_CSP))
                message = {**message, "headers": out}
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            if path != "/health":                     # the container health check would drown everything else
                access_log.info("request", extra={"fields": {
                    "method": scope.get("method"), "path": path, "status": status["code"],
                    "user": (scope.get("state") or {}).get("user", "-"),
                    "ms": round((time.perf_counter() - started) * 1000, 1)}})
            request_id_var.reset(token)
