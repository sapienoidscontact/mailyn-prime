import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from backend.database import get_connection

logger = logging.getLogger(__name__)
PHT = ZoneInfo("Asia/Manila")


def get_missed_posts(window_hours: int = 4) -> list[dict]:
    """
    Return post_log rows that were scheduled but never posted within window_hours.
    A 'missed' post is one where:
      - scheduled_at < now() - window_hours
      - status != 'posted'
    """
    cutoff = (datetime.now(PHT) - timedelta(hours=window_hours)).isoformat()
    conn   = get_connection()
    rows   = conn.execute(
        """SELECT pl.id, pl.task_id, pl.pillar, pl.status, pl.scheduled_at,
                  t.topic
           FROM post_log pl
           LEFT JOIN tasks t ON pl.task_id = t.id
           WHERE pl.scheduled_at < ?
             AND pl.status != 'posted'
           ORDER BY pl.scheduled_at DESC""",
        (cutoff,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def mark_missed(post_log_id: int) -> None:
    conn = get_connection()
    conn.execute(
        "UPDATE post_log SET status='missed' WHERE id=?",
        (post_log_id,),
    )
    conn.commit()
    conn.close()


def sweep_missed() -> list[dict]:
    """
    Mark all unresolved scheduled posts older than 4 hours as 'missed'.
    Returns the list of rows that were updated.

    Uses a single SELECT + one bulk UPDATE regardless of how many rows
    need updating, replacing the previous N+1 pattern.
    """
    cutoff = (datetime.now(PHT) - timedelta(hours=4)).isoformat()
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT pl.id, pl.task_id, pl.pillar, pl.status, pl.scheduled_at,
                      t.topic
               FROM post_log pl
               LEFT JOIN tasks t ON pl.task_id = t.id
               WHERE pl.scheduled_at < ?
                 AND pl.status NOT IN ('posted', 'missed')
               ORDER BY pl.scheduled_at DESC""",
            (cutoff,),
        ).fetchall()

        if rows:
            ids = [r["id"] for r in rows]
            placeholders = ",".join("?" * len(ids))
            conn.execute(
                f"UPDATE post_log SET status='missed' WHERE id IN ({placeholders})",
                ids,
            )
            conn.commit()
    finally:
        conn.close()

    missed = [dict(r) for r in rows]
    for row in missed:
        logger.warning(
            "recovery: marked post_log id=%s pillar=%s scheduled_at=%s as missed",
            row["id"], row["pillar"], row["scheduled_at"],
        )
    return missed
