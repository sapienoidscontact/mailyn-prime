import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.database import init_db
from backend.middleware.niche_guard import NicheGuardMiddleware
from backend.routers import (
    dashboard, niche, api_keys, llm, news,
    voice_assistant, automation, image, video, social,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)

_START_TIME = time.time()


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Palawan Creator", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(NicheGuardMiddleware)

# ── Health endpoint ───────────────────────────────────────────────────────────

@app.get("/api/health", tags=["health"])
async def health():
    return {
        "status":         "ok",
        "version":        "1.0.0",
        "uptime_seconds": int(time.time() - _START_TIME),
    }


# ── Media files (served before static so /media/ resolves correctly) ─────────

_media = Path(__file__).parent.parent / "data" / "media"
if _media.exists():
    app.mount("/media", StaticFiles(directory=str(_media)), name="media")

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

# ── Serve built frontend in production ────────────────────────────────────────

_static = Path(__file__).parent.parent / "frontend" / "dist"
if _static.exists():
    app.mount("/", StaticFiles(directory=str(_static), html=True), name="static")
