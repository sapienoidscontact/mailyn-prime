"""
Shared utility helpers for the Palawan Creator backend.

Import specific helpers where needed:
    from backend.utils import strip_fences
"""
import re


def strip_fences(raw: str) -> str:
    """
    Remove markdown code fences that LLMs sometimes wrap their JSON output in.

    Handles:
      * ```json\\n...\\n```   — language-tagged fence
      * ```\\n...\\n```       — plain fence
      * Fence with no closing backticks (LLM truncation)
      * Leading/trailing whitespace

    Returns the inner content, stripped.  If there are no fences the original
    string (stripped) is returned unchanged.
    """
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        # Drop the opening fence line (e.g. "```json") and the closing "```"
        inner = lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
        raw = "\n".join(inner).strip()
    return raw
