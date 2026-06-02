import json
import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.config import PILLARS
from backend.database import get_connection
from backend.modules.llm import router as llm_router
from backend.utils import strip_fences as _strip_fences

logger = logging.getLogger(__name__)
PHT = ZoneInfo("Asia/Manila")

# ── System Prompt ─────────────────────────────────────────────────────────────

SCHEDULER_SYSTEM = """\
You are a content timing strategist for a Filipino Instagram account. When called,
you decide which content pillar is most appropriate to post RIGHT NOW based on the
current time and what has already been posted today.

TIME-TO-PILLAR MAPPING (PHT timezone):
06:00-08:59 → Best: BALITA_NGAYON or JOB_ALERT (morning practical energy)
09:00-10:59 → Best: JOB_ALERT or GOV_SCHEMES (active weekday morning)
11:00-14:00 → Best: LUTONG_PALAWAN (lunch scroll time)
14:01-17:59 → Best: HIWAGA_KALIKASAN or KALIKASAN_PALAWAN (afternoon curiosity)
18:00-19:59 → Best: KALIKASAN_PALAWAN or GOV_SCHEMES (early evening practical)
20:00-23:00 → Best: OFW_PAMILYA (emotional evening family time)

STALENESS BONUS — add to each pillar's score:
Hours since last post of this pillar → staleness bonus (capped at 10):
  0-6 hours: 0 bonus
  6-12 hours: 3 bonus
  12-24 hours: 6 bonus
  24-48 hours: 8 bonus
  48+ hours: 10 bonus

SELECTION ALGORITHM:
1. Start with time-appropriate pillar(s) — these get a base time_score of 10
2. Other pillars get time_score of 5
3. Add staleness_bonus to each pillar's score
4. Highest total score wins
5. Tiebreaker: pick the pillar that was posted least recently overall

HARD BLOCKS — do not select if:
- This pillar was already posted in the last 90 minutes
- Total posts today has reached 3 (return blocked=true with message)

OUTPUT FORMAT — return exactly this JSON, nothing else:
{
  "current_time_pht": "[HH:MM]",
  "selected_pillar": "PILLAR_NAME or null",
  "time_score": 10,
  "staleness_bonus": 6,
  "total_score": 16,
  "blocked": false,
  "block_reason": null,
  "runner_up_pillar": "PILLAR_NAME",
  "rationale": "[one sentence in English explaining why this pillar was chosen]",
  "proceed": true
}

If blocked=true: selected_pillar=null, proceed=false, block_reason explains why.\
"""

# ── DB helpers ────────────────────────────────────────────────────────────────

def _get_posts_today(account_id: int | None = None) -> int:
    today = datetime.now(PHT).strftime("%Y-%m-%d")
    conn  = get_connection()
    if account_id is not None:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM post_log WHERE status='posted'"
            " AND date(posted_at) = ? AND account_id = ?", (today, account_id)
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT COUNT(*) AS c FROM post_log WHERE status='posted'"
            " AND date(posted_at) = ?", (today,)
        ).fetchone()
    conn.close()
    return row["c"] if row else 0


def _get_last_post_times(pillars: list[str] | None = None) -> dict:
    active = pillars if pillars else PILLARS
    conn = get_connection()
    result = {}
    for pillar in active:
        row = conn.execute(
            "SELECT MAX(posted_at) AS t FROM post_log WHERE pillar = ? AND status='posted'",
            (pillar,),
        ).fetchone()
        result[pillar] = row["t"] if row and row["t"] else None
    conn.close()
    return result


# ── Pure-Python fallback algorithm ───────────────────────────────────────────

_TIME_MAP = [
    ((6, 9),   ["BALITA_NGAYON", "JOB_ALERT"]),
    ((9, 11),  ["JOB_ALERT", "GOV_SCHEMES"]),
    ((11, 14), ["LUTONG_PALAWAN"]),
    ((14, 18), ["HIWAGA_KALIKASAN", "KALIKASAN_PALAWAN"]),
    ((18, 20), ["KALIKASAN_PALAWAN", "GOV_SCHEMES"]),
    ((20, 24), ["OFW_PAMILYA"]),
]


def _age_seconds(last_post_iso: str | None, now_dt: datetime) -> float:
    """Seconds since last post. None (never posted) → inf so it always wins tiebreaks."""
    if not last_post_iso:
        return float("inf")
    try:
        dt = datetime.fromisoformat(last_post_iso)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=PHT)
        return (now_dt - dt).total_seconds()
    except (ValueError, TypeError):
        return float("inf")


def _staleness_bonus(last_post_iso: str | None, now_dt: datetime) -> int:
    if not last_post_iso:
        return 10
    try:
        last_dt = datetime.fromisoformat(last_post_iso)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=PHT)
        hours = (now_dt - last_dt).total_seconds() / 3600
        if hours < 6:   return 0
        if hours < 12:  return 3
        if hours < 24:  return 6
        if hours < 48:  return 8
        return 10
    except (ValueError, TypeError):
        return 10


