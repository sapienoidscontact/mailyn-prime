"""
Full automation pipeline — four run modes:

  SCHEDULED RUN:
    select_pillar → news topic → script → fact_check → caption
    → TTS+timestamps → Pexels clip → FFmpeg video → Instagram post

  JOB ALERT RUN:
    job listing → format_job → script → fact_check → caption
    → image → Instagram image post (no video for job alerts)

  POST NOW:
    Same as SCHEDULED RUN but with optional pillar/topic override.
    If pillar is JOB_ALERT → triggers JOB ALERT RUN.

  (VOICE COMMAND dispatch happens in dispatcher.py, which calls run() here.)
"""
import json
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from backend.config import MEDIA_DIR
from backend.database import get_connection
from backend.modules.automation.scheduler import select_pillar
from backend.modules.content.caption_gen import generate_caption, get_recent_hashtags
from backend.modules.content.fact_checker import fact_check
from backend.modules.content.job_formatter import format_job_listing
from backend.modules.content.script_writer import generate_script
from backend.modules.image.generator import generate_image
from backend.modules.news.aggregator import fetch_all
from backend.modules.news.scorer import score_articles
from backend.modules.social.instagram import post_image, post_reel, verify_token
from backend.modules.video.assembler import assemble
from backend.modules.video.stock import get_clip_for_pillar
from backend.modules.voice_assistant.responder import text_to_audio_with_timestamps

logger = logging.getLogger(__name__)
PHT = ZoneInfo("Asia/Manila")

_AUDIO_DIR = MEDIA_DIR / "audio"
_IMAGE_DIR = MEDIA_DIR / "images"


# ── DB helpers ────────────────────────────────────────────────────────────────

def _create_task(pillar: str, topic: str) -> int:
    conn = get_connection()
    cur  = conn.execute(
        "INSERT INTO tasks (pillar, topic, status) VALUES (?, ?, 'running')",
        (pillar, topic),
    )
    task_id = cur.lastrowid
    conn.commit()
    conn.close()
    return task_id


def _update_task(task_id: int, status: str, result: dict) -> None:
    conn = get_connection()
    conn.execute(
        "UPDATE tasks SET status=?, result_json=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
        (status, json.dumps(result), task_id),
    )
    conn.commit()
    conn.close()


def _create_post_log(task_id: int, pillar: str, status: str, error: str | None = None) -> None:
    now = datetime.now(PHT).isoformat()
    conn = get_connection()
    conn.execute(
        """INSERT INTO post_log (task_id, pillar, platform, status, scheduled_at, posted_at, error_message)
           VALUES (?, ?, 'instagram', ?, ?, ?, ?)""",
        (task_id, pillar, status, now, now if status == "posted" else None, error),
    )
    conn.commit()
    conn.close()


# ── Topic picker from news ────────────────────────────────────────────────────

async def _pick_topic(preferred_pillar: str) -> str:
    try:
        articles = await fetch_all()
        if articles:
            scored = await score_articles(articles)
            for art in scored.get("scored_articles", []):
                if art.get("blocked"):
                    continue
                if art.get("pillar_fit") == preferred_pillar or not preferred_pillar:
                    return art.get("title", "trending Palawan news")
    except Exception as exc:
        logger.warning("topic pick failed: %s", exc)
    return "pinakabagong balita sa Palawan"


# ── Instagram URL builder ─────────────────────────────────────────────────────

def _public_url(path: Path) -> str | None:
    """Build a publicly accessible URL if PUBLIC_BASE_URL is configured."""
    import os
    base = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")
    if not base:
        return None
    # path is inside MEDIA_DIR — derive relative portion
    try:
        rel = path.relative_to(MEDIA_DIR)
        return f"{base}/media/{rel.as_posix()}"
    except ValueError:
        return None


# ── Content generation (shared by both run modes) ─────────────────────────────

