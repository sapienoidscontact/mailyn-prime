from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.modules.video.stock import search_clips, get_clip_for_pillar
from backend.modules.video.assembler import assemble
from backend.config import PILLARS, MEDIA_DIR

router = APIRouter(prefix="/api/video", tags=["video"])

_AUDIO_DIR = MEDIA_DIR / "audio"


class AssembleRequest(BaseModel):
    task_id: int
    pillar: str
    timestamps: list[dict] | None = None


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


@router.get("/download/{filename}")
async def download_video(filename: str):
    path = MEDIA_DIR / "videos" / filename
    if not path.exists() or not filename.endswith(".mp4"):
        raise HTTPException(status_code=404, detail="Video not found")
    return FileResponse(str(path), media_type="video/mp4", filename=filename)