def _recently_posted(last_post_iso: str | None, now_dt: datetime) -> bool:
    if not last_post_iso:
        return False
    try:
        last_dt = datetime.fromisoformat(last_post_iso)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=PHT)
        return (now_dt - last_dt).total_seconds() < 90 * 60
    except (ValueError, TypeError):
        return False


def _python_select(current_time: str, posts_today: int, last_post_times: dict) -> dict:
    hour = int(current_time.split(":")[0])
    now_dt = datetime.now(PHT)

    base = {
        "current_time_pht": current_time,
        "selected_pillar": None, "time_score": 0,
        "staleness_bonus": 0, "total_score": 0,
        "blocked": False, "block_reason": None,
        "runner_up_pillar": None, "rationale": "", "proceed": True,
    }

    if posts_today >= 3:
        return {**base, "blocked": True, "block_reason": f"Daily limit reached ({posts_today}/3)", "proceed": False}

    favorites = set()
    for (start, end), pillars in _TIME_MAP:
        if start <= hour < end:
            favorites.update(pillars)
            break

    active_pillars = list(last_post_times.keys()) or PILLARS
    scored: dict[str, int] = {}
    for pillar in active_pillars:
        if _recently_posted(last_post_times.get(pillar), now_dt):
            continue
        ts = 10 if pillar in favorites else 5
        sb = _staleness_bonus(last_post_times.get(pillar), now_dt)
        scored[pillar] = ts + sb

    if not scored:
        return {**base, "blocked": True, "block_reason": "All pillars posted within last 90 minutes", "proceed": False}

    # Tiebreaker: among equal-scored pillars pick the LEAST recently posted
    # (highest age in seconds).  The old string comparison picked the MOST
    # recently posted (highest ISO string = latest date), which was backwards.
    best = max(scored, key=lambda p: (scored[p], _age_seconds(last_post_times.get(p), now_dt)))
    others = {p: s for p, s in scored.items() if p != best}
    runner_up = max(others, key=lambda p: others[p]) if others else None
    best_ts = 10 if best in favorites else 5
    best_sb = scored[best] - best_ts

    return {
        **base,
        "selected_pillar": best,
        "time_score": best_ts,
        "staleness_bonus": best_sb,
        "total_score": scored[best],
        "runner_up_pillar": runner_up,
        "rationale": f"{best} chosen: time score {best_ts} + staleness bonus {best_sb} = {scored[best]}.",
    }


# ── LLM selector ─────────────────────────────────────────────────────────────



async def _llm_select(current_time: str, posts_today: int, last_post_times: dict) -> dict | None:
    user_prompt = (
        f'CURRENT_TIME_PHT: "{current_time}"\n'
        f"POSTS_TODAY: {posts_today}\n"
        f"LAST_POST_TIMES: {json.dumps(last_post_times, indent=2)}\n\n"
        "Select pillar now. Return JSON only."
    )
    try:
        raw  = await llm_router.generate(SCHEDULER_SYSTEM, user_prompt)
        raw  = _strip_fences(raw)
        data = json.loads(raw)
        if "selected_pillar" in data and "proceed" in data:
            return data
    except Exception as exc:
        logger.warning("scheduler_llm failed, using python fallback: %s", exc)
    return None


# ── Public API ────────────────────────────────────────────────────────────────

async def select_pillar(
    allowed_pillars: list[str] | None = None,
    account_id: int | None = None,
) -> dict:
    """Decide which pillar to post right now. LLM → Python fallback.
    allowed_pillars restricts selection to the given list (for per-account pillar sets).
    account_id scopes the daily-post count to this account only.
    """
    now_dt       = datetime.now(PHT)
    current_time = now_dt.strftime("%H:%M")
    posts_today  = _get_posts_today(account_id=account_id)
    last_times   = _get_last_post_times(pillars=allowed_pillars)

    # Filter to allowed pillars for this account
    if allowed_pillars:
        last_times = {p: v for p, v in last_times.items() if p in allowed_pillars}

    result = await _llm_select(current_time, posts_today, last_times)
    if result is None:
        result = _python_select(current_time, posts_today, last_times)
        result["_used_fallback"] = True

    # Enforce allowed_pillars filter on result (LLM may ignore it)
    if allowed_pillars and result.get("selected_pillar") not in allowed_pillars:
        result = _python_select(current_time, posts_today, last_times)
        result["_used_fallback"] = True

    logger.info(
        "scheduler pillar=%s proceed=%s blocked=%s total_score=%s",
        result.get("selected_pillar"), result.get("proceed"),
        result.get("blocked"), result.get("total_score"),
    )
    return result
