"""
Scheduler pure-Python fallback tests — no DB, no LLM, no network.
"""
import pytest
from backend.modules.automation.scheduler import _python_select, _recently_posted, _staleness_bonus


def _last_times(pillars, last_iso=None):
    return {p: last_iso for p in pillars}


ALL_PILLARS = [
    "BALITA_NGAYON", "JOB_ALERT", "OFW_PAMILYA",
    "LUTONG_PALAWAN", "HIWAGA_KALIKASAN", "KALIKASAN_PALAWAN", "GOV_SCHEMES",
]


def test_daily_limit_blocks():
    result = _python_select("09:00", posts_today=3, last_post_times=_last_times(ALL_PILLARS))
    assert result["blocked"] is True
    assert result["proceed"] is False
    assert "limit" in result["block_reason"].lower()


def test_selects_a_pillar_when_none_posted():
    result = _python_select("07:00", posts_today=0, last_post_times=_last_times(ALL_PILLARS))
    assert result["blocked"] is False
    assert result["proceed"] is True
    assert result["selected_pillar"] in ALL_PILLARS


def test_morning_prefers_balita_or_job_alert():
    result = _python_select("07:30", posts_today=0, last_post_times=_last_times(ALL_PILLARS))
    assert result["selected_pillar"] in {"BALITA_NGAYON", "JOB_ALERT"}


def test_recently_posted_blocks_pillar():
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    PHT = ZoneInfo("Asia/Manila")
    recent = (datetime.now(PHT) - timedelta(minutes=30)).isoformat()
    times = _last_times(ALL_PILLARS, last_iso=recent)
    result = _python_select("07:00", posts_today=0, last_post_times=times)
    assert result["blocked"] is True  # all pillars posted in last 90 min


def test_staleness_bonus_never_posted():
    bonus = _staleness_bonus(None, __import__("datetime").datetime.now())
    assert bonus == 10


def test_staleness_bonus_fresh():
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    PHT = ZoneInfo("Asia/Manila")
    now = datetime.now(PHT)
    recent = (now - timedelta(hours=2)).isoformat()
    assert _staleness_bonus(recent, now) == 0


def test_staleness_bonus_stale():
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    PHT = ZoneInfo("Asia/Manila")
    now = datetime.now(PHT)
    old = (now - timedelta(hours=25)).isoformat()
    assert _staleness_bonus(old, now) == 8
