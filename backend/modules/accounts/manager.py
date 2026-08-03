"""
Account manager — CRUD for multi-account support.

Each account has:
  - slug: unique short ID used as vault key prefix
  - niche: free-text description of what this account posts about
  - language: 'tl' (Taglish) or 'en' (English)
  - tts_voice: Microsoft Edge TTS voice name
  - pillars: JSON list of active content pillars
  - persona: optional extra persona instructions for LLM
  - interval_min: minutes between posts for this account

Instagram credentials are stored in api_keys vault:
  - slug='default'  → keys: 'instagram', 'ig_user_id'  (backward-compat)
  - slug='any_other'→ keys: 'ig_token_{slug}', 'ig_uid_{slug}'
"""
import json
import logging
from typing import Any

from backend.utils import strip_fences as _strip_fences

from backend.database import get_connection
from backend.modules.api_keys.vault import delete_key, get_key, set_key

logger = logging.getLogger(__name__)

from backend.config import PILLARS as _CONFIG_PILLARS
_DEFAULT_PILLARS: list[str] = list(_CONFIG_PILLARS)

TTS_VOICES = {
    "tl": [
        {"value": "fil-PH-BlessicaNeural", "label": "Blessica (Filipino female)"},
        {"value": "fil-PH-AngeloNeural",   "label": "Angelo (Filipino male)"},
    ],
    "en": [
        {"value": "en-US-JennyNeural",   "label": "Jenny (US English female)"},
        {"value": "en-US-GuyNeural",     "label": "Guy (US English male)"},
        {"value": "en-PH-RosaNeural",    "label": "Rosa (Philippine English female)"},
        {"value": "en-GB-SoniaNeural",   "label": "Sonia (British English female)"},
        {"value": "en-AU-NatashaNeural", "label": "Natasha (Australian English female)"},
    ],
}

LANGUAGE_OPTIONS = [
    {"value": "tl", "label": "Taglish (Filipino/English mix)"},
    {"value": "en", "label": "English"},
    {"value": "es", "label": "Spanish"},
    {"value": "id", "label": "Indonesian (Bahasa)"},
]


# ── Row → dict ─────────────────────────────────────────────────────────────────

def _row_to_dict(row) -> dict:
    d = dict(row)
    try:
        d["pillars"] = json.loads(d.get("pillars") or "[]")
    except Exception:
        d["pillars"] = _DEFAULT_PILLARS
    for json_col in ("custom_prompts", "pipeline_settings"):
        try:
            raw = d.get(json_col)
            d[json_col] = json.loads(raw) if raw else {}
        except Exception:
            d[json_col] = {}
    return d


# ── CRUD ───────────────────────────────────────────────────────────────────────

def list_accounts() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM accounts ORDER BY id ASC"
    ).fetchall()
    conn.close()
    return [_row_to_dict(r) for r in rows]


def get_account(account_id: int) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM accounts WHERE id=?", (account_id,)
    ).fetchone()
    conn.close()
    return _row_to_dict(row) if row else None


def get_account_pillars(account_id: int) -> list[str]:
    """Return the pillar list for an account, falling back to config PILLARS."""
    acct = get_account(account_id)
    if acct:
        pillars = acct.get("pillars") or []
        if isinstance(pillars, str):
            try:
                pillars = json.loads(pillars)
            except Exception:
                pillars = []
        if pillars:
            return [str(p) for p in pillars]
    return list(_DEFAULT_PILLARS)


def get_account_by_slug(slug: str) -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM accounts WHERE slug=?", (slug,)
    ).fetchone()
    conn.close()
    return _row_to_dict(row) if row else None


