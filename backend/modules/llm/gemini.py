import httpx
from backend.modules.api_keys.vault import get_key

GEMINI_MODEL = "gemini-2.0-flash"
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models"
    f"/{GEMINI_MODEL}:generateContent"
)


async def _call(api_key: str, system_prompt: str, user_prompt: str) -> str:
    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1024},
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(f"{GEMINI_URL}?key={api_key}", json=payload)
        resp.raise_for_status()
        return resp.json()["candidates"][0]["content"]["parts"][0]["text"]


async def generate(system_prompt: str, user_prompt: str) -> str:
    primary = await get_key("gemini")
    backup  = await get_key("gemini_2")

    if not primary and not backup:
        raise ValueError("No Gemini API key configured")

    # Try primary key
    if primary:
        try:
            return await _call(primary, system_prompt, user_prompt)
        except httpx.HTTPStatusError as exc:
            # 429 = quota / rate limit — failover to backup
            if exc.response.status_code == 429 and backup:
                pass
            else:
                raise
        except Exception:
            if not backup:
                raise

    # Failover to backup key
    return await _call(backup, system_prompt, user_prompt)
