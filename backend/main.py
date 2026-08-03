import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

from backend.config import MEDIA_DIR, PUBLIC_BASE_URL
from backend.database import init_db, close_db
from backend.middleware.niche_guard import NicheGuardMiddleware

from backend.routers import (
    dashboard, niche, api_keys, llm, news,
    voice_assistant, automation, image, video, social,
)
from backend.routers import accounts

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)

# Always ALSO log to a rotating file, no matter how the backend was launched.
# The Electron launcher captures stderr into backend-err.log, but a manually
# started dev server (uvicorn --reload from a terminal) would otherwise leave
# no log trail at all — which makes production issues undebuggable.
def _attach_file_log() -> None:
    try:
        from logging.handlers import RotatingFileHandler
        log_dir = Path(os.environ.get("TEMP", ".")) / "PalawanCreator"
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            log_dir / "backend-app.log",
            maxBytes=2_000_000, backupCount=2, encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s — %(message)s"))
        logging.getLogger().addHandler(handler)
    except Exception as exc:  # never let logging setup break startup
        logging.getLogger(__name__).warning("file log setup failed: %s", exc)

_attach_file_log()

_START_TIME = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield
    close_db()  # cleanly close the shared SQLite connection on shutdown


app = FastAPI(title="Palawan Creator", version="1.0.0", lifespan=lifespan)

# ── Security headers ──────────────────────────────────────────────────────────
class _SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-XSS-Protection"] = "0"  # modern browsers use CSP instead
        # Tight CSP: this is a local-only API; no external scripts/frames needed.
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; "
            "script-src 'self'; "
            "connect-src 'self'; "
            "img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'none';"
        )
        return response

app.add_middleware(_SecurityHeadersMiddleware)

# ── CORS ──────────────────────────────────────────────────────────────────────
# Allow localhost (Electron renderer + Vite dev servers) plus the configured
# PUBLIC_BASE_URL when the API is exposed for Instagram media hosting.
#
# Wildcard ("*") is intentionally avoided: if this server is ever exposed via
# ngrok / VPS, any site could call the API cross-origin.
#
# To add custom origins (e.g. a staging domain) set:
#   CORS_EXTRA_ORIGINS=https://staging.example.com,https://other.example.com
_cors_origins: list[str] = [
    "http://localhost:8765",     # FastAPI serving its own frontend
    "http://127.0.0.1:8765",
    "http://localhost:3000",     # React dev server
    "http://127.0.0.1:3000",
    "http://localhost:5173",     # Vite default port
    "http://127.0.0.1:5173",
]
if PUBLIC_BASE_URL:
    _cors_origins.append(PUBLIC_BASE_URL.rstrip("/"))

_extra_origins = os.environ.get("CORS_EXTRA_ORIGINS", "")
if _extra_origins:
    _cors_origins.extend(o.strip() for o in _extra_origins.split(",") if o.strip())

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    allow_credentials=False,   # no cookie/session auth here — keep it explicit
)
app.add_middleware(NicheGuardMiddleware)

# ── Health endpoint ───────────────────────────────────────────────────────────

@app.get("/api/health", tags=["health"])
async def health():
    checks: dict[str, str] = {}

    # 1. Fernet key present in environment (set by config.py from data/fernet.key)
    checks["fernet_key"] = "ok" if os.environ.get("FERNET_KEY") else "missing"

    # 2. SQLite connectivity
    try:
        from backend.database import get_connection
        get_connection().execute("SELECT 1")
        checks["database"] = "ok"
    except Exception as exc:
        checks["database"] = f"error: {exc}"

    # 3. Instagram/Facebook token (informational — not an error if absent on first run)
    try:
        from backend.database import get_connection as _gc
        row = _gc().execute(
            "SELECT provider FROM api_keys WHERE provider IN ('facebook','instagram') LIMIT 1"
        ).fetchone()
        checks["instagram_token"] = "configured" if row else "not_configured"
    except Exception:
        checks["instagram_token"] = "unknown"

    # 4. LLM — at least one keyed provider? (pollinations is always available keyless)
    try:
        from backend.modules.api_keys.vault import get_key
        gem_key = await get_key("gemini") or os.environ.get("GEMINI_API_KEY", "")
        groq_key = await get_key("groq") or os.environ.get("GROQ_API_KEY", "")
        or_key = await get_key("openrouter") or os.environ.get("OPENROUTER_API_KEY", "")
        if gem_key or groq_key or or_key:
            checks["llm_keys"] = "ok"
        else:
            checks["llm_keys"] = "warning: no keyed provider — only pollinations fallback available"
    except Exception:
        checks["llm_keys"] = "unknown"

    degraded = any(
        v.startswith("error:") or v == "missing"
        for v in checks.values()
    )
    status = "degraded" if degraded else "ok"

    return {
        "status":         status,
        "version":        "1.0.0",
        "uptime_seconds": int(time.time() - _START_TIME),
        "checks":         checks,
    }


# ── Media files ───────────────────────────────────────────────────────────────
# MEDIA_DIR comes from config.py which respects PALAWAN_DATA_DIR env var
# (set by launcher.py when running as .exe)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(MEDIA_DIR)), name="media")

# ── API routers ───────────────────────────────────────────────────────────────

app.include_router(dashboard.router)
app.include_router(niche.router)
app.include_router(api_keys.router)
app.include_router(llm.router)
app.include_router(news.router)
app.include_router(voice_assistant.router)
app.include_router(automation.router)
app.include_router(image.router)
app.include_router(video.router)
app.include_router(social.router)
app.include_router(accounts.router)

# ── Serve built React frontend ────────────────────────────────────────────────
# When frozen (.exe): PALAWAN_BUNDLE_DIR/frontend/dist
# When running in dev: project_root/frontend/dist
_bundle = os.environ.get('PALAWAN_BUNDLE_DIR', '')
_static = Path(_bundle) / 'frontend' / 'dist' if _bundle \
          else Path(__file__).parent.parent / 'frontend' / 'dist'

_index_html = _static / 'index.html'


@app.get("/", include_in_schema=False)
async def serve_root():
    if _index_html.exists():
        return FileResponse(str(_index_html), media_type="text/html")
    return JSONResponse({"error": "Frontend not built"}, status_code=503)


if _static.exists():
    app.mount("/", StaticFiles(directory=str(_static), html=True), name="static")
