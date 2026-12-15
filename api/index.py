"""Vercel entry point: the FastAPI service (`linkage.api.app`) as one serverless function.

The static front end is served by Vercel itself (see vercel.json); every API route is rewritten to this function. The database is a
hosted PostgreSQL (DATABASE_URL). Nothing here changes the application: it is the same `app` that `python -m linkage serve` runs.
"""
import ctypes
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend" / "src"))

# LightGBM needs the OpenMP runtime, which Vercel's Python image does not ship. A copy (Debian 12, gcc 12, GPL with the runtime
# exception) sits beside this file; loading it first lets LightGBM's own load find it by its soname.
_gomp = HERE / "libgomp.so.1"
if _gomp.exists():
    ctypes.CDLL(str(_gomp), mode=ctypes.RTLD_GLOBAL)

from linkage.api.app import app  # noqa: E402,F401  (Vercel looks for a module-level ASGI `app`)
