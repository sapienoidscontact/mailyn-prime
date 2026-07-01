"""
Public media hosting so Instagram Graph API can fetch our files.

Priority for every upload:
  1. PUBLIC_BASE_URL env var (self-hosted, fastest — set this in production)
  2. catbox.moe anonymous upload (free, no key, permanent, supports image + video)

catbox.moe limits: 200 MB per file, no rate limit documented.
A 60-second 1080×1920 H.264 Reel at CRF 23 is typically 15-50 MB — well within limits.
"""
import asyncio
import logging
import mimetypes
import os
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

_CATBOX_URL = "https://catbox.moe/user/api.php"
_CATBOX_TIMEOUT = 120   # seconds — large video uploads can take a while
_CATBOX_MAX_RETRIES = 3
_CATBOX_RETRY_BASE_S = 5  # first retry delay; doubles each attempt


def _self_hosted_url(path: Path) -> str | None:
    """Return a PUBLIC_BASE_URL-based URL if the env var is set, else None."""
    base = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
    if not base:
        return None
    from backend.config import MEDIA_DIR
    try:
        rel = path.relative_to(MEDIA_DIR)
        url = f"{base}/media/{rel.as_posix()}"
        logger.info("media_host: using PUBLIC_BASE_URL → %s", url)
        return url
    except ValueError:
        return None


async def _catbox_upload(path: Path, mime: str) -> str:
    """Upload any file to catbox.moe and return the public URL.

    Retries up to _CATBOX_MAX_RETRIES times with exponential backoff on
    transient failures (network errors, 5xx responses).
    """
    logger.info("media_host: uploading %s (%s) to catbox.moe", path.name, mime)
    last_exc: Exception | None = None
    for attempt in range(1, _CATBOX_MAX_RETRIES + 1):
        try:
            async with httpx.AsyncClient(timeout=_CATBOX_TIMEOUT) as client:
                with open(path, "rb") as f:
                    resp = await client.post(
                        _CATBOX_URL,
                        data={"reqtype": "fileupload"},
                        files={"fileToUpload": (path.name, f, mime)},
                    )
                resp.raise_for_status()
                url = resp.text.strip()
            if not url.startswith("http"):
                raise RuntimeError(f"Unexpected catbox.moe response: {url!r}")
            logger.info("media_host: catbox URL → %s (attempt %d)", url, attempt)
            return url
        except Exception as exc:
            last_exc = exc
            if attempt < _CATBOX_MAX_RETRIES:
                delay = _CATBOX_RETRY_BASE_S * (2 ** (attempt - 1))
                logger.warning(
                    "media_host: catbox.moe attempt %d/%d failed (%s), retrying in %ds",
                    attempt, _CATBOX_MAX_RETRIES, exc, delay,
                )
                await asyncio.sleep(delay)
            else:
                logger.error(
                    "media_host: catbox.moe failed after %d attempts: %s",
                    _CATBOX_MAX_RETRIES, exc,
                )
    raise RuntimeError(f"catbox.moe upload failed after {_CATBOX_MAX_RETRIES} attempts: {last_exc}")


async def upload_for_instagram(path: Path, mime: str | None = None) -> str:
    """
    Return a publicly accessible URL for any media file (image or video).

    Args:
        path: Local file path.
        mime: MIME type override. Auto-detected from extension if omitted.
              Use 'image/jpeg' for images, 'video/mp4' for Reels.

    Raises:
        RuntimeError if all hosting options fail.
    """
    if not path.exists():
        raise RuntimeError(f"media_host: file not found: {path}")

    if mime is None:
        mime, _ = mimetypes.guess_type(str(path))
        mime = mime or "application/octet-stream"

    # Option 1 — self-hosted
    url = _self_hosted_url(path)
    if url:
        return url

    # Option 2 — catbox.moe
    try:
        return await _catbox_upload(path, mime)
    except Exception as exc:
        raise RuntimeError(
            f"media_host: all upload options failed for {path.name}: {exc}"
        ) from exc


# ── Convenience wrappers (keep old callers working) ───────────────────────────

async def upload_image_for_instagram(image_path: Path) -> str:
    """Upload an image (JPEG) and return a public URL."""
    return await upload_for_instagram(image_path, mime="image/jpeg")


async def upload_video_for_instagram(video_path: Path) -> str:
    """
    Upload a video (MP4) and return a public URL suitable for Instagram Reels.
    Uses catbox.moe when PUBLIC_BASE_URL is not set.
    Supports files up to ~200 MB (catbox.moe anonymous limit).
    """
    size_mb = video_path.stat().st_size / 1_048_576 if video_path.exists() else 0
    logger.info("media_host: preparing video upload %.1f MB", size_mb)
    if size_mb > 190:
        logger.warning(
            "media_host: video is %.1f MB — approaching catbox.moe 200 MB limit", size_mb
        )
    return await upload_for_instagram(video_path, mime="video/mp4")
