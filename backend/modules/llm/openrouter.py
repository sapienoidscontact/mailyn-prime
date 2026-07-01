import asyncio
import logging
import os

import httpx
from backend.modules.api_keys.vault import get_key

logger = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# ── Model selection ──────────────────────────────────────────────────────────
# Free models on OpenRouter — override via OPENROUTER_MODEL env var.
# Check https://openrouter.ai/models?q=free for the current list.
# We try a fallback chain so the best available model is used automatically.
_OR_PREFERRED = os.environ.get("OPENROUTER_MODEL", "")

_OR_MODEL_CHAIN: list[str] = []
if _OR_PREFERRED:
    _OR_MODEL_CHAIN.append(_OR_PREFERRED)

_OR_MODEL_CHAIN += [
    "google/gemma-3-27b-it:free",              # 27B — best quality free option
    "meta-llama/llama-3.3-70b-instruct:free",  # 70B — strong reasoning
    "microsoft/phi-4:free",                    # 14B — compact but capable
    "mistralai/mistral-7b-instruct:free",      # 7B — reliable fallback
]

# Deduplicate while preserving order
_seen: set[str] = set()
OPENROUTER_MODELS: list[str] = []
for _m in _OR_MODEL_CHAIN:
    if _m not in _seen:
        _seen.add(_m); OPENROUTER_MODELS.append(_m)

_RATE_LIMIT_RETRIES = 3
_RATE_LIMIT_BACKOFF = [5, 15, 30]

# Status codes that mean "model doesn't exist / not free on your account"
_SKIP_CODES = {400, 402, 404, 422}


async def _call_model(
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float,
) -> str | None:
    """Try one model. Returns text on success, None if model unavailable."""
    headers = {
        "Authorization": f"Bearer {api_key}",
        "HTTP-Referer": "https://palawan-creator.local",
        "X-Title": "Palawan Creator",
    }
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": 8000,
    }

    for attempt in range(_RATE_LIMIT_RETRIES):
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(OPENROUTER_URL, json=payload, headers=headers)
            if resp.status_code in _SKIP_CODES:
                logger.warning("openrouter model=%s not available (status %d) — skipping", model, resp.status_code)
                return None
            if resp.status_code == 429:
                retry_after = int(resp.headers.get("retry-after", _RATE_LIMIT_BACKOFF[attempt]))
                logger.warning(
                    "openrouter model=%s rate-limited attempt=%d/%d; retrying in %ds",
                    model, attempt + 1, _RATE_LIMIT_RETRIES, retry_after,
                )
                if attempt < _RATE_LIMIT_RETRIES - 1:
                    await asyncio.sleep(retry_after)
                    continue
                resp.raise_for_status()

            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"]
            logger.info("openrouter model=%s ok", model)
            return text

    raise RuntimeError(f"OpenRouter model={model}: exhausted retry loop")


async def generate(system_prompt: str, user_prompt: str, temperature: float = 0.9) -> str:
    api_key = await get_key("openrouter")
    if not api_key:
        raise ValueError("OpenRouter API key not configured")

    last_exc: Exception | None = None
    for model in OPENROUTER_MODELS:
        try:
            text = await _call_model(api_key, model, system_prompt, user_prompt, temperature)
            if text is not None:
                return text
        except Exception as exc:
            logger.warning("openrouter model=%s error=%s — trying next", model, exc)
            last_exc = exc

    raise RuntimeError(f"OpenRouter: all models failed. Last error: {last_exc}")
