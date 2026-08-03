import asyncio
import logging
import os

import httpx
from backend.modules.api_keys.vault import get_key

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

# ── Model selection ──────────────────────────────────────────────────────────
# llama-3.3-70b-versatile is DEPRECATED by Groq — decommissioned 2026-08-16.
# Groq's recommended replacements: "GPT OSS 120B" or "Qwen3.6 27B".
#
# Set GROQ_MODEL env var to the exact model ID from https://console.groq.com/docs/models
# e.g.   GROQ_MODEL=qwen-3.6-27b      (Qwen 3.6 27B)
#         GROQ_MODEL=gpt-oss-120b      (GPT OSS 120B)
#
# If no override is set, we try a prioritised fallback list so the best available
# model is used automatically without crashing on unknown IDs.
_GROQ_PREFERRED = os.environ.get("GROQ_MODEL", "")

# Fallback chain: newer/better models first, deprecated last (still works until Aug 16 2026).
# Models not available on the account simply return 400/404 and we skip them.
_GROQ_MODEL_CHAIN: list[str] = []
if _GROQ_PREFERRED:
    _GROQ_MODEL_CHAIN.append(_GROQ_PREFERRED)

_GROQ_MODEL_CHAIN += [
    "llama-3.3-70b-versatile", # confirmed working (deprecated 2026-08-16, still usable)
    "llama-3.1-70b-versatile", # older stable fallback
    "qwen-qwq-32b",            # returns 400 on some accounts — skip if unavailable
    "gemma2-9b-it",            # last-resort small model
    # "qwq-32b" removed — 404 Not Found on Groq
]
# Deduplicate while preserving order
_seen: set[str] = set()
GROQ_MODELS: list[str] = []
for _m in _GROQ_MODEL_CHAIN:
    if _m not in _seen:
        _seen.add(_m); GROQ_MODELS.append(_m)

# Retry budget for 429 rate-limit responses (Groq free tier has low RPM caps)
_RATE_LIMIT_RETRIES = 3
_RATE_LIMIT_BACKOFF = [5, 15, 30]   # seconds to wait before each retry

# Status codes that mean "this model is unavailable on your account" — skip it
_SKIP_CODES = {400, 404}


async def _call_model(
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
) -> str | None:
    """
    Try one model. Returns text on success, None if the model is unavailable
    (400/404), raises on other errors.
    """
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens":  12000,  # long scripts truncate at 8k, dropping scenes + caption
    }

    for attempt in range(_RATE_LIMIT_RETRIES):
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                GROQ_URL,
                json=payload,
                headers={"Authorization": f"Bearer {api_key}"},
            )
            if resp.status_code in _SKIP_CODES:
                logger.warning("groq model=%s not available (status %d) — skipping", model, resp.status_code)
                return None
            if resp.status_code == 429:
                retry_after = int(resp.headers.get("retry-after", _RATE_LIMIT_BACKOFF[attempt]))
                logger.warning(
                    "groq model=%s rate-limited attempt=%d/%d; retrying in %ds",
                    model, attempt + 1, _RATE_LIMIT_RETRIES, retry_after,
                )
                if attempt < _RATE_LIMIT_RETRIES - 1:
                    await asyncio.sleep(retry_after)
                    continue
                resp.raise_for_status()

            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
            logger.info("groq model=%s ok", model)
            return text

    raise RuntimeError(f"Groq model={model}: exhausted retry loop")


async def generate(system_prompt: str, user_prompt: str, temperature: float = 0.9) -> str:
    api_key = await get_key("groq")
    if not api_key:
        raise ValueError("Groq API key not configured")

    last_exc: Exception | None = None
    for model in GROQ_MODELS:
        try:
            text = await _call_model(api_key, model, system_prompt, user_prompt, temperature)
            if text is not None:
                return text
            # None means model is unavailable — try next
        except Exception as exc:
            logger.warning("groq model=%s error=%s — trying next", model, exc)
            last_exc = exc

    raise RuntimeError(f"Groq: all models failed. Last error: {last_exc}")
