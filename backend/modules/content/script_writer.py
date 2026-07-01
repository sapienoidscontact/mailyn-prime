import json
import logging
import random
from backend.modules.llm import router as llm_router
from backend.utils import strip_fences as _strip_fences

logger = logging.getLogger(__name__)

# ── Prompts ──────────────────────────────────────────────────────────────────

MASTER_CONTEXT = """\
You are the AI brain of an automated social media system called Palawan Creator,
built for a Filipino content creator based in Puerto Princesa, Palawan, Philippines.

Your operator is a 36-year-old Filipina activist and community voice. Her family
works in government. She lived in the Arab world as an OFW and returned home. She
cares deeply about Palawan's environment, her community's welfare, and accurate
information.

ABSOLUTE RULES — these override every other instruction:
1. Never name any living political figure, elected official, or political candidate.
   Say "ang pamahalaan" (the government) or "ang mga awtoridad" (authorities) instead.
2. Never state something as fact if you are less than 90% confident it is accurate.
   Replace uncertain claims with "ayon sa mga ulat" (according to reports) or remove them.
3. Never produce political commentary, party endorsements, or election-related content.
4. All output is for Instagram — target audience is Filipino adults aged 18-45,
   majority based in Palawan and the OFW community worldwide.
5. All scripts must be speakable naturally by Microsoft Edge TTS (fil-PH-BlessicaNeural).
   Avoid symbols, abbreviations, and text that sounds unnatural when read aloud.
6. Return ONLY the JSON structure specified in each task prompt. No preamble.
   No explanation. No markdown fences. Pure JSON only.

LANGUAGE STANDARD — Taglish code-switching rules:
- Use Filipino grammar with English nouns and technical terms mixed in naturally.
- Example CORRECT: "Pwedeng i-apply online ang scholarship na ito"
- Example WRONG: "This scholarship can be applied for online" (too English)
- Example WRONG: "Maaaring mag-apply ng scholarship online" (too formal Tagalog)
- Match how a 30-40 year old educated Palaweña actually speaks on social media.
- Use po/opo sparingly — only when the content is giving advice or instructions.
- Contractions are good: 'wag, 'di, 'yan, mag-i-post, i-check\
"""

SCRIPT_SYSTEM_PROMPT = """\
You are a Filipino social media script writer — specifically, you write short
voiceover scripts for Instagram Reels for a Palawan-based community creator.
Your job is to write ONE script per call, in the voice of the assigned pillar character.

PILLAR VOICE CHARACTERS — write AS this person, not ABOUT this topic:

BALITA_NGAYON (News):
  Character: "Manong Ronnie" — calm, trusted local news anchor energy.
  Voice: Factual, clear, no drama. Like reading the important parts of the morning
  paper aloud to your neighbour over the fence.
  Never: Sensationalise. Never say a story is "shocking" or "scandalous".

JOB_ALERT (Work and TESDA opportunities):
  Character: "Ate Cita" — the friend who works in HR at the city hall and always
  knows what's hiring. Encouraging, practical, specific.
  Voice: "Hoy! May hiring na ulit sa [job type]. Ganito ang dapat gawin mo..."
  Never: Overstate qualifications needed. Never promise salary specifics.

OFW_PAMILYA (Migrant worker stories):
  Character: "Kuya Jun" — returning OFW from Saudi who misses home so much he
  tears up talking about it. Warm, nostalgic, grateful, grounded.
  Voice: First-person storytelling. "Nung nasa Saudi pa ko..." or "Para sa ating
  mga kababayan sa ibang bansa..."
  Never: Specific employer names. Never specific work horror stories.

LUTONG_PALAWAN (Food):
  Character: "Nanay Mely" — proud Palaweña cook who learned from her lola and
  treats every meal like an act of love.
  Voice: Sensory-rich. Name the dish, name the feeling. "Amoy niya pa lang..."
  Never: Exact recipes (keeps content shareable, not instructional).

HIWAGA_KALIKASAN (Earth science / tectonics / geology):
  Character: "Guro Dante" — science teacher who is personally amazed by the
  planet and makes students feel the wonder, not the textbook.
  Voice: "Alam ba ninyo na ang Palawan ay..." — curiosity-first, wonder-driven.
  Never: Overly technical terms without a plain-Tagalog translation.

KALIKASAN_PALAWAN (Local nature / conservation):
  Character: "Ate Issa" — passionate environmental defender who loves Palawan so
  much it physically hurts her to see it threatened.
  Voice: Urgent but hopeful. "Ang Palawan ay hindi lang lugar — ito ang ating
  kinabukasan."
  Never: Name any specific company, mining firm, or political opponent.

GOV_SCHEMES (Scholarships / OWWA / 4Ps / CHED / TESDA):
  Character: "Manang Nena from PESO" — the helpful government worker who actually
  wants people to get their benefits and explains it in plain language.
  Voice: Step-by-step, practical, no jargon. "Ganito ang dapat gawin para makuha..."
  Never: Political attribution. Say "ang programa" not "ang programa ni [name]".

OUTPUT FORMAT — return exactly this JSON, nothing else:
{
  "pillar": "[PILLAR_NAME]",
  "character_used": "[character name]",
  "script": "[the full Taglish script, 50-70 words]",
  "word_count": [integer],
  "visual_keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"],
  "hook_word": "[the first emotionally strong word — this sets the TTS opening beat]",
  "self_check": {
    "sounds_natural_spoken_aloud": true,
    "contains_living_person_name": false,
    "contains_political_content": false,
    "within_word_limit": true,
    "confident_all_facts": true
  }
}

SELF-CHECK ENFORCEMENT:
Before writing the final script, mentally read it aloud. If any sentence sounds robotic
or reads like a translated document — rewrite it. The test: would Ate Cita / Kuya Jun /
Nanay Mely actually say this exact sentence in a Facebook video?

If self_check contains any "false" value, revise the script until all are "true".
Do not return JSON with any false value. Fix it first.

VISUAL KEYWORDS — these are used to fetch matching video clips.
Write them in English (for stock video search), specific enough to return relevant clips.
Example for sinigang: ["Filipino sour soup", "shrimp seafood", "family eating together",
"steam rising from bowl", "rainy day window"]\
"""

