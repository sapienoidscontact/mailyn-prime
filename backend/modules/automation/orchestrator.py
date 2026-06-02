import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from backend.modules.automation.pipeline import run as pipeline_run
from backend.modules.automation.recovery import sweep_missed
from backend.modules.accounts.manager import list_accounts
from backend.modules.automation.realtime_monitor import start_monitor, stop_monitor
from backend.modules.automation.topic_engine import refresh_all as refresh_topics

logger = logging.getLogger(__name__)
PHT = ZoneInfo("Asia/Manila")

_scheduler: AsyncIOScheduler | None = None
_account_idx = 0   # round-robin cursor
_state = {
    "running":       False,
    "paused":        False,
    "interval_min":  90,       # minutes between posting attempts
    "started_at":    None,
    "last_run_at":   None,
    "last_result":   None,
    "active_account_ids": [],
}


def _get_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler(timezone=PHT)
    return _scheduler


async def _topic_refresh_tick() -> None:
    """Called every 3 days — refresh stale pillar topic pools for ALL active accounts."""
    logger.info("orchestrator: topic refresh tick (all active accounts)")
    try:
        # account_id=None → refresh_all refreshes every active account with its own pillars
        results = await refresh_topics(force=False, account_id=None)
        refreshed = [r["pillar"] for r in results if r.get("refreshed")]
        if refreshed:
            logger.info("orchestrator: topic pools refreshed for %s", refreshed)
    except Exception as exc:
        logger.error("orchestrator: topic refresh error: %s", exc)


def _pick_account_id() -> int:
    """Round-robin through active accounts (pure selection — no state side effects)."""
    global _account_idx
    accounts = [a for a in list_accounts() if a.get("is_active")]
    if not accounts:
        return 1
    acct = accounts[_account_idx % len(accounts)]
    _account_idx += 1
    return acct["id"]


def _update_active_accounts() -> None:
    """Refresh the _state active_account_ids list (called from the tick, not selection)."""
    _state["active_account_ids"] = [a["id"] for a in list_accounts() if a.get("is_active")]


async def _automation_tick() -> None:
    """Called by APScheduler every interval_min minutes."""
    if _state["paused"]:
        logger.info("orchestrator: paused, skipping tick")
        return

    _state["last_run_at"] = datetime.now(PHT).isoformat()

    # Sweep missed posts first
    sweep_missed()

    _update_active_accounts()
    account_id = _pick_account_id()
    logger.info("orchestrator: tick started account_id=%d", account_id)

    try:
        result = await pipeline_run(account_id=account_id)
        _state["last_result"] = result
        logger.info(
            "orchestrator: tick done status=%s pillar=%s account_id=%d",
            result.get("status"), result.get("pillar"), account_id,
        )
    except Exception as exc:
        logger.error("orchestrator: tick error account_id=%d: %s", account_id, exc)
        _state["last_result"] = {"error": str(exc)}


def start(interval_min: int = 90) -> dict:
    _state["interval_min"] = interval_min
    sched = _get_scheduler()

    if not sched.running:
        sched.add_job(
            _automation_tick,
            trigger=IntervalTrigger(minutes=interval_min),
            id="automation_tick",
            replace_existing=True,
            max_instances=1,
        )
        # Topic refresh every 3 days (4320 minutes)
        sched.add_job(
            _topic_refresh_tick,
            trigger=IntervalTrigger(minutes=4320),
            id="topic_refresh",
            replace_existing=True,
            max_instances=1,
        )
        sched.start()
        _state["running"] = True
        _state["paused"]  = False
        _state["started_at"] = datetime.now(PHT).isoformat()
        # Start realtime breaking-news monitor
        start_monitor()
        # Kick off initial topic pool fill for all active accounts (non-blocking)
        asyncio.ensure_future(refresh_topics(force=False, account_id=None))
        logger.info("orchestrator: started, interval=%dm", interval_min)
    else:
        # Already running — update interval
        sched.reschedule_job(
            "automation_tick",
            trigger=IntervalTrigger(minutes=interval_min),
        )
        _state["interval_min"] = interval_min
        _state["paused"] = False
        logger.info("orchestrator: resumed / interval updated to %dm", interval_min)

    return status()


def pause() -> dict:
    _state["paused"] = True
    logger.info("orchestrator: paused")
    return status()


def resume() -> dict:
    _state["paused"] = False
    logger.info("orchestrator: resumed")
    return status()


def stop() -> dict:
    global _scheduler
    stop_monitor()
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
    _state["running"] = False
    _state["paused"]  = False
    logger.info("orchestrator: stopped")
    return status()


async def run_now(pillar: str | None = None, topic: str | None = None, account_id: int = 1) -> dict:
    """Trigger one pipeline run immediately (outside the scheduler interval)."""
    result = await pipeline_run(pillar=pillar, topic=topic, account_id=account_id)
    _state["last_run_at"] = datetime.now(PHT).isoformat()
    _state["last_result"] = result
    return result


def status() -> dict:
    sched = _get_scheduler()
    next_run = None
    if sched.running:
        job = sched.get_job("automation_tick")
        if job and job.next_run_time:
            next_run = job.next_run_time.isoformat()

    return {
        "running":       sched.running,
        "paused":        _state["paused"],
        "interval_min":  _state["interval_min"],
        "started_at":    _state["started_at"],
        "last_run_at":   _state["last_run_at"],
        "next_run_at":   next_run,
        "last_result":   _state["last_result"],
    }