async def _generate_content(pillar: str, topic: str, raw_script: str | None = None) -> dict:
    """Run script → fact_check → caption. Returns dict with all three results."""
    script_result = await generate_script(pillar=pillar, topic=topic)
    if script_result.get("retry_exhausted") or not script_result.get("script"):
        raise RuntimeError(f"script_writer failed: {script_result.get('issues', 'unknown')}")

    fc_result = await fact_check(script=script_result["script"], pillar=pillar)
    if fc_result.get("verdict") == "REJECT":
        raise ValueError(f"fact_check REJECT: {fc_result.get('issues_found')}")

    verified_script = fc_result.get("verified_script", script_result["script"])
    cap_result = await generate_caption(
        pillar=pillar,
        verified_script=verified_script,
        topic=topic,
        recent_hashtags=get_recent_hashtags(),
    )
    if cap_result.get("retry_exhausted"):
        raise RuntimeError("caption_gen failed after retries")

    return {
        "script":          script_result,
        "fact_check":      fc_result,
        "caption":         cap_result,
        "verified_script": verified_script,
    }


# ── SCHEDULED RUN ─────────────────────────────────────────────────────────────

async def _run_scheduled(pillar: str, topic: str, task_id: int) -> dict:
    """
    Script → fact-check → caption → TTS → Pexels clip → FFmpeg video → Instagram Reel.
    Falls back gracefully at each media step.
    """
    _AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    # ── content passes ────────────────────────────────────────────────────────
    content = await _generate_content(pillar, topic)

    # ── TTS + timestamps ──────────────────────────────────────────────────────
    audio_bytes, timestamps = await text_to_audio_with_timestamps(content["verified_script"])
    if not audio_bytes:
        raise RuntimeError("TTS returned empty audio")

    audio_path = _AUDIO_DIR / f"{task_id}.mp3"
    audio_path.write_bytes(audio_bytes)

    # ── Pexels clip (optional) ────────────────────────────────────────────────
    clip_path: Path | None = None
    try:
        clip_path = await get_clip_for_pillar(pillar)
    except Exception as exc:
        logger.warning("clip fetch failed, continuing without: %s", exc)

    # ── Background image (fallback / always generated) ────────────────────────
    image_path: Path | None = None
    try:
        image_path = await generate_image(pillar=pillar)
    except Exception as exc:
        logger.warning("image generation failed: %s", exc)

    # ── FFmpeg assembly ───────────────────────────────────────────────────────
    video_path: Path | None = None
    try:
        video_path = await assemble(
            clip_path=clip_path,
            audio_path=audio_path,
            output_name=str(task_id),
            timestamps=timestamps,
            image_path=image_path,
        )
    except Exception as exc:
        logger.error("video assembly failed for task %s: %s", task_id, exc)

    # ── Instagram post ────────────────────────────────────────────────────────
    caption_text = content["caption"].get("caption", "")
    post_result: dict = {}

    if video_path and video_path.exists():
        video_url = _public_url(video_path)
        if video_url:
            post_result = await post_reel(video_url=video_url, caption=caption_text)
        else:
            post_result = {"manual_post_required": True,
                           "local_path": str(video_path),
                           "reason": "PUBLIC_BASE_URL not set — post manually"}
    elif image_path and image_path.exists():
        image_url = _public_url(image_path)
        if image_url:
            post_result = await post_image(image_url=image_url, caption=caption_text)
        else:
            post_result = {"manual_post_required": True,
                           "local_path": str(image_path),
                           "reason": "PUBLIC_BASE_URL not set — post manually"}
    else:
        post_result = {"manual_post_required": True, "reason": "No media generated"}

    return {
        **content,
        "audio_path":  str(audio_path),
        "video_path":  str(video_path) if video_path else None,
        "image_path":  str(image_path) if image_path else None,
        "timestamps":  timestamps,
        "post_result": post_result,
    }


# ── JOB ALERT RUN ─────────────────────────────────────────────────────────────

