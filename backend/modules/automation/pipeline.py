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
from backend.modules.automation.topic_engine import get_topic as get_pooled_topic
from backend.modules.content.caption_gen import generate_caption, get_recent_hashtags
from backend.modules.content.fact_checker import fact_check
from backend.modules.content.job_formatter import format_job_listing
from backend.modules.content.script_writer import generate_script
from backend.modules.image.generator import generate_image
from backend.modules.news.aggregator import fetch_all
from backend.modules.news.scorer import score_articles
from backend.modules.social.image_host import upload_image_for_instagram, upload_video_for_instagram
from backend.modules.social.instagram import post_image, post_reel, verify_token
from backend.modules.video.assembler import assemble
from backend.modules.video.stock import get_clip_for_pillar
from backend.modules.voice_assistant.responder import text_to_audio_with_timestamps

logger = logging.getLogger(__name__)
PHT = ZoneInfo("Asia/Manila")

_AUDIO_DIR   = MEDIA_DIR / "audio"
_IMAGE_DIR   = MEDIA_DIR / "images"
_CONTENT_DIR = MEDIA_DIR / "content"


def _pillar_dir(pillar: str) -> Path:
    """Daily folder: media/content/{PILLAR}/YYYY-MM-DD/"""
    today = datetime.now(PHT).strftime("%Y-%m-%d")
    d = _CONTENT_DIR / pillar / today
    d.mkdir(parents=True, exist_ok=True)
    return d


# ── DB helpers ────────────────────────────────────────────────────────────────

