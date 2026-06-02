"""
Real-time breaking news monitor.

- Polls targeted news feeds every 5 minutes
- Detects breaking news by keyword match + article freshness (< 45 min old)
- Triggers full pipeline immediately, logs to breaking_news_log to prevent duplicates
- Automatically picks the best pillar based on headline content
"""
import asyncio
import email.utils
import hashlib
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import feedparser

from backend.database import get_connection

logger = logging.getLogger(__name__)
PHT = ZoneInfo("Asia/Manila")

_POLL_SECONDS   = 300   # 5 minutes
_FRESH_MINUTES  = 45    # article older than this is not "breaking"

_BREAKING_KEYWORDS = {
    # English
    "earthquake", "typhoon", "flood", "fire", "emergency", "breaking",
    "alert", "warning", "evacuate", "explosion", "accident", "death",
    "outbreak", "tsunami", "landslide", "hostage", "shooting", "eruption",
    "storm surge", "magnitude", "ruptured", "collapsed", "casualties",
    # Filipino
    "lindol", "bagyo", "baha", "sunog", "babala", "lumikas", "aksidente",
    "patay", "sigwa", "pagsabog", "nasunog", "naaksidente",
}

_BREAKING_FEEDS = [
    "https://news.google.com/rss/search?q=palawan+emergency+alert&hl=en-PH&gl=PH&ceid=PH:en",
    "https://news.google.com/rss/search?q=philippines+breaking+news+today&hl=en-PH&gl=PH&ceid=PH:en",
    "https://news.google.com/rss/search?q=palawan+earthquake+typhoon+flood+fire&hl=en-PH&gl=PH&ceid=PH:en",
    "https://news.google.com/rss/search?q=puerto+princesa+emergency&hl=en-PH&gl=PH&ceid=PH:en",
]

_running = False
_monitor_task: asyncio.Task | None = None


# ── Helpers ────────────────────────────────────────────────────────────────────

def _headline_hash(headline: str) -> str:
    return hashlib.md5(headline.lower().strip().encode()).hexdigest()[:12]


def _try_claim(headline: str, pillar: str) -> bool:
    """Atomically insert a breaking-news log row.

    Uses INSERT OR IGNORE so the check-and-insert is a single statement —
    eliminates the race window that existed when _already_logged() (SELECT)
    and _log_breaking() (INSERT) were two separate calls.

    Returns True  → this caller claimed the headline (row was new).
    Returns False → headline was already logged by a concurrent coroutine.
    """
    h = _headline_hash(headline)
    conn = get_connection()
    try:
        cur = conn.execute(
            "INSERT OR IGNORE INTO breaking_news_log "
            "(headline, headline_hash, pillar, task_id) VALUES (?, ?, ?, NULL)",
            (headline, h, pillar),
        )
        conn.commit()
        return cur.rowcount == 1   # 1 → inserted (claimed); 0 → already existed
    except Exception as exc:
        logger.error("_try_claim DB error: %s", exc)
        return False
    finally:
        conn.close()


def update_log_task_id(headline: str, task_id: int) -> None:
    h = _headline_hash(headline)
    conn = get_connection()
    conn.execute(
        "UPDATE breaking_news_log SET task_id=? WHERE headline_hash=?",
        (task_id, h),
    )
    conn.commit()
    conn.close()


def _parse_published(entry: dict) -> datetime | None:
    pub = entry.get("published", "") or entry.get("updated", "")
    if not pub:
        return None
    try:
        return email.utils.parsedate_to_datetime(pub)
    except Exception:
        return None


def _is_fresh(pub: datetime | None) -> bool:
    if pub is None:
        return False  # unknown publish date → skip; avoids re-triggering old articles
    tz = pub.tzinfo or ZoneInfo("UTC")
    return datetime.now(tz) - pub < timedelta(minutes=_FRESH_MINUTES)


def _is_breaking(title: str) -> bool:
    lower = title.lower()
    return any(kw in lower for kw in _BREAKING_KEYWORDS)


