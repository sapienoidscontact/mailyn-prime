"""
Pollinations.ai free text generation — no API key required.
Used as the final fallback so the app always has a working LLM.
"""
import urllib.parse
import httpx

POLLINATIONS_URL = "https://text.pollinations.ai"


async def generate(system_prompt: str, user_prompt: str) -> str:
    encoded = urllib.parse.quote(user_prompt, safe="")
    params  = {
        "model":  "openai-large",
        "system": system_prompt,
        "seed":   42,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.get(
            f"{POLLINATIONS_URL}/{encoded}",
            params=params,
        )
        resp.raise_for_status()
        text = resp.text.strip()
    if not text:
        raise RuntimeError("Pollinations returned empty response")
    return text
