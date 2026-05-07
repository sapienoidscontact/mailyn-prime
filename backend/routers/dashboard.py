from fastapi import APIRouter
from backend.database import get_connection

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats")
async def get_stats():
    conn = get_connection()

    # status → count breakdown
    task_rows = conn.execute(
        "SELECT status, COUNT(*) AS count FROM tasks GROUP BY status"
    ).fetchall()

    posts_today = conn.execute(
        "SELECT COUNT(*) AS c FROM post_log"
        " WHERE status='posted' AND date(posted_at) = date('now')"
    ).fetchone()

    posts_this_week = conn.execute(
        "SELECT COUNT(*) AS c FROM post_log"
        " WHERE status='posted' AND posted_at >= datetime('now', '-7 days')"
    ).fetchone()

    queue_size = conn.execute(
        "SELECT COUNT(*) AS c FROM tasks WHERE status='pending'"
    ).fetchone()

    missed_count = conn.execute(
        "SELECT COUNT(*) AS c FROM post_log WHERE status='missed'"
    ).fetchone()

    recent_tasks = conn.execute(
        "SELECT pillar, topic, status, created_at FROM tasks ORDER BY id DESC LIMIT 20"
    ).fetchall()

    conn.close()

    return {
        # Health-check expected keys
        "posts_today":      posts_today["c"] if posts_today else 0,
        "posts_this_week":  posts_this_week["c"] if posts_this_week else 0,
        "queue_size":       queue_size["c"] if queue_size else 0,
        "missed_count":     missed_count["c"] if missed_count else 0,
        # Extended info for the dashboard UI
        "task_summary":     {r["status"]: r["count"] for r in task_rows},
        "recent_tasks":     [dict(r) for r in recent_tasks],
    }
