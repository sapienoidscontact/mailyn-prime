import logging
from pathlib import Path

import httpx

from backend.config import MEDIA_DIR
from backend.modules.api_keys.vault import get_key

logger = logging.getLogger(__name__)

_CLIPS_DIR = MEDIA_DIR / "clips"
_PEXELS_BASE = "https://api.pexels.com/videos"

PILLAR_QUERIES = {
    "BALITA_NGAYON":     "Philippines news community",
    "JOB_ALERT":         "job interview office professionals",
    "OFW_PAMILYA":       "airport family reunion emotional",
    "LUTONG_PALAWAN":    "cooking food tropical",
    "HIWAGA_KALIKASAN":  "cave nature mysterious forest",
    "KALIKASAN_PALAWAN": "tropical beach island ocean",
    "GOV_SCHEMES":       "government office community help",
}


def _pick_file(video: dict) -> dict | None:
    """Pick the lowest-quality MP4 file from a Pexels video object."""
    files = [
        f for f in video.get("video_files", [])
        if f.get("file_type") == "video/mp4"
    ]
    if not files:
        return None
    # prefer sd, then hd — smallest download
    for quality in ("sd", "hd"):
        for f in files:
            if f.get("quality") == quality:
                return f
    return files[0]


async def search_clips(pillar: str, per_page: int = 3) -> list[dict]:
    """Search Pexels for stock clips matching the pillar topic."""
    api_key = await get_key("pexels")
    if not api_key:
        logger.warning("pexels key not configured, skipping clip search")
        return []

    query = PILLAR_QUERIES.get(pillar, "Philippines nature")
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{_PEXELS_BASE}/search",
                params={"query": query, "per_page": per_page, "orientation": "portrait"},
                headers={"Authorization": api_key},
            )
            resp.raise_for_status()
            data = resp.json()
            return data.get("videos", [])
    except Exception as exc:
        logger.error("pexels search failed: %s", exc)
        return []


async def download_clip(video: dict) -> Path | None:
    """Download a Pexels video file to local clips dir. Returns path or None."""
    _CLIPS_DIR.mkdir(parents=True, exist_ok=True)

    chosen = _pick_file(video)
    if not chosen:
        return None

    video_id = video.get("id", "unknown")
    out_path = _CLIPS_DIR / f"pexels_{video_id}.mp4"

    if out_path.exists() and out_path.stat().st_size > 0:
        return out_path

    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
            async with client.stream("GET", chosen["link"]) as resp:
                resp.raise_for_status()
                with out_path.open("wb") as f:
                    async for chunk in resp.aiter_bytes(chunk_size=1024 * 64):
                        f.write(chunk)
        logger.info("clip downloaded %s (%d bytes)", out_path.name, out_path.stat().st_size)
        return out_path
    except Exception as exc:
        logger.error("clip download failed video_id=%s: %s", video_id, exc)
        if out_path.exists():
            out_path.unlink()
        return None


async def get_clip_for_pillar(pillar: str) -> Path | None:
    """Search and download one clip for the given pillar. Returns local path or None."""
    videos = await search_clips(pillar, per_page=3)
    for video in videos:
        clip = await download_clip(video)
        if clip:
            return clip
    return None
