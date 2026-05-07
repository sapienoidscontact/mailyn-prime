"""
Pollinations.ai free text generation — no API key required.
Used as the final fallback so the app always has a working LLM.
Uses the OpenAI-compatible chat completions endpoint.
"""
import httpx

POLLINATIONS_URL = "https://text.pollinations.ai/openai/chat/completions"


async def generate(system_prompt: str, user_prompt: str) -> str:
    payload = {
        "model": "openai",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "seed": 42,
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(POLLINATIONS_URL, json=payload)
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"].strip()
    if not text:
        raise RuntimeError("Pollinations returned empty response")
    return text
