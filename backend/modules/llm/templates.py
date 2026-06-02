"""
Offline template fallback — zero API calls, zero rate limits.
Used as absolute last resort when every LLM provider fails.
Returns a placeholder string; generate_studio_script detects used_template=True
and routes to _fallback_script() instead of JSON-parsing this.
"""

def get_template(pillar: str, topic: str) -> str:
    """Return a minimal placeholder so generate_with_fallback always has a string to return.
    The caller (generate_studio_script) checks used_template=True and uses _fallback_script().
    """
    return f"[OFFLINE FALLBACK] pillar={pillar} topic={topic}"
