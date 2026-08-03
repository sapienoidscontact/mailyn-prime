import logging
import os

import httpx
from backend.modules.api_keys.vault import get_key

logger = logging.getLogger(__name__)

# Model is configurable via GEMINI_MODEL env var; defaults to 3.5-flash (current GA).
# Override example:  GEMINI_MODEL=gemini-2.5-flash
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")

# Ordered list of model names to try — if the preferred model is 403/404
# (not available on this key's project), fall back automatically.
# Lifecycle as of July 2026:
#   gemini-3.5-flash      — GA, current latest, free tier available
#   gemini-2.5-flash      — GA, still valid, superseded by 3.5
#   gemini-3.1-flash-lite — GA (preview was retired July 9 2026), lightweight fallback
# REMOVED (deprecated/dead):
#   gemini-1.5-flash      — discontinued, returns 404
#   gemini-1.5-flash-8b   — discontinued, returns 404
_MODEL_FALLBACKS = [
    GEMINI_MODEL,
    "gemini-3.5-flash",
    "gemini-2.5-flash",
    "gemini-3.1-flash-lite",
]
# Deduplicate while preserving order
_seen: set[str] = set()
_MODELS: list[str] = []
for _m in _MODEL_FALLBACKS:
    if _m not in _seen:
        _seen.add(_m); _MODELS.append(_m)


def _url(model: str) -> str:
    return (
        "https://generativelanguage.googleapis.com/v1beta/models"
        f"/{model}:generateContent"
    )


async def _call(api_key: str, system_prompt: str, user_prompt: str, temperature: float = 0.9) -> str:
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": user_prompt}]}],
        # 16k output: long-video scripts (many scenes × 70+ words as JSON) were being
        # truncated at 8k, silently dropping the trailing scenes and the caption
        "generationConfig": {"temperature": temperature, "maxOutputTokens": 16384},
    }
    last_exc: Exception | None = None
    async with httpx.AsyncClient(timeout=50) as client:
        for model in _MODELS:
            try:
                resp = await client.post(f"{_url(model)}?key={api_key}", json=payload)
                if resp.status_code in (403, 404):
                    logger.warning(
                        "gemini model=%s returned %d; trying next model",
                        model, resp.status_code,
                    )
                    last_exc = httpx.HTTPStatusError(
                        f"{resp.status_code}", request=resp.request, response=resp
                    )
                    continue
                resp.raise_for_status()
                logger.info("gemini model=%s ok", model)
                return resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code in (403, 404):
                    logger.warning("gemini model=%s status=%d, trying next", model, exc.response.status_code)
                    last_exc = exc
                    continue
                raise
    raise last_exc or RuntimeError("All Gemini models failed")


async def generate(system_prompt: str, user_prompt: str, temperature: float = 0.9) -> str:
    primary = await get_key("gemini")
    backup  = await get_key("gemini_2")

    if not primary and not backup:
        raise ValueError("No Gemini API key configured")

    # Try primary key
    if primary:
        try:
            return await _call(primary, system_prompt, user_prompt, temperature=temperature)
        except httpx.HTTPStatusError as exc:
            # 429 = quota / rate limit — log and failover to backup key
            if exc.response.status_code == 429 and backup:
                logger.warning(
                    "gemini primary key rate-limited (429); failing over to backup key"
                )
            else:
                raise
        except Exception as exc:
            if backup:
                logger.warning(
                    "gemini primary key call failed (%s: %s); failing over to backup key",
                    type(exc).__name__, exc,
                )
            else:
                raise

    # Failover to backup key
    return await _call(backup, system_prompt, user_prompt, temperature=temperature)
