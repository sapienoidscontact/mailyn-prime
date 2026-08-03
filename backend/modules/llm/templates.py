"""
Offline placeholder — returned only when every LLM provider fails.
Callers check used_template=True and handle it themselves: script generation
raises ScriptGenerationError (no filler video), topic suggestion falls back
to real news headlines.
"""

def get_template(pillar: str, topic: str) -> str:
    """Return a minimal placeholder so generate_with_fallback always has a string to return."""
    return f"[OFFLINE FALLBACK] pillar={pillar} topic={topic}"
