import asyncio
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger

from backend.modules.automation.pipeline import run as pipeline_run
from backend.modules.automation.recovery import sweep_missed

logger = logging.getLogger(__name__)
PHT = ZoneInfo("Asia/Manila")

_scheduler: AsyncIOScheduler | None = None
_state = {
    "running":       False,
    "paused":        False,
    "interval_min":  90,       # minutes between posting attempts
    "started_at":    None,
    "last_run_at":   None,
    "last_result":   None,
}


def _get_scheduler() -> AsyncIOScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = AsyncIOScheduler(timezone=PHT)
    return _scheduler


async def _automation_tick() -> None:
    """Called by APScheduler every interval_min minutes."""
    if _state["paused"]:
        logger.info("orchestrator: paused, skipping tick")
        return

    _state["last_run_at"] = datetime.now(PHT).isoformat()
    logger.info("orchestrator: tick started")

    # Sweep missed posts first
    sweep_missed()

    try:
        result = await pipeline_run()
        _state["last_result"] = result
        logger.info(
            "orchestrator: tick done status=%s pillar=%s",
            result.get("status"), result.get("pillar"),
        )
    except Exception as exc:
        logger.error("orchestrator: tick error: %s", exc)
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
        sched.start()
        _state["running"] = True
        _state["paused"]  = False
        _state["started_at"] = datetime.now(PHT).isoformat()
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
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
    _state["running"] = False
    _state["paused"]  = False
    logger.info("orchestrator: stopped")
    return status()


async def run_now(pillar: str | None = None, topic: str | None = None) -> dict:
    """Trigger one pipeline run immediately (outside the scheduler interval)."""
    result = await pipeline_run(pillar=pillar, topic=topic)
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
