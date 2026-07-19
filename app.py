import os
import hashlib
from contextlib import asynccontextmanager
from collections import OrderedDict

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel


# ---------------------------------------------------------------------------
# API Target Configuration
# ---------------------------------------------------------------------------
# You can toggle between Google Cloud and your local API in two ways:
# 1. Edit the USE_LOCAL_API boolean below directly.
# 2. Or set the environment variable USE_LOCAL_API=true before running.
USE_LOCAL_API = os.getenv("USE_LOCAL_API", "false").lower() in ("true", "1", "yes")

CLOUD_API_URL = "https://us-central1-sign-mt.cloudfunctions.net/spoken_text_to_signed_pose"
LOCAL_API_URL = "http://127.0.0.1:8000/spoken_text_to_signed_pose"

POSE_API_URL = LOCAL_API_URL if USE_LOCAL_API else CLOUD_API_URL


# ---------------------------------------------------------------------------
# LRU Cache — in-memory, bounded (mirrors the browser's IndexedDB cache)
# Only used if the browser sends the same request twice before the server
# restarts. Main caching is handled by the browser's IndexedDB.
# ---------------------------------------------------------------------------

class LRUCache:
    def __init__(self, max_size: int = 128):
        from collections import OrderedDict
        self._cache: OrderedDict = OrderedDict()
        self._max_size = max_size

    def get(self, key):
        if key not in self._cache:
            return None
        self._cache.move_to_end(key)
        return self._cache[key]

    def put(self, key, value):
        if key in self._cache:
            self._cache.move_to_end(key)
        self._cache[key] = value
        if len(self._cache) > self._max_size:
            self._cache.popitem(last=False)

    def __contains__(self, key):
        return key in self._cache


# ---------------------------------------------------------------------------
# Global HTTP client — lifecycle managed via lifespan
# ---------------------------------------------------------------------------

http_client = httpx.AsyncClient()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await http_client.aclose()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(lifespan=lifespan)

os.makedirs("static", exist_ok=True)

# Serve pose-viewer JS and any other static assets
app.mount("/static", StaticFiles(directory="static"), name="static")

# Cache HTML at startup — zero disk I/O per request
with open("static/index.html", "r") as f:
    INDEX_HTML = f.read()
with open("static/output.html", "r") as f:
    OUTPUT_HTML = f.read()

# Server-side LRU cache — avoids redundant Cloud Function calls within a
# single server session. The browser's IndexedDB is the primary cache.
POSE_CACHE = LRUCache(max_size=128)


class TranslateRequest(BaseModel):
    text: str
    spoken: str = "en"
    signed: str = "ase"


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

ASL_FALLBACK = "ase"

import logging
_log = logging.getLogger(__name__)


async def _fetch_pose(text: str, spoken: str, signed: str) -> bytes | None:
    """Fetch a .pose binary from the configured API endpoint, using the server LRU cache.
    Returns None if the API reports the sign is unavailable (non-200).
    """
    cache_key = (text, spoken, signed)
    if cache_key in POSE_CACHE:
        return POSE_CACHE.get(cache_key)

    url = POSE_API_URL
    params = {"text": text, "spoken": spoken, "signed": signed}
    
    _log.info(
        "Fetching pose from %s for text=%r (signed=%s)",
        "Local API" if USE_LOCAL_API else "Cloud Function", text, signed
    )
    response = await http_client.get(url, params=params, timeout=15.0)

    if response.status_code != 200:
        # Don't raise yet — caller will decide whether to fall back
        _log.warning(
            "API endpoint returned %s for signed=%s (text=%r)",
            response.status_code, signed, text,
        )
        return None

    pose_data = response.content
    POSE_CACHE.put(cache_key, pose_data)
    return pose_data


@app.post("/api/translate")
async def translate(req: TranslateRequest):
    """
    Thin proxy to the Cloud Function.
    - Returns raw binary (.pose) so the browser can cache it in IndexedDB.
    - Server-to-server call avoids any browser Origin/Referer restrictions.
    - LRU cache prevents duplicate network calls within a server session.
    - Falls back to ASL (ase) when the requested sign language has no pose data.
    """
    pose_data = await _fetch_pose(req.text, req.spoken, req.signed)

    # Cloud Function returned non-200 → sign not available in requested language.
    # Fall back to ASL so the user sees an animation instead of an error.
    if pose_data is None and req.signed != ASL_FALLBACK:
        _log.info(
            "No pose for signed=%s, falling back to signed=%s (text=%r)",
            req.signed, ASL_FALLBACK, req.text,
        )
        pose_data = await _fetch_pose(req.text, req.spoken, ASL_FALLBACK)

    if pose_data is None:
        raise HTTPException(
            status_code=502,
            detail="Sign not available in the requested language or ASL fallback.",
        )

    # Return raw binary — browser caches it in IndexedDB, no disk I/O here
    return Response(content=pose_data, media_type="application/octet-stream")


@app.get("/")
def get_input_page():
    return HTMLResponse(content=INDEX_HTML)


@app.get("/output")
def get_output_page():
    return HTMLResponse(content=OUTPUT_HTML)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=8001,
        reload=True,
        reload_includes=["*.html", "*.py"],
    )