def _create_task(pillar: str, topic: str, account_id: int = 1) -> int:
    """Single atomic INSERT — task row is complete from the moment it is created."""
    conn = get_connection()
    cur  = conn.execute(
        "INSERT INTO tasks (pillar, topic, status, account_id) VALUES (?, ?, 'running', ?)",
        (pillar, topic, account_id),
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


# ── Topic picker (uses pool engine, falls back to live news) ──────────────────

async def _pick_topic(preferred_pillar: str, account_id: int = 1) -> str:
    try:
        return await get_pooled_topic(preferred_pillar, account_id=account_id)
    except Exception as exc:
        logger.warning("topic pool failed, falling back to news scorer: %s", exc)

    # Legacy fallback — score live news articles
    try:
        articles = await fetch_all()
        if articles:
            scored = await score_articles(articles)
            for art in scored.get("scored_articles", []):
                # scorer uses "recommendation": "POST"/"SKIP"/"BLOCKED"
                # and "recommended_pillar" — not "blocked"/"pillar_fit"
                if art.get("recommendation") != "POST":
                    continue
                if art.get("recommended_pillar") == preferred_pillar or not preferred_pillar:
                    return art.get("title", "trending Palawan news")
    except Exception as exc:
        logger.warning("news scorer fallback also failed: %s", exc)

    return "pinakabagong balita sa Palawan"


# ── Media upload (replaces _public_url — works with or without PUBLIC_BASE_URL) ─
# upload_image_for_instagram / upload_video_for_instagram imported above.
# They try PUBLIC_BASE_URL first, then catbox.moe anonymous upload.
# No configuration needed for catbox.moe — it is always available.


# ── Content generation (shared by both run modes) ─────────────────────────────

async def _generate_content(pillar: str, topic: str, account: dict | None = None) -> dict:
    """Run script → fact_check → caption. Returns dict with all three results."""
    script_result = await generate_script(pillar=pillar, topic=topic, account=account)
    if script_result.get("retry_exhausted") or not script_result.get("script"):
        raise RuntimeError(f"script_writer failed: {script_result.get('issues', 'unknown')}")

    fc_result = await fact_check(script=script_result["script"], pillar=pillar)
    # Fact-checker only ever returns "VERIFIED" or "NEEDS_REVISION" — never "REJECT".
    # Log a warning when revision was needed so operators can audit output quality.
    if fc_result.get("verdict") == "NEEDS_REVISION":
        logger.warning("fact_check NEEDS_REVISION after both passes; proceeding with best-effort script")

    verified_script = fc_result.get("verified_script", script_result["script"])
    cap_result = await generate_caption(
        pillar=pillar,
        verified_script=verified_script,
        topic=topic,
        recent_hashtags=get_recent_hashtags(),
        account=account,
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

async def _run_scheduled(pillar: str, topic: str, task_id: int, account: dict | None = None) -> dict:
    """
    Script → fact-check → caption → TTS → Pexels clip → FFmpeg video → Instagram Reel.
    Falls back gracefully at each media step.
    """
    out_dir = _pillar_dir(pillar)
    account_slug = account["slug"] if account else "default"

    # ── content passes ────────────────────────────────────────────────────────
    content = await _generate_content(pillar, topic, account=account)

    # ── TTS + timestamps ──────────────────────────────────────────────────────
    tts_voice = account.get("tts_voice") if account else None
    audio_bytes, timestamps = await text_to_audio_with_timestamps(
        content["verified_script"], voice=tts_voice
    )
    if not audio_bytes:
        raise RuntimeError("TTS returned empty audio")

    audio_path = out_dir / f"{task_id}.mp3"
    audio_path.write_bytes(audio_bytes)

    # Save caption + hashtags as sidecar text file
    cap_text = content["caption"].get("caption", "")
    (out_dir / f"{task_id}_caption.txt").write_text(cap_text, encoding="utf-8")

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
        # Move/copy finished video into pillar folder
        if video_path and video_path.exists():
            dest = out_dir / video_path.name
            if dest != video_path:
                import shutil
                shutil.copy2(video_path, dest)
                video_path = dest
    except Exception as exc:
        logger.error("video assembly failed for task %s: %s", task_id, exc)

    # ── Instagram post ────────────────────────────────────────────────────────
    caption_text = content["caption"].get("caption", "")
    post_result: dict = {}

    if video_path and video_path.exists():
        try:
            video_url  = await upload_video_for_instagram(video_path)
            post_result = await post_reel(video_url=video_url, caption=caption_text, account_slug=account_slug)
            post_result["uploaded_url"] = video_url
        except Exception as exc:
            logger.error("video upload/post failed for task %s: %s", task_id, exc)
            # Fall back to image if video upload fails
            if image_path and image_path.exists():
                logger.info("falling back to image post for task %s", task_id)
                try:
                    image_url   = await upload_image_for_instagram(image_path)
                    post_result = await post_image(image_url=image_url, caption=caption_text, account_slug=account_slug)
                    post_result["uploaded_url"]   = image_url
                    post_result["fallback_reason"] = f"Video upload failed: {exc}"
                except Exception as img_exc:
                    post_result = {"manual_post_required": True,
                                   "local_path": str(video_path),
                                   "reason": f"Video and image upload both failed: {img_exc}"}
            else:
                post_result = {"manual_post_required": True,
                               "local_path": str(video_path),
                               "reason": f"Upload failed: {exc}"}

    elif image_path and image_path.exists():
        try:
            image_url   = await upload_image_for_instagram(image_path)
            post_result = await post_image(image_url=image_url, caption=caption_text, account_slug=account_slug)
            post_result["uploaded_url"] = image_url
        except Exception as exc:
            logger.error("image upload/post failed for task %s: %s", task_id, exc)
            post_result = {"manual_post_required": True,
                           "local_path": str(image_path),
                           "reason": f"Upload failed: {exc}"}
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
        try:
            image_url   = await upload_image_for_instagram(image_path)
            post_result = await post_image(image_url=image_url, caption=caption_text)
            post_result["uploaded_url"] = image_url
        except Exception as exc:
            logger.error("job alert image upload/post failed for task %s: %s", task_id, exc)
            post_result = {"manual_post_required": True,
                           "local_path": str(image_path),
                           "reason": f"Upload failed: {exc}"}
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
    account_id: int = 1,
) -> dict:
    """
    Entry point for all automated run modes. account_id selects which account posts.
    """
    from backend.modules.accounts.manager import get_account
    account = get_account(account_id)

    # Use account's pillars if no pillar specified
    account_pillars = account.get("pillars") if account else None

    # ── pillar selection ──────────────────────────────────────────────────────
    if pillar is None:
        sched = await select_pillar(allowed_pillars=account_pillars)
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
        topic = await _pick_topic(pillar, account_id=account_id)

    effective_topic = topic or "trabaho sa Palawan"
    logger.info("pipeline start account_id=%d pillar=%s topic=%s", account_id, pillar, effective_topic)
    task_id = _create_task(pillar, effective_topic, account_id=account_id)

    try:
        if pillar == "JOB_ALERT":
            result = await _run_job_alert(
                task_id=task_id,
                raw_listing=raw_job_listing,
                job_source=job_source,
            )
        else:
            result = await _run_scheduled(pillar=pillar, topic=effective_topic, task_id=task_id, account=account)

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