def _pick_pillar(headline: str) -> str:
    hl = headline.lower()
    if any(w in hl for w in ("trabaho", "job", "hiring", "employment", "peso")):
        return "JOB_ALERT"
    if any(w in hl for w in ("ofw", "overseas", "abroad", "ofws", "migrant")):
        return "OFW_PAMILYA"
    if any(w in hl for w in ("4ps", "sss", "philhealth", "tesda", "owwa", "ched", "scholarship", "ayuda")):
        return "GOV_SCHEMES"
    if any(w in hl for w in ("coral", "reef", "forest", "illegal logging", "poaching", "conservation")):
        return "KALIKASAN_PALAWAN"
    return "BALITA_NGAYON"


# ── Feed polling ───────────────────────────────────────────────────────────────

async def _fetch_breaking_candidates() -> list[dict]:
    loop = asyncio.get_running_loop()
    candidates: list[dict] = []
    seen_titles: set[str] = set()

    async def fetch_one(url: str) -> None:
        try:
            parsed = await loop.run_in_executor(None, feedparser.parse, url)
            for entry in parsed.entries[:10]:
                title = (entry.get("title", "") or "").strip()
                if not title or title in seen_titles:
                    continue
                if not _is_breaking(title):
                    continue
                pub = _parse_published(entry)
                if not _is_fresh(pub):
                    continue
                seen_titles.add(title)
                candidates.append({
                    "title": title,
                    "url":   entry.get("link", ""),
                    "pub":   pub.isoformat() if pub else None,
                })
        except Exception as exc:
            logger.warning("breaking_feed error url=%s: %s", url, exc)

    await asyncio.gather(*[fetch_one(u) for u in _BREAKING_FEEDS])
    return candidates


# ── Pipeline trigger ───────────────────────────────────────────────────────────

async def _handle_breaking(article: dict) -> None:
    headline = article["title"]
    pillar   = _pick_pillar(headline)

    # Atomic claim: INSERT OR IGNORE returns False if another coroutine already
    # inserted this headline_hash — no separate SELECT needed (race-free).
    if not _try_claim(headline, pillar):
        return  # already claimed by a concurrent handler

    logger.warning("BREAKING NEWS [%s]: %s", pillar, headline)

    try:
        # Import here to avoid circular imports at module load
        from backend.modules.automation.pipeline import run as pipeline_run
        result = await pipeline_run(pillar=pillar, topic=headline)
        task_id = result.get("task_id")
        if task_id:
            update_log_task_id(headline, task_id)
        logger.info("breaking news pipeline done task_id=%s status=%s", task_id, result.get("status"))
    except Exception as exc:
        logger.error("breaking news pipeline error: %s", exc)


# ── Monitor loop ───────────────────────────────────────────────────────────────

async def _monitor_loop() -> None:
    global _running
    logger.info("realtime_monitor: started, polling every %ds", _POLL_SECONDS)
    while _running:
        try:
            candidates = await _fetch_breaking_candidates()
            if candidates:
                logger.info("realtime_monitor: %d breaking candidates found", len(candidates))
            # Handle all candidates concurrently — each grabs its own DB claim atomically
            await asyncio.gather(*(_handle_breaking(a) for a in candidates))
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("monitor_loop error: %s", exc)
        await asyncio.sleep(_POLL_SECONDS)
    logger.info("realtime_monitor: stopped")


def start_monitor() -> None:
    global _running, _monitor_task
    if _running:
        logger.info("realtime_monitor: already running")
        return
    _running = True
    # asyncio.ensure_future() schedules on the already-running loop without
    # needing a reference to it — safe to call from sync or async context.
    _monitor_task = asyncio.ensure_future(_monitor_loop())
    logger.info("realtime_monitor: task created")


def stop_monitor() -> None:
    global _running, _monitor_task
    _running = False
    if _monitor_task and not _monitor_task.done():
        _monitor_task.cancel()
    _monitor_task = None
    logger.info("realtime_monitor: stopped")


def monitor_status() -> dict:
    return {
        "running": _running,
        "poll_seconds": _POLL_SECONDS,
        "fresh_window_minutes": _FRESH_MINUTES,
        "keywords_count": len(_BREAKING_KEYWORDS),
    }
