"""Vercel entry point: the same FastAPI app the Docker image runs, served as a serverless function."""
import ctypes
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend" / "src"))

# LightGBM needs the OpenMP runtime, which the serverless image does not ship: load the copy bundled in lib/ first.
_gomp = ROOT / "lib" / "libgomp.so.1"
if _gomp.exists():
    ctypes.CDLL(str(_gomp), mode=ctypes.RTLD_GLOBAL)

from linkage.api.app import app  # noqa: E402,F401
