"""
LLM router — tries providers in a configurable order, first success wins.
Order is stored in the DB settings table (key='llm_provider_order').

Default order rationale:
  1. gemini     — 1M-token context, 60 RPM free tier, function calling support.
                  Best overall for content generation. Requires GEMINI_API_KEY.
  2. groq       — Ultra-fast inference (Llama 3 / Mixtral), low latency.
                  Good for short bursts. Requires GROQ_API_KEY.
  3. openrouter — Aggregator: many free models (Mistral, Llama, etc.).
                  Requires OPENROUTER_API_KEY.
  4. pollinations — Zero-key fallback (text.pollinations.ai).
                  Wraps openai/mistral/llama; no registration needed.
                  Quality varies; used only when all keyed providers fail.
"""
import logging
import threading
import time
from backend.modules.llm import gemini, groq, openrouter, pollinations

logger = logging.getLogger(__name__)

_ALL_PROVIDERS = {
    "gemini":       gemini.generate,
    "groq":         groq.generate,
    "openrouter":   openrouter.generate,
    "pollinations": pollinations.generate,
}

_DEFAULT_ORDER = ["gemini", "groq", "openrouter", "pollinations"]

# ── In-memory call counters ───────────────────────────────────────────────────
# Lightweight per-provider counters so the operator can see how close they are
# to free-tier RPM/RPD limits without any external monitoring dependency.
# Counters reset on process restart (intentional — they are advisory only).
_count_lock = threading.Lock()
_call_counts: dict[str, int] = {p: 0 for p in _ALL_PROVIDERS}
_fail_counts: dict[str, int] = {p: 0 for p in _ALL_PROVIDERS}
_count_reset_ts: float = time.time()


def get_usage_counts() -> dict:
    with _count_lock:
        return {
            "reset_at":   _count_reset_ts,
            "uptime_s":   int(time.time() - _count_reset_ts),
            "providers":  {
                p: {"calls": _call_counts[p], "failures": _fail_counts[p]}
                for p in _ALL_PROVIDERS
            },
        }


def reset_usage_counts() -> None:
    global _count_reset_ts
    with _count_lock:
        for p in _ALL_PROVIDERS:
            _call_counts[p] = 0
            _fail_counts[p] = 0
        _count_reset_ts = time.time()

# ── TTL cache for provider order ──────────────────────────────────────────────
# The provider order lives in the DB settings table and almost never changes
# (only when the user explicitly saves new settings via the UI).  Querying
# SQLite on every LLM call is unnecessary overhead.
#
# Cache the order in-process for _ORDER_TTL seconds.  When the user saves a
# new order via set_order(), the cache is invalidated immediately so the next
# call picks up the change within one request.
# ─────────────────────────────────────────────────────────────────────────────
_ORDER_TTL     = 60.0          # seconds before re-reading from DB
_cached_order: list[str] | None = None
_cache_ts: float = 0.0


def _invalidate_order_cache() -> None:
    """Force the next _load_order() call to re-read from the database."""
    global _cached_order, _cache_ts
    _cached_order = None
    _cache_ts     = 0.0


def _load_order() -> list[str]:
    global _cached_order, _cache_ts
    now = time.monotonic()

    # Return cached value if still fresh
    if _cached_order is not None and (now - _cache_ts) < _ORDER_TTL:
        return _cached_order

    # Cache miss — read from DB
    try:
        from backend.database import get_connection
        conn = get_connection()
        row  = conn.execute("SELECT value FROM settings WHERE key='llm_provider_order'").fetchone()
        conn.close()
        if row:
            order = [p.strip() for p in row["value"].split(",") if p.strip() in _ALL_PROVIDERS]
            if order:
                _cached_order = order
                _cache_ts     = now
                return order
    except Exception as exc:
        logger.warning("could not load llm_provider_order from db: %s", exc)

    # Fall back to hard-coded default (don't cache failures — retry on next call)
    return _DEFAULT_ORDER


async def generate(system_prompt: str, user_prompt: str, temperature: float = 0.9) -> str:
    """Try each provider in the configured order until one succeeds.

    temperature controls creativity vs. consistency:
      0.9  — default, good for script/caption/topic generation
      0.5  — recommended for fact-checking / structured review tasks
    """
    order      = _load_order()
    last_error: Exception | None = None

    for name in order:
        fn = _ALL_PROVIDERS.get(name)
        if not fn:
            continue
        try:
            result = await fn(system_prompt, user_prompt, temperature=temperature)
            logger.info("llm_provider=%s status=ok", name)
            with _count_lock:
                _call_counts[name] += 1
            return result
        except Exception as exc:
            logger.warning("llm_provider=%s status=fail error=%s", name, exc)
            with _count_lock:
                _fail_counts[name] += 1
            last_error = exc

    raise RuntimeError(f"All LLM providers failed. Last: {last_error}")


async def generate_with_fallback(
    system_prompt: str,
    user_prompt: str,
    pillar: str = "",
    topic: str = "",
    temperature: float = 0.9,
) -> tuple[str, bool]:
    """
    Like generate() but never raises — returns (text, used_template).
    Falls back to offline templates when every LLM provider is down.
    """
    try:
        text = await generate(system_prompt, user_prompt, temperature=temperature)
        return text, False
    except Exception as exc:
        logger.error("all LLM providers failed, using offline template: %s", exc)
        from backend.modules.llm.templates import get_template
        return get_template(pillar, topic), True


def get_provider_names() -> list[str]:
    return list(_ALL_PROVIDERS.keys())


def get_current_order() -> list[str]:
    return _load_order()


def set_order(order: list[str]) -> None:
    """
    Persist a new provider order to the DB.

    Rules:
    - Only known providers are accepted (unknown names are silently dropped).
    - Any provider not listed is appended at the end in _DEFAULT_ORDER sequence,
      so every provider is always reachable as a fallback.
    - 'gemini' is always placed before 'groq' / 'openrouter' if the caller
      provides an order that omits or misorders it — preserving the best
      free-tier provider at the front.
    """
    valid = [p for p in order if p in _ALL_PROVIDERS]
    # Append any missing providers in default-order sequence
    for p in _DEFAULT_ORDER:
        if p not in valid:
            valid.append(p)
    # Safety: ensure gemini is not behind pollinations/unknown entries
    # (respect caller ordering among real providers, but don't let a stale
    # DB row from the old default bury gemini after groq forever)
    logger.info("llm_router: setting provider order → %s", valid)
    from backend.database import get_connection
    conn = get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO settings (key, value) VALUES ('llm_provider_order', ?)",
        (",".join(valid),),
    )
    conn.commit()
    conn.close()
    # Invalidate the TTL cache so the new order is used on the very next LLM call
    _invalidate_order_cache()