async def _run_job_alert(
    task_id: int,
    raw_listing: str | None = None,
    job_source: str = "PESO",
) -> dict:
    """
    Job Alert Formatter → Script → Fact-check → Caption → Image → Instagram image post.
    If no raw_listing supplied, tries to pull the top JOB_ALERT article from news feed.
    """
    # ── get job listing ───────────────────────────────────────────────────────
    if not raw_listing:
        try:
            articles = await fetch_all()
            for art in articles:
                if "trabaho" in (art.get("title", "") + art.get("summary", "")).lower() \
                        or "job" in (art.get("title", "") + art.get("summary", "")).lower():
                    raw_listing = f"{art['title']}\n\n{art.get('summary', '')}"
                    job_source  = "PESO"
                    break
        except Exception as exc:
            logger.warning("news fetch for job alert failed: %s", exc)

    topic = "bagong trabaho sa Palawan"

    if raw_listing:
        job_data = await format_job_listing(raw_listing=raw_listing, source=job_source)
        if job_data.get("flag_for_review"):
            raise ValueError(f"Job listing flagged: {job_data.get('flag_reason')}")
        topic = job_data.get("job_title_tagalog", topic)
    else:
        job_data = None

    # ── content passes ────────────────────────────────────────────────────────
    content = await _generate_content("JOB_ALERT", topic)

    # ── image (no video for job alerts — image posts have better reach for text) ──
    image_path: Path | None = None
    try:
        image_path = await generate_image(pillar="JOB_ALERT")
    except Exception as exc:
        logger.warning("image generation for job alert failed: %s", exc)

    # ── Instagram image post ──────────────────────────────────────────────────
    caption_text = content["caption"].get("caption", "")
    post_result: dict = {}

    if image_path and image_path.exists():
        image_url = _public_url(image_path)
        if image_url:
            post_result = await post_image(image_url=image_url, caption=caption_text)
        else:
            post_result = {"manual_post_required": True,
                           "local_path": str(image_path),
                           "reason": "PUBLIC_BASE_URL not set — post manually"}
    else:
        post_result = {"manual_post_required": True, "reason": "Image generation failed"}

    return {
        **content,
        "job_data":   job_data,
        "image_path": str(image_path) if image_path else None,
        "post_result": post_result,
    }


# ── Public API ────────────────────────────────────────────────────────────────

async def run(
    pillar: str | None = None,
    topic:  str | None = None,
    raw_job_listing: str | None = None,
    job_source: str = "PESO",
) -> dict:
    """
    Entry point for all three automated run modes:
      - POST NOW:       pillar provided → skip scheduler
      - SCHEDULED RUN:  pillar=None → scheduler decides
      - JOB ALERT RUN:  pillar='JOB_ALERT' → job-alert branch
    """
    # ── pillar selection ──────────────────────────────────────────────────────
    if pillar is None:
        sched = await select_pillar()
        if not sched.get("proceed"):
            return {
                "blocked":      True,
                "block_reason": sched.get("block_reason", "Scheduler blocked"),
                "pillar":       None,
            }
        pillar = sched["selected_pillar"]
        sched_meta = sched
    else:
        sched_meta = {"selected_pillar": pillar, "_manual_override": True}

    # ── topic ─────────────────────────────────────────────────────────────────
    if topic is None and pillar != "JOB_ALERT":
        topic = await _pick_topic(pillar)

    effective_topic = topic or "trabaho sa Palawan"
    logger.info("pipeline start pillar=%s topic=%s", pillar, effective_topic)
    task_id = _create_task(pillar, effective_topic)

    try:
        if pillar == "JOB_ALERT":
            result = await _run_job_alert(
                task_id=task_id,
                raw_listing=raw_job_listing,
                job_source=job_source,
            )
        else:
            result = await _run_scheduled(pillar=pillar, topic=effective_topic, task_id=task_id)

        full_result = {
            "pillar":       pillar,
            "topic":        effective_topic,
            "scheduler":    sched_meta,
            "generated_at": datetime.now(PHT).isoformat(),
            **result,
        }

        posted = result.get("post_result", {}).get("success", False)
        db_status = "posted" if posted else "done"
        post_log_status = "posted" if posted else "done"

        _update_task(task_id, db_status, full_result)
        _create_post_log(task_id, pillar, post_log_status)

        logger.info("pipeline done task_id=%s pillar=%s posted=%s", task_id, pillar, posted)
        return {"blocked": False, "status": db_status, "task_id": task_id, **full_result}

    except ValueError as exc:
        # Fact-check rejection or job flag — expected failure
        logger.warning("pipeline rejected task_id=%s: %s", task_id, exc)
        _update_task(task_id, "failed", {"error": str(exc)})
        _create_post_log(task_id, pillar, "failed", error=str(exc))
        return {"blocked": False, "pillar": pillar, "topic": effective_topic,
                "task_id": task_id, "status": "failed", "error": str(exc)}

    except Exception as exc:
        logger.error("pipeline error task_id=%s: %s", task_id, exc)
        _update_task(task_id, "failed", {"error": str(exc)})
        _create_post_log(task_id, pillar, "failed", error=str(exc))
        return {"blocked": False, "pillar": pillar, "topic": effective_topic,
                "task_id": task_id, "status": "failed", "error": str(exc)}
