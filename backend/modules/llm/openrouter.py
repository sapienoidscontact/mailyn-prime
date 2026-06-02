import asyncio
import logging
import os

import httpx
from backend.modules.api_keys.vault import get_key

logger = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = os.environ.get("OPENROUTER_MODEL", "meta-llama/llama-3.2-3b-instruct:free")

_RATE_LIMIT_RETRIES = 3
_RATE_LIMIT_BACKOFF = [5, 15, 30]   # seconds before each retry


async def generate(system_prompt: str, user_prompt: str) -> str:
    api_key = await get_key("openrouter")
    if not api_key:
        raise ValueError("OpenRouter API key not configured")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "HTTP-Referer": "https://palawan-creator.local",
        "X-Title": "Palawan Creator",
    }
    payload = {
        "model": DEFAULT_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": 8000,
    }

    for attempt in range(_RATE_LIMIT_RETRIES):
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(OPENROUTER_URL, json=payload, headers=headers)
            if resp.status_code == 429:
                retry_after = int(resp.headers.get("retry-after", _RATE_LIMIT_BACKOFF[attempt]))
                logger.warning(
                    "openrouter rate-limited (429) attempt=%d/%d; retrying in %ds",
                    attempt + 1, _RATE_LIMIT_RETRIES, retry_after,
                )
                if attempt < _RATE_LIMIT_RETRIES - 1:
                    await asyncio.sleep(retry_after)
                    continue
                resp.raise_for_status()

            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

    raise RuntimeError("OpenRouter generate: exhausted retry loop without returning")
