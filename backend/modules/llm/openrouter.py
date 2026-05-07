import httpx
from backend.modules.api_keys.vault import get_key

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "meta-llama/llama-3.2-3b-instruct:free"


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
    }
    async with httpx.AsyncClient(timeout=60) as client:
        resp = await client.post(OPENROUTER_URL, json=payload, headers=headers)
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
