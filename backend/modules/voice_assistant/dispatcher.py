import asyncio
import logging
from backend.database import get_connection

logger = logging.getLogger(__name__)


# ── Query handlers (real DB reads) ────────────────────────────────────────────

async def _get_schedule(_: dict) -> dict:
    conn = get_connection()
    rows = conn.execute(
        "SELECT pillar, scheduled_at, status FROM post_log"
        " WHERE status IN ('pending','missed') ORDER BY scheduled_at LIMIT 5"
    ).fetchall()
    conn.close()
    if not rows:
        return {"status": "ok", "message": "Wala pang nakaiskedyul na post.", "upcoming": []}
    return {"status": "ok", "upcoming": [dict(r) for r in rows]}


async def _get_last_post(_: dict) -> dict:
    conn = get_connection()
    row = conn.execute(
        "SELECT pillar, platform, status, posted_at FROM post_log ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    if not row:
        return {"status": "ok", "message": "Wala pang napost na content."}
    return {"status": "ok", "last_post": dict(row)}


async def _get_key_status(_: dict) -> dict:
    from backend.modules.api_keys.vault import get_key
    providers = ["gemini", "openrouter", "instagram", "pexels"]
    result = {}
    for p in providers:
        k = await get_key(p)
        result[p] = "configured" if k else "not configured"
    return {"status": "ok", "keys": result}


async def _get_job_alerts(_: dict) -> dict:
    conn = get_connection()
    rows = conn.execute(
        "SELECT topic, status, created_at FROM tasks"
        " WHERE pillar = 'JOB_ALERT' ORDER BY id DESC LIMIT 3"
    ).fetchall()
    conn.close()
    return {"status": "ok", "job_alerts": [dict(r) for r in rows]}


async def _get_stats(_: dict) -> dict:
    conn = get_connection()
    task_rows = conn.execute(
        "SELECT status, COUNT(*) AS count FROM tasks GROUP BY status"
    ).fetchall()
    posts_today = conn.execute(
        "SELECT COUNT(*) AS c FROM post_log"
        " WHERE status='posted' AND date(posted_at) = date('now')"
    ).fetchone()
    missed = conn.execute(
        "SELECT COUNT(*) AS count FROM post_log WHERE status = 'missed'"
    ).fetchone()
    conn.close()
    return {
        "status":       "ok",
        "tasks":        {r["status"]: r["count"] for r in task_rows},
        "posts_today":  posts_today["c"] if posts_today else 0,
        "missed_posts": missed["count"] if missed else 0,
    }


# ── Control handlers ──────────────────────────────────────────────────────────

async def _start_automation(_: dict) -> dict:
    from backend.modules.automation import orchestrator
    result = orchestrator.start(interval_min=90)
    return {"status": "ok", "message": "Automation nagsimula na!", "scheduler": result}


async def _pause_automation(_: dict) -> dict:
    from backend.modules.automation import orchestrator
    orchestrator.pause()
    return {"status": "ok", "message": "Automation naka-pause. I-resume para ituloy."}


# ── Pipeline trigger handlers ─────────────────────────────────────────────────

async def _post_now(entities: dict) -> dict:
    """
    Fire the full pipeline immediately as a background task.
    Returns instantly with a task acknowledgment — result available in /api/automation/history.
    """
    pillar = entities.get("pillar") or None

    async def _bg():
        from backend.modules.automation.pipeline import run
        try:
            await run(pillar=pillar)
        except Exception as exc:
            logger.error("background post_now failed: %s", exc)

    asyncio.create_task(_bg())
    return {
        "status":  "queued",
        "message": f"Post ngayon ay nagsimula na! Tingnan ang history para sa resulta.",
        "pillar":  pillar or "auto-selected",
    }


async def _generate_content(entities: dict) -> dict:
    """
    Generate content for a specific pillar/topic as a background task.
    """
    pillar = entities.get("pillar") or None
    topic  = entities.get("topic")  or None

    async def _bg():
        from backend.modules.automation.pipeline import run
        try:
            await run(pillar=pillar, topic=topic)
        except Exception as exc:
            logger.error("background generate_content failed: %s", exc)

    asyncio.create_task(_bg())
    return {
        "status":  "queued",
        "message": "Ginagawa na ang content! Sandali lang.",
        "pillar":  pillar or "auto-selected",
        "topic":   topic  or "auto-selected",
    }


# ── Router ────────────────────────────────────────────────────────────────────

_HANDLERS = {
    "get_schedule":     _get_schedule,
    "get_last_post":    _get_last_post,
    "get_key_status":   _get_key_status,
    "get_job_alerts":   _get_job_alerts,
    "get_stats":        _get_stats,
    "start_automation": _start_automation,
    "pause_automation": _pause_automation,
    "post_now":         _post_now,
    "generate_content": _generate_content,
}


async def dispatch(intent: dict) -> dict:
    """Route a classified intent to its action handler."""
    action   = intent.get("action", "unknown")
    entities = intent.get("entities", {})

    handler = _HANDLERS.get(action)
    if not handler:
        logger.warning("dispatch unknown_action=%s", action)
        return {"status": "unknown_action", "action": action}

    try:
        result = await handler(entities)
        logger.info("dispatch action=%s status=%s", action, result.get("status"))
        return result
    except Exception as exc:
        logger.error("dispatch action=%s error=%s", action, exc)
        return {"status": "error", "action": action, "detail": str(exc)}