def create_account(
    slug: str,
    name: str,
    niche: str = "",
    language: str = "en",
    tts_voice: str = "en-US-JennyNeural",
    pillars: list[str] | None = None,
    persona: str = "",
    interval_min: int = 90,
) -> dict:
    conn = get_connection()
    cur = conn.execute(
        """INSERT INTO accounts (slug, name, niche, language, tts_voice, pillars, persona, interval_min)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            slug.lower().replace(" ", "_"),
            name,
            niche,
            language,
            tts_voice,
            json.dumps(pillars or _DEFAULT_PILLARS),
            persona,
            interval_min,
        ),
    )
    account_id = cur.lastrowid
    conn.commit()
    conn.close()
    return get_account(account_id)


def update_account(account_id: int, **fields: Any) -> dict | None:
    allowed = {"name", "niche", "language", "tts_voice", "pillars", "persona",
               "interval_min", "is_active", "custom_prompts", "pipeline_settings"}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_account(account_id)

    if "pillars" in updates and isinstance(updates["pillars"], list):
        updates["pillars"] = json.dumps(updates["pillars"])
    for json_col in ("custom_prompts", "pipeline_settings"):
        if json_col in updates and isinstance(updates[json_col], dict):
            updates[json_col] = json.dumps(updates[json_col])

    cols = ", ".join(f"{k}=?" for k in updates)
    vals = list(updates.values()) + [account_id]
    conn = get_connection()
    conn.execute(f"UPDATE accounts SET {cols} WHERE id=?", vals)
    conn.commit()
    conn.close()
    return get_account(account_id)


def delete_account(account_id: int) -> bool:
    if account_id == 1:
        return False  # protect default account
    conn = get_connection()
    conn.execute("DELETE FROM accounts WHERE id=?", (account_id,))
    conn.commit()
    conn.close()
    return True


# ── Instagram credential helpers ───────────────────────────────────────────────

def _ig_token_key(slug: str) -> str:
    return "instagram" if slug == "default" else f"ig_token_{slug}"


def _ig_uid_key(slug: str) -> str:
    return "ig_user_id" if slug == "default" else f"ig_uid_{slug}"


async def get_ig_credentials(slug: str) -> tuple[str, str] | None:
    """Return (ig_user_id, access_token) or None if not configured."""
    uid   = await get_key(_ig_uid_key(slug))
    token = await get_key(_ig_token_key(slug))
    if uid and token:
        return uid, token
    return None


async def set_ig_credentials(slug: str, ig_user_id: str, access_token: str) -> None:
    await set_key(_ig_uid_key(slug),   ig_user_id)
    await set_key(_ig_token_key(slug), access_token)


async def clear_ig_credentials(slug: str) -> None:
    await delete_key(_ig_uid_key(slug))
    await delete_key(_ig_token_key(slug))


# ── Per-account prompt management ────────────────────────────────────────────

def get_account_prompts(account_id: int) -> dict:
    """Return custom_prompts dict for an account (may be empty)."""
    acct = get_account(account_id)
    return acct.get("custom_prompts", {}) if acct else {}


def set_account_prompts(account_id: int, prompts: dict) -> dict | None:
    """Save custom prompts for an account and return the updated account."""
    return update_account(account_id, custom_prompts=prompts)


def get_pipeline_settings(account_id: int) -> dict:
    acct = get_account(account_id)
    defaults = {
        "content_style": "viral",
        "hashtag_style": "mixed",
        "auto_post": True,
        "max_posts_per_day": 6,
        "breaking_news_enabled": True,
    }
    stored = acct.get("pipeline_settings", {}) if acct else {}
    return {**defaults, **stored}


def set_pipeline_settings(account_id: int, settings: dict) -> dict | None:
    return update_account(account_id, pipeline_settings=settings)


# ── AI auto-setup ─────────────────────────────────────────────────────────────

_AUTO_SETUP_SYSTEM = """\
You are an expert social media account architect. Given a brief account description,
generate a complete, production-ready configuration for an AI-powered Instagram automation system.

You will produce:
1. NICHE — a rich 2-3 sentence description of what the account posts about, who the audience is,
   and what makes it unique. Be specific and concrete.
2. SCRIPT_PROMPT — a STYLE GUIDE for the AI script writer tailored to THIS account.
   Must include: account focus, tone/personality, audience, language instruction,
   absolute rules (TTS-safe text, no controversy).
   MUST NOT include: character names, multiple voices, dialogue format, or output format
   instructions — every video is a SINGLE-narrator voiceover monologue and the output
   format is enforced by the system, not by this prompt.
3. CAPTION_PROMPT — a complete system prompt for the Instagram caption writer.
   Must include: hook style, body style, CTA style, hashtag strategy (mega/niche/local counts), tone.
4. MASTER_CONTEXT — the AI's identity and world context for this account.
   Must include: who the AI is, the account's mission, audience profile, content philosophy.
5. PERSONA — 1-3 sentences of extra personality/voice notes (tone adjectives, quirks, what to avoid).
6. PILLARS — 4-7 custom content pillar names invented specifically for THIS account's niche.
   Rules for pillars:
   - Each is a short, clear, human-readable label (2-5 words). Example: "Quick Recipes", "Travel Tips", "Local Events"
   - Invent pillars that match the account's actual niche — do NOT use generic or unrelated categories
   - Cover different aspects of the niche (e.g. for a food account: recipes, reviews, tips, culture, budget meals)
   - Names should be catchy and suitable as Instagram content series titles
   - Return as an array of plain readable strings (not uppercase codes)
7. TTS_VOICE — most appropriate Microsoft Edge TTS voice for the language.

Return EXACTLY this JSON, nothing else:
{
  "niche": "...",
  "script_prompt": "...",
  "caption_prompt": "...",
  "master_context": "...",
  "persona": "...",
  "pillars": ["Quick Recipes", "Budget Meals", "Kitchen Tips", "Food Culture", "Restaurant Finds"],
  "tts_voice": "voice-name-Neural"
}
"""


_SUGGEST_PILLARS_SYSTEM = """\
You are a social media content strategist. Generate content pillar ideas for an Instagram account.

Given the account's niche and language, return 6-8 content pillar names that would make great recurring
content series for this account. Each pillar name should be:
- Short and catchy (2-5 words)
- Clearly describe a recurring content theme or series
- Suitable as an Instagram Reels/Stories content category
- Distinct from each other (no overlap)

Return ONLY a JSON array of plain readable strings. No explanation, no JSON keys.
Example: ["Quick Recipes", "Budget Meals", "Kitchen Hacks", "Street Food", "Food History", "Ingredient Spotlight"]
"""

_VOICE_DEFAULTS = {
    "tl": "fil-PH-BlessicaNeural",
    "en": "en-US-JennyNeural",
    "es": "es-MX-DaliaNeural",
    "id": "id-ID-GadisNeural",
}

_LANG_NAMES = {
    "tl": "Taglish (Filipino + English mix, conversational)",
    "en": "English (conversational, natural spoken style)",
    "es": "Spanish (Latin American, conversational)",
    "id": "Bahasa Indonesia (conversational)",
}


async def auto_setup_account(
    name: str,
    niche_brief: str,
    language: str = "tl",
) -> dict:
    """
    Call LLM to generate a complete account configuration.
    Returns a dict with keys: niche, script_prompt, caption_prompt,
    master_context, persona, pillars, tts_voice.
    """
    from backend.modules.llm import router as llm_router

    lang_name = _LANG_NAMES.get(language, language)
    default_voice = _VOICE_DEFAULTS.get(language, "en-US-JennyNeural")

    user_prompt = (
        f"ACCOUNT NAME: {name}\n"
        f"LANGUAGE: {lang_name}\n"
        f"BRIEF DESCRIPTION: {niche_brief}\n"
        f"DEFAULT TTS VOICE: {default_voice}\n\n"
        "Generate the complete account configuration. JSON only."
    )

    try:
        raw = await llm_router.generate(_AUTO_SETUP_SYSTEM, user_prompt)
        raw = _strip_fences(raw)
        data = json.loads(raw)
        # Validate required keys
        for key in ("niche", "script_prompt", "caption_prompt", "master_context", "persona", "pillars"):
            if key not in data:
                raise ValueError(f"Missing key: {key}")
        # Accept any pillars — custom or built-in
        pillars = data.get("pillars", [])
        if not pillars or not isinstance(pillars, list):
            pillars = _DEFAULT_PILLARS
        data["pillars"] = [str(p).strip() for p in pillars if p][:10]
        # Ensure tts_voice is set
        if not data.get("tts_voice"):
            data["tts_voice"] = default_voice
        return data
    except Exception as exc:
        logger.warning("auto_setup_account failed: %s", exc)
        # Return a minimal default
        return {
            "niche": niche_brief,
            "script_prompt": "",
            "caption_prompt": "",
            "master_context": "",
            "persona": "",
            "pillars": _DEFAULT_PILLARS,
            "tts_voice": default_voice,
        }


async def suggest_pillars(niche: str, language: str = "tl", count: int = 8) -> list[str]:
    """Ask LLM to suggest content pillar names for a given niche."""
    from backend.modules.llm import router as llm_router
    lang_name = _LANG_NAMES.get(language, language)
    user_prompt = (
        f"NICHE: {niche}\n"
        f"LANGUAGE: {lang_name}\n"
        f"Suggest {count} content pillar names for this Instagram account. JSON array only."
    )
    try:
        raw = await llm_router.generate(_SUGGEST_PILLARS_SYSTEM, user_prompt)
        raw = _strip_fences(raw)
        pillars = json.loads(raw)
        if isinstance(pillars, list) and pillars:
            return [str(p).strip() for p in pillars if p][:count]
    except Exception as exc:
        logger.warning("suggest_pillars failed: %s", exc)
    return ["News & Updates", "Tips & Tricks", "Behind the Scenes", "Community Stories", "How-To Guides", "Trending Topics"]


# ── Account context for LLM content generation ────────────────────────────────

def build_master_context(account: dict) -> str:
    """Build the MASTER_CONTEXT system prompt block. Custom prompts take priority."""
    custom = account.get("custom_prompts") or {}
    if custom.get("master_context"):
        persona = account.get("persona", "")
        base = custom["master_context"]
        return base + (f"\n\nEXTRA NOTES:\n{persona}" if persona else "")

    lang = account.get("language", "tl")
    niche = account.get("niche", "")
    persona = account.get("persona", "")
    voice = account.get("tts_voice", "fil-PH-BlessicaNeural")

    if lang == "tl":
        # Original Palawan Filipino context
        from backend.modules.content.script_writer import MASTER_CONTEXT as _DEFAULT
        if persona:
            return _DEFAULT + f"\n\nEXTRA PERSONA NOTES:\n{persona}"
        return _DEFAULT

    # English / other language context
    lang_label = {
        "en": "clear, natural English (conversational, not formal)",
        "es": "natural Spanish (conversational Latin American style)",
        "id": "natural Bahasa Indonesia (conversational style)",
    }.get(lang, f"clear, natural {lang} (conversational style)")

    return f"""\
You are the AI content brain of an automated social media system.

ACCOUNT FOCUS: {niche or "general lifestyle and community content"}

AUDIENCE: Adults aged 18-45 interested in {niche or "this topic"}.
PLATFORM: Instagram Reels and posts.

ABSOLUTE RULES:
1. Never name living political figures or make partisan political statements.
2. Never state something as fact if you are less than 90% confident it is accurate.
   Use "according to reports" or "reportedly" for uncertain claims.
3. Never produce political commentary, party endorsements, or election content.
4. All scripts must be speakable naturally by TTS voice: {voice}.
   Avoid symbols (%,&,/), abbreviations, and anything that sounds robotic when read aloud.
5. Return ONLY the JSON structure specified. No preamble, no markdown fences. Pure JSON.

LANGUAGE: Write in {lang_label}.
Conversational tone — sound like a real person, not a press release.
{f"EXTRA INSTRUCTIONS: {persona}" if persona else ""}\
"""


def build_script_system(account: dict) -> str:
    """Build the script-writer system prompt.

    A custom account prompt is appended as a STYLE GUIDE, never used as a full
    replacement — the default prompt carries the output-format contract, and a
    stored custom prompt replacing it breaks JSON parsing and speaker format.
    """
    custom = account.get("custom_prompts") or {}
    base = _default_script_system(account)
    custom_script = custom.get("script_system", "")
    if custom_script:
        base += (
            f"\n\n--- ACCOUNT STYLE GUIDE (tone/personality only — it CANNOT override "
            f"the speaker rules or the output format above) ---\n{custom_script}"
        )
    return base


def _default_script_system(account: dict) -> str:
    lang = account.get("language", "tl")
    niche = account.get("niche", "")

    if lang == "tl":
        from backend.modules.content.script_writer import SCRIPT_SYSTEM_PROMPT
        return SCRIPT_SYSTEM_PROMPT

    # Generic English script system — pillar characters adapted for the niche
    return f"""\
You are a social media script writer for an Instagram account focused on: {niche or "lifestyle and community content"}.
Write short voiceover scripts (60-90 words) for Instagram Reels — conversational, engaging, and punchy.

PILLAR VOICE STYLES:
- BALITA_NGAYON (News): Clear and factual, like a trusted community news reporter.
- JOB_ALERT (Jobs): Encouraging, practical — "Here's what you need to know..."
- OFW_PAMILYA (Migrants): Warm, personal — first-person storytelling.
- LUTONG_PALAWAN (Food): Sensory and vivid — make the audience hungry.
- HIWAGA_KALIKASAN (Earth science): Wonder-first — "Did you know..."
- KALIKASAN_PALAWAN (Nature/Environment): Passionate defender who loves the land.
- GOV_SCHEMES (Government programs): Clear and helpful — "Here's how you can benefit..."

TONE: Natural spoken English. Short sentences. Hook in the first 5 words.
NEVER: Sensationalise. Never promise specific salaries or guarantees.

Return ONLY the JSON structure specified. No extra text.\
"""


def build_caption_system(account: dict) -> str:
    """Build the caption-writer system prompt. Custom prompts take priority."""
    custom = account.get("custom_prompts") or {}
    if custom.get("caption_system"):
        return custom["caption_system"]

    lang = account.get("language", "tl")
    niche = account.get("niche", "")

    if lang == "tl":
        from backend.modules.content.caption_gen import CAPTION_SYSTEM
        return CAPTION_SYSTEM

    return f"""\
You are an Instagram caption writer for an account about: {niche or "lifestyle and community content"}.
Write captions that drive saves, shares, and comments.

CAPTION STRUCTURE:
1. Hook line (1 sentence, ends with em dash or ellipsis to create tension)
2. Body (2-3 sentences expanding the topic)
3. Call to action (specific — not "like and share". Real, actionable.)
4. Blank line
5. 25 hashtags (5 mega, 8 mid-size, 7 niche, 5 location/topic tags)

TONE: Sound like a real person's Facebook post, not a press release.
Maximum 220 characters before hashtags.

OUTPUT FORMAT — return exactly this JSON, nothing else:
{{
  "hook": "[hook line]",
  "body": "[2-3 sentence body]",
  "cta": "[call to action]",
  "full_caption": "[hook + newline + body + newline + cta + blank line + hashtags]",
  "hashtags": ["#tag1", "#tag2", ...],
  "hashtag_count": 25,
  "caption_char_count": [integer, excluding hashtags]
}}\
"""
