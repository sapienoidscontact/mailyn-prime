from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from backend.database import get_connection
from backend.modules.automation import orchestrator
from backend.modules.automation.realtime_monitor import monitor_status
from backend.modules.automation.recovery import get_missed_posts
from backend.modules.automation.topic_engine import pool_status, refresh_all, refresh_pillar

router = APIRouter(prefix="/api/automation", tags=["automation"])


# ── Request schemas ───────────────────────────────────────────────────────────

class StartRequest(BaseModel):
    interval_min: int = 90


class RunNowRequest(BaseModel):
    pillar:     str | None = None
    topic:      str | None = None
    account_id: int        = 1


# ── Scheduler control ─────────────────────────────────────────────────────────

@router.get("/status")
def get_status():
    return orchestrator.status()


@router.post("/start")
async def start_automation(body: StartRequest):
    if body.interval_min < 30:
        raise HTTPException(status_code=400, detail="interval_min must be >= 30")
    return orchestrator.start(interval_min=body.interval_min)


@router.post("/pause")
async def pause_automation():
    return orchestrator.pause()


@router.post("/resume")
async def resume_automation():
    return orchestrator.resume()


@router.post("/stop")
async def stop_automation():
    return orchestrator.stop()


@router.post("/run-now")
async def run_now(body: RunNowRequest):
    return await orchestrator.run_now(pillar=body.pillar, topic=body.topic, account_id=body.account_id)


# ── History and recovery ──────────────────────────────────────────────────────

@router.get("/history")
def get_history(limit: int = Query(default=20, le=100)):
    conn = get_connection()
    rows = conn.execute(
        """SELECT pl.id, pl.task_id, pl.pillar, pl.platform, pl.status,
                  pl.scheduled_at, pl.posted_at, pl.error_message,
                  t.topic, t.result_json
           FROM post_log pl
           LEFT JOIN tasks t ON pl.task_id = t.id
           ORDER BY pl.id DESC
           LIMIT ?""",
        (limit,),
    ).fetchall()
    conn.close()
    return {"history": [dict(r) for r in rows]}


@router.get("/missed")
def get_missed(window_hours: int = Query(default=4, le=48)):
    missed = get_missed_posts(window_hours=window_hours)
    return {"missed": missed, "count": len(missed)}


@router.get("/recovery-status")
def get_recovery_status():
    """Health-check compatible recovery status endpoint."""
    st = orchestrator.status()
    missed = get_missed_posts(window_hours=4)
    return {
        "recovery_active":          st["running"],
        "last_check":               st["last_run_at"],
        "pending_recovery_count":   len(missed),
        "paused":                   st["paused"],
    }


@router.get("/tasks")
def get_tasks(
    status: str = Query(default="pending"),
    limit:  int = Query(default=20, le=100),
):
    """Return tasks filtered by status."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, pillar, topic, status, created_at, updated_at"
        " FROM tasks WHERE status = ? ORDER BY id DESC LIMIT ?",
        (status, limit),
    ).fetchall()
    conn.close()
    return {"tasks": [dict(r) for r in rows], "count": len(rows)}


# Alias: /api/automation/schedule → /api/automation/status
@router.get("/schedule")
def get_schedule():
    """Health-check alias for /status."""
    return orchestrator.status()


# ── Topic pool ────────────────────────────────────────────────────────────────

@router.get("/topics/pool")
def get_topic_pool():
    """Return queued/used counts per pillar."""
    return {"pool": pool_status()}


@router.post("/topics/refresh")
async def trigger_topic_refresh(pillar: str | None = None, force: bool = False):
    """Refresh topic pool for one or all pillars."""
    if pillar:
        result = await refresh_pillar(pillar, force=force)
        return {"results": [result]}
    results = await refresh_all(force=force)
    return {"results": results}


# ── Realtime monitor ──────────────────────────────────────────────────────────

@router.get("/monitor/status")
def get_monitor_status():
    return monitor_status()


@router.get("/breaking-news")
def get_breaking_news(limit: int = Query(default=20, le=100)):
    """Return recent breaking news alerts that were auto-processed."""
    conn = get_connection()
    rows = conn.execute(
        "SELECT headline, pillar, detected_at, task_id "
        "FROM breaking_news_log ORDER BY detected_at DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return {"breaking_news": [dict(r) for r in rows]}
