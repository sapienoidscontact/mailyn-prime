"""
Pollinations.ai free text generation — no API key required.
Tries the OpenAI-compatible POST endpoint first, falls back to simple GET endpoint.
Both are free with no registration.
"""
import asyncio
import logging
import random
import urllib.parse

import httpx

logger = logging.getLogger(__name__)

# Correct POST endpoint (NOT /openai/chat/completions — that path no longer exists)
_POST_URL = "https://text.pollinations.ai/openai"
# GET endpoint — always works, returns plain text
_GET_URL  = "https://text.pollinations.ai/{prompt}"

_MODELS = ["openai", "openai-large", "mistral", "llama", "phi"]
_RATE_LIMIT_DELAY = 5  # seconds to wait only after a true 429 rate-limit response


_RATE_LIMITED = "__rate_limited__"  # sentinel: caller should pause before next model


async def _try_post(system_prompt: str, user_prompt: str, model: str, temperature: float = 0.9) -> str | None:
    """Try the OpenAI-compatible POST endpoint. Returns text, _RATE_LIMITED sentinel, or None."""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "temperature": temperature,
        # Do NOT set a fixed seed — a hardcoded seed produces identical output
        # every time for the same prompt, making content feel like a preset.
        "seed": random.randint(0, 2**31 - 1),
    }
    async with httpx.AsyncClient(timeout=90) as c:
        resp = await c.post(_POST_URL, json=payload)
        if resp.status_code in (402, 404, 422):
            logger.warning("pollinations POST model=%s status=%d", model, resp.status_code)
            return None
        if resp.status_code == 429:
            logger.warning("pollinations POST model=%s rate-limited", model)
            return _RATE_LIMITED
        resp.raise_for_status()
        data    = resp.json()
        choices = data.get("choices") or []
        if choices:
            msg  = choices[0].get("message") or {}
            text = (msg.get("content") or "").strip()
            if text:
                return text
    return None


async def _try_get(system_prompt: str, user_prompt: str, model: str) -> str | None:
    """
    Fallback: simple GET endpoint. Combines system+user into one prompt.
    URL-length limited so only used as last resort.
    """
    combined = f"{system_prompt[:400]}\n\n{user_prompt}"
    encoded  = urllib.parse.quote(combined[:800], safe="")
    url      = _GET_URL.format(prompt=encoded)
    params   = {"model": model, "seed": str(random.randint(0, 2**31 - 1)), "nologo": "true"}
    async with httpx.AsyncClient(timeout=90) as c:
        resp = await c.get(url, params=params)
        if resp.status_code in (404, 429, 422):
            return None
        resp.raise_for_status()
        text = resp.text.strip()
        return text if len(text) > 10 else None


async def generate(system_prompt: str, user_prompt: str, temperature: float = 0.9) -> str:
    last_err: Exception | None = None
    rate_limited = False

    for model in _MODELS:
        # Only pause when the previous attempt was actually rate-limited
        if rate_limited:
            await asyncio.sleep(_RATE_LIMIT_DELAY)
            rate_limited = False
        try:
            # 1. Try POST (preferred — full prompt, proper JSON)
            text = await _try_post(system_prompt, user_prompt, model, temperature=temperature)
            if text == _RATE_LIMITED:
                rate_limited = True
            elif text:
                logger.info("pollinations POST model=%s ok chars=%d", model, len(text))
                return text
            else:
                # POST returned nothing (404/empty) — try GET for this model
                text = await _try_get(system_prompt, user_prompt, model)
                if text:
                    logger.info("pollinations GET model=%s ok chars=%d", model, len(text))
                    return text
            last_err = RuntimeError(f"model={model} returned no content")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 429:
                rate_limited = True
            logger.warning("pollinations model=%s error: %s", model, exc)
            last_err = exc
        except Exception as exc:
            logger.warning("pollinations model=%s error: %s", model, exc)
            last_err = exc

    raise RuntimeError(f"Pollinations failed on all models. Last: {last_err}")
