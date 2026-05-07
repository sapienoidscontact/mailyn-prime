import logging
from backend.modules.llm import gemini, groq, openrouter, pollinations

logger = logging.getLogger(__name__)

# Ordered fallback chain — first success wins.
# Pollinations is last: free, no key, always available.
_PROVIDERS = [
    ("gemini",       gemini.generate),
    ("groq",         groq.generate),
    ("openrouter",   openrouter.generate),
    ("pollinations", pollinations.generate),
]


async def generate(system_prompt: str, user_prompt: str) -> str:
    """Try each provider in order until one succeeds."""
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
