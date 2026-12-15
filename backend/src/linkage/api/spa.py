"""Serve the built React app, including its deep links.

The UI uses browser routing, so `/app/review` or `/app/entities/42` is a page the *browser* draws, not a file on disk. A plain static
mount answers those with 404 the moment someone reloads the page or follows a shared link. `SPAStaticFiles` answers them with
`index.html` instead, and leaves everything else alone: a missing asset is still a 404 (so a broken script URL is not hidden behind
an HTML page) and a mistyped API path is still a JSON 404.
"""
from __future__ import annotations

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

# first path segments that belong to the API, never to the UI
API_PREFIXES = frozenset({"v1", "docs", "redoc", "openapi.json", "health", "version"})

IMMUTABLE = "public, max-age=31536000, immutable"    # files in assets/ carry a content hash in their name
REVALIDATE = "no-cache"                                # index.html must be re-checked so a new release is picked up


def is_page_request(path: str, method: str) -> bool:
    """True for a GET/HEAD to something that looks like a screen of the app: not an API path, and no file extension."""
    if method not in ("GET", "HEAD"):
        return False
    segments = [s for s in path.replace("\\", "/").split("/") if s not in ("", ".")]   # Starlette passes a normalised OS path
    if segments and segments[0] in API_PREFIXES:
        return False
    return not segments or "." not in segments[-1]


class SPAStaticFiles(StaticFiles):
    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as exc:
            if exc.status_code != 404 or not is_page_request(path, scope["method"]):
                raise
            response = await super().get_response("index.html", scope)
            path = "index.html"
        if response.status_code in (200, 304):
            response.headers["Cache-Control"] = IMMUTABLE if path.replace("\\", "/").startswith("assets/") else REVALIDATE
        return response
