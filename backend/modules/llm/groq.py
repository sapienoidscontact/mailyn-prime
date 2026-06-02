import asyncio
import logging
import os

import httpx
from backend.modules.api_keys.vault import get_key

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"

# Model is configurable via GROQ_MODEL env var.
# llama-3.1-8b-instant is the free tier; override with e.g. llama-3.3-70b-versatile.
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.1-8b-instant")

# Retry budget for 429 rate-limit responses (Groq free tier has low RPM caps)
_RATE_LIMIT_RETRIES = 3
_RATE_LIMIT_BACKOFF = [5, 15, 30]   # seconds to wait before each retry


async def generate(system_prompt: str, user_prompt: str) -> str:
    api_key = await get_key("groq")
    if not api_key:
        raise ValueError("Groq API key not configured")

    # Groq free-tier context window is 8192 tokens for llama-3.1-8b-instant.
    # Cap max_tokens at 2000 so the prompt+output fits within that window.
    # The system prompt for captions is ~700 tokens and user prompt ~300 tokens,
    # leaving ~1200 for the response — well within the cap.
    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "temperature": 0.7,
        "max_tokens":  2000,
    }

    for attempt in range(_RATE_LIMIT_RETRIES):
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.post(
                GROQ_URL,
                json=payload,
                headers={"Authorization": f"Bearer {api_key}"},
            )
            if resp.status_code == 429:
                # Respect Retry-After header if present, else use our backoff schedule
                retry_after = int(resp.headers.get("retry-after", _RATE_LIMIT_BACKOFF[attempt]))
                logger.warning(
                    "groq rate-limited (429) attempt=%d/%d; retrying in %ds",
                    attempt + 1, _RATE_LIMIT_RETRIES, retry_after,
                )
                if attempt < _RATE_LIMIT_RETRIES - 1:
                    await asyncio.sleep(retry_after)
                    continue
                # Final attempt also rate-limited — raise so the LLM router fails over
                resp.raise_for_status()

            resp.raise_for_status()
            return resp.json()["choices"][0]["message"]["content"]

    # Should be unreachable, but keeps the type-checker happy
    raise RuntimeError("Groq generate: exhausted retry loop without returning")
