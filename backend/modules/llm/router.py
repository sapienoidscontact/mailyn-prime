import logging
from backend.modules.llm import ollama, gemini, openrouter

logger = logging.getLogger(__name__)

_PROVIDERS = [
    ("ollama", ollama.generate),
    ("gemini", gemini.generate),
    ("openrouter", openrouter.generate),
]


async def generate(system_prompt: str, user_prompt: str) -> str:
    """Ollama → Gemini → OpenRouter fallback chain."""
    last_error: Exception | None = None
    for name, fn in _PROVIDERS:
        try:
            result = await fn(system_prompt, user_prompt)
            logger.info("llm_provider=%s status=ok", name)
            return result
        except Exception as exc:
            logger.warning("llm_provider=%s status=fail error=%s", name, exc)
            last_error = exc
    raise RuntimeError(f"All LLM providers failed. Last: {last_error}")
