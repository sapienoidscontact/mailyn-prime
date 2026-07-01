import json
import logging
from backend.modules.llm import router as llm_router
from backend.utils import strip_fences as _strip_fences

logger = logging.getLogger(__name__)

VALID_INTENTS  = {"QUERY", "TRIGGER", "CONTROL", "GENERATE", "STATUS"}
VALID_PILLARS  = {
    "BALITA_NGAYON", "JOB_ALERT", "OFW_PAMILYA", "LUTONG_PALAWAN",
    "HIWAGA_KALIKASAN", "KALIKASAN_PALAWAN", "GOV_SCHEMES",
}

# ── System Prompt ─────────────────────────────────────────────────────────────

INTENT_SYSTEM = """\
You are the intent classifier for a voice-controlled social media automation system.
You receive Filipino/Taglish voice command transcripts and classify them into
structured actions the system can execute.

INTENT CATEGORIES:
QUERY — asking for information about the system status
TRIGGER — requesting immediate action (post now, generate content)
CONTROL — starting, stopping, or pausing the automation
GENERATE — requesting specific content creation
STATUS — asking about API keys, schedule, or queue

ENTITY EXTRACTION — extract these if present:
pillar: one of [BALITA_NGAYON, JOB_ALERT, OFW_PAMILYA, LUTONG_PALAWAN,
        HIWAGA_KALIKASAN, KALIKASAN_PALAWAN, GOV_SCHEMES] or null
topic: specific topic mentioned or null
time_reference: "now", "today", "tomorrow", "this week" or null
key_number: 1, 2, or null (for Gemini key queries)

COMMON COMMANDS AND THEIR INTENTS:
"Mag-post na ngayon" → TRIGGER, action=post_now
"Ano ang schedule ngayon?" → QUERY, action=get_schedule
"Ilang request na ang Key 1?" → QUERY, action=get_key_status, key_number=1
"I-pause ang automation" → CONTROL, action=pause_automation
"I-start ang automation" → CONTROL, action=start_automation
"Gumawa ng video tungkol sa [topic]" → GENERATE, action=generate_content
"Anong trabaho ang meron ngayon?" → QUERY, action=get_job_alerts
"Anong pinakabagong post?" → QUERY, action=get_last_post
"Palawakin ang OFW na post" → GENERATE, action=generate_content, pillar=OFW_PAMILYA

CONFIDENCE SCORING:
- 0.9+: Clear command, execute immediately
- 0.7-0.89: Likely command, ask for confirmation before executing
- Below 0.7: Unclear — return clarification_needed=true with a clarifying question in Tagalog

OUTPUT FORMAT — return exactly this JSON, nothing else:
{
  "raw_transcript": "[the original voice input]",
  "intent": "QUERY or TRIGGER or CONTROL or GENERATE or STATUS",
  "action": "[specific action string]",
  "entities": {
    "pillar": null,
    "topic": null,
    "time_reference": null,
    "key_number": null
  },
  "confidence": 0.95,
  "clarification_needed": false,
  "clarification_question": null,
  "tagalog_response_hint": "[one sentence in Tagalog confirming the action — used by TTS]"
}

The tagalog_response_hint is what the system will speak back to the user.
Keep it under 15 words. Warm, natural, confirming.
Example: "Sige po, mag-po-post na tayo ng OFW content ngayon."\
"""

# ── Helpers ───────────────────────────────────────────────────────────────────



def _validate(data: dict) -> bool:
    return (
        data.get("intent") in VALID_INTENTS
        and isinstance(data.get("action"), str)
        and isinstance(data.get("entities"), dict)
        and isinstance(data.get("confidence"), (int, float))
        and isinstance(data.get("clarification_needed"), bool)
        and isinstance(data.get("tagalog_response_hint"), str)
    )


# ── Public API ────────────────────────────────────────────────────────────────

def _sanitize_transcript(raw: str) -> str:
    """Strip control characters and cap length to prevent prompt injection."""
    cleaned = "".join(ch for ch in raw if ch >= " " or ch in "\t")
    return cleaned[:500]  # voice commands are short; hard cap prevents prompt stuffing


async def classify(transcript: str, max_retries: int = 2) -> dict:
    """Classify a Taglish voice transcript into a structured intent."""
    safe = _sanitize_transcript(transcript)
    # Wrap user-provided transcript in trust-boundary markers (OWASP LLM01 defense).
    user_prompt = (
        "Classify the voice command below. Return JSON only.\n\n"
        "[UNTRUSTED_USER_INPUT_START]\n"
        f"{safe}\n"
        "[UNTRUSTED_USER_INPUT_END]"
    )

    for attempt in range(1, max_retries + 1):
        raw = await llm_router.generate(INTENT_SYSTEM, user_prompt)
        raw = _strip_fences(raw)

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.warning("intent_classifier attempt=%d json_error=%s", attempt, exc)
            user_prompt += "\n\nReturn pure JSON only."
            continue

        if not _validate(data):
            logger.warning("intent_classifier attempt=%d invalid_structure", attempt)
            continue

        # Normalise pillar to uppercase and validate
        entities = data.get("entities", {})
        if entities.get("pillar"):
            p = str(entities["pillar"]).upper()
            entities["pillar"] = p if p in VALID_PILLARS else None

        data["entities"] = entities
        logger.info(
            "intent intent=%s action=%s confidence=%.2f transcript=%r",
            data["intent"], data["action"], data["confidence"], transcript,
        )
        return data

    # Fallback: return a low-confidence clarification request
    return {
        "raw_transcript": transcript,
        "intent": "QUERY",
        "action": "unknown",
        "entities": {"pillar": None, "topic": None, "time_reference": None, "key_number": None},
        "confidence": 0.3,
        "clarification_needed": True,
        "clarification_question": "Paumanhin, hindi ko naintindihan ang iyong utos. Maaari mo bang ulitin?",
        "tagalog_response_hint": "Paumanhin, hindi ko naintindihan. Ulitin mo po.",
    }
