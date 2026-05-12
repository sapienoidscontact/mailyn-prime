import json
import uuid

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from backend.modules.video.stock import search_clips, get_clip_for_pillar
from backend.modules.video.assembler import assemble
from backend.modules.video.scene_builder import build_video
from backend.modules.video.studio_pipeline import (
    suggest_topics, generate_studio_script, run_pipeline,
)
from backend.config import PILLARS, MEDIA_DIR

router = APIRouter(prefix="/api/video", tags=["video"])

_AUDIO_DIR = MEDIA_DIR / "audio"

# ── Studio job store (single-user, in-memory) ─────────────────────────────────
_pending: dict[str, dict] = {}


# ── Studio models ─────────────────────────────────────────────────────────────

class TopicsRequest(BaseModel):
    pillar: str
    count: int = 5


class ScriptRequest(BaseModel):
    pillar: str
    topic: str


class StudioStartRequest(BaseModel):
    pillar: str
    topic: str
    scenes: list[dict]          # [{idx, text, keywords}]
    caption: str
    hashtags: list[str]


# ── Studio endpoints ──────────────────────────────────────────────────────────

@router.post("/studio/topics")
async def api_studio_topics(req: TopicsRequest):
    """Suggest trending topic ideas for the given pillar."""
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    topics = await suggest_topics(req.pillar, count=req.count)
    return {"topics": topics}


@router.post("/studio/script")
async def api_studio_script(req: ScriptRequest):
    """Generate a 6-scene script + caption + hashtags for the given pillar/topic."""
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    data = await generate_studio_script(req.pillar, req.topic)
    return data


@router.post("/studio/start")
async def api_studio_start(req: StudioStartRequest):
    """Register a studio job and return a job_id for SSE streaming."""
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    job_id = uuid.uuid4().hex[:8]
    _pending[job_id] = {
        "pillar":   req.pillar,
        "topic":    req.topic,
        "scenes":   req.scenes,
        "caption":  req.caption,
        "hashtags": req.hashtags,
    }
    return {"job_id": job_id}


@router.get("/studio/stream/{job_id}")
async def api_studio_stream(job_id: str):
    """SSE stream for live video generation progress."""
    params = _pending.pop(job_id, None)
    if not params:
        raise HTTPException(status_code=404, detail="Job not found or already started")

    async def _generate():
        async for event in run_pipeline(
            pillar=params["pillar"],
            topic=params["topic"],
            scenes=params["scenes"],
            caption=params["caption"],
            hashtags=params["hashtags"],
            job_id=job_id,
        ):
            yield f"data: {json.dumps(event)}\n\n"

    return StreamingResponse(
        _generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class AssembleRequest(BaseModel):
    task_id: int
    pillar: str
    timestamps: list[dict] | None = None


class GenerateRequest(BaseModel):
    pillar: str
    topic: str | None = None


@router.get("/search-clips")
async def api_search_clips(query: str = Query(...), limit: int = Query(default=3, le=10)):
    """Search Pexels for stock video clips."""
    from backend.modules.video.stock import search_clips as _search
    import httpx

    # Inline pillar-less search using the query directly
    from backend.modules.api_keys.vault import get_key
    api_key = await get_key("pexels")
    if not api_key:
        raise HTTPException(status_code=503, detail="Pexels API key not configured")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                "https://api.pexels.com/videos/search",
                params={"query": query, "per_page": limit, "orientation": "portrait"},
                headers={"Authorization": api_key},
            )
            resp.raise_for_status()
            data = resp.json()
            clips = []
            for v in data.get("videos", []):
                files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4"]
                if files:
                    clips.append({
                        "id":     v["id"],
                        "url":    files[0]["link"],
                        "width":  files[0].get("width"),
                        "height": files[0].get("height"),
                    })
            return {"clips": clips, "count": len(clips)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/assemble")
async def api_assemble(req: AssembleRequest):
    """Assemble a portrait MP4 from the audio file for a given task_id."""
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")

    audio_path = _AUDIO_DIR / f"{req.task_id}.mp3"
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail=f"Audio not found for task {req.task_id}")

    try:
        # Try to get a Pexels clip; fall back gracefully
        clip_path = await get_clip_for_pillar(req.pillar)

        out = await assemble(
            clip_path=clip_path,
            audio_path=audio_path,
            output_name=str(req.task_id),
            timestamps=req.timestamps,
        )
        return {
            "video_path": str(out),
            "filename":   out.name,
            "size_bytes": out.stat().st_size,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/generate")
async def generate_video(req: GenerateRequest):
    """
    Full standalone video generation pipeline — no prior pipeline run needed.
    LLM script → AI images → TTS audio → FFmpeg scenes → concat → subtitles → MP4
    Takes ~2–5 minutes on CPU. Returns downloadable filename.
    """
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    try:
        out = await build_video(pillar=req.pillar, topic=req.topic)
        return {
            "filename":   out.name,
            "video_path": str(out),
            "size_bytes": out.stat().st_size,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/list")
async def list_videos():
    """List all generated videos."""
    vdir = MEDIA_DIR / "videos"
    vdir.mkdir(parents=True, exist_ok=True)
    files = sorted(vdir.glob("*.mp4"), key=lambda f: f.stat().st_mtime, reverse=True)
    return {
        "videos": [
            {"filename": f.name, "size_bytes": f.stat().st_size,
             "created": f.stat().st_mtime}
            for f in files[:50]
        ]
    }


@router.get("/download/{filename}")
async def download_video(filename: str):
    path = MEDIA_DIR / "videos" / filename
    if not path.exists() or not filename.endswith(".mp4"):
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(str(path), media_type="video/mp4", filename=filename)