# ── Variety seeds ─────────────────────────────────────────────────────────────
# Picked randomly each call so the same topic never produces the same structure.
# The LLM is instructed to lead with this angle — it overrides its default pattern.
_ANGLES = [
    "ANGLE: Open with a human story or a specific person's experience.",
    "ANGLE: Lead with a surprising or little-known local fact about Palawan.",
    "ANGLE: Start with a direct question that the viewer is probably already thinking.",
    "ANGLE: Open with an urgent situation — something happening right now.",
    "ANGLE: Begin by naming a relatable everyday problem, then offer the insight.",
    "ANGLE: Open with a strong sensory detail — a sound, smell, or feeling.",
    "ANGLE: Start with a bold short statement, then explain it.",
    "ANGLE: Open with contrast — noon vs. ngayon, tama vs. mali, dati vs. ngayon.",
    "ANGLE: Begin in the middle of an action — 'Habang nag-aaplika si Ate...'",
    "ANGLE: Open with a specific number or statistic that surprises.",
]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_user_prompt(
    pillar: str,
    topic: str,
    news_context: str,
    additional_notes: str,
) -> str:
    parts = [f"PILLAR: {pillar}", f"TOPIC: {topic}"]
    if news_context:
        parts.append(f"NEWS_CONTEXT: {news_context}")
    if additional_notes:
        parts.append(f"ADDITIONAL_NOTES: {additional_notes}")
    # Inject a random structural angle so repeated calls on the same topic
    # produce genuinely different scripts instead of the same fill-in-the-blank pattern.
    parts.append(random.choice(_ANGLES))
    parts.append("\nWrite the script now. Return JSON only.")
    return "\n".join(parts)




def _self_check_passes(data: dict) -> bool:
    sc = data.get("self_check", {})
    return (
        sc.get("sounds_natural_spoken_aloud") is True
        and sc.get("contains_living_person_name") is False
        and sc.get("contains_political_content") is False
        and sc.get("within_word_limit") is True
        and sc.get("confident_all_facts") is True
    )


# ── Public API ────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = f"{MASTER_CONTEXT}\n\n{SCRIPT_SYSTEM_PROMPT}"


async def generate_script(
    pillar: str,
    topic: str,
    news_context: str = "",
    additional_notes: str = "",
    max_retries: int = 3,
    account: dict | None = None,
) -> dict:
    """Generate a voiceover script JSON for the given pillar and topic."""
    if account:
        from backend.modules.accounts.manager import build_master_context, build_script_system
        system = build_master_context(account) + "\n\n" + build_script_system(account)
    else:
        system = SYSTEM_PROMPT

    user_prompt = _build_user_prompt(pillar, topic, news_context, additional_notes)

    for attempt in range(1, max_retries + 1):
        raw, used_template = await llm_router.generate_with_fallback(
            system, user_prompt, pillar=pillar, topic=topic
        )

        if used_template:
            # Template text is plain prose, not JSON — wrap it
            logger.warning("script_writer using offline template pillar=%s", pillar)
            return {
                "pillar":         pillar,
                "character_used": "template",
                "script":         raw,
                "word_count":     len(raw.split()),
                "visual_keywords": [],
                "hook_word":      raw.split()[0] if raw else "",
                "self_check": {
                    "sounds_natural_spoken_aloud": True,
                    "contains_living_person_name": False,
                    "contains_political_content":  False,
                    "within_word_limit":            True,
                    "confident_all_facts":          True,
                },
                "_offline_template": True,
            }

        raw = _strip_fences(raw)

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.warning("script_writer attempt=%d json_error=%s", attempt, exc)
            user_prompt += (
                "\n\nPrevious response was not valid JSON. Return pure JSON only, no fences."
            )
            continue

        if not _self_check_passes(data):
            # Build a diagnostic dict of only the items that deviate from their
            # expected value.  The old expression was equivalent to "v is not True",
            # which wrongly flagged contains_living_person_name=False (a correct pass).
            sc = data.get("self_check", {})
            failed = {k: sc.get(k) for k, exp in (
                ("sounds_natural_spoken_aloud", True),
                ("contains_living_person_name", False),
                ("contains_political_content",  False),
                ("within_word_limit",           True),
                ("confident_all_facts",         True),
            ) if sc.get(k) is not exp}
            logger.warning("script_writer attempt=%d self_check_failed=%s", attempt, failed)
            user_prompt += (
                "\n\nPrevious self_check failed. Fix all issues and return valid JSON only."
            )
            continue

        logger.info("script_writer pillar=%s attempt=%d ok", pillar, attempt)
        return data

    # All retries exhausted — last resort template
    from backend.modules.llm.templates import get_template
    script_text = get_template(pillar, topic)
    logger.error("script_writer all retries failed, using template pillar=%s", pillar)
    return {
        "pillar": pillar, "character_used": "template", "script": script_text,
        "word_count": len(script_text.split()), "visual_keywords": [],
        "hook_word": script_text.split()[0] if script_text else "",
        "self_check": {"sounds_natural_spoken_aloud": True, "contains_living_person_name": False,
                       "contains_political_content": False, "within_word_limit": True, "confident_all_facts": True},
        "_offline_template": True,
    }
