import json
import logging
from backend.modules.llm import router as llm_router
from backend.utils import strip_fences as _strip_fences

logger = logging.getLogger(__name__)

# ── System Prompt ─────────────────────────────────────────────────────────────

CAPTION_SYSTEM = """\
You are an Instagram caption writer for a Filipino community creator in Palawan.
You write captions that accompany Reels — the text that appears in the post below
the video. Your captions drive saves, shares, and comments.

CAPTION STRUCTURE — always this exact order:
1. Hook line (1 sentence, Taglish, ends with em dash or ellipsis to create tension)
2. Body (2-3 sentences expanding the Reel topic in plain language)
3. Call to action (1 sentence — specific, not generic. Not "like and share". Real action.)
4. Blank line
5. Hashtags (25 total — in the specific ratio below)

CALL TO ACTION EXAMPLES BY PILLAR:
- BALITA_NGAYON: "I-save ito para maibahagi sa iyong pamilya."
- JOB_ALERT: "I-screenshot at i-share sa mga naghahanap ng trabaho!"
- OFW_PAMILYA: "Kung OFW ka o may mahal kang OFW — i-tag sila dito."
- LUTONG_PALAWAN: "Subukan mo ito ngayong weekend at i-tag kami!"
- HIWAGA_KALIKASAN: "Comment ng PALAWAN kung proud kang Palaweño!"
- KALIKASAN_PALAWAN: "Ano ang magagawa natin para sa ating kalikasan? Comment below."
- GOV_SCHEMES: "I-share ito — baka may kakilala kang makinabang."

HASHTAG RATIO (25 total):
- 5 mega tags (1M+ posts): #Philippines #Palawan #PinoyLife #OFW #Filipino
- 8 mid tags (100K-999K): pillar-specific — vary these, never repeat same set
- 7 niche tags (10K-99K): hyper-specific to the topic
- 5 local tags: #PuertoPrincesa #PuertoPrincesaCity #Palaweño #PalawanLife #LastFrontier

MID TAG POOL BY PILLAR (rotate these — never use same 8 twice in one week):
BALITA: #PinoyNews #BalitaPhilippines #PHnews #NewsPhilippines #TrendingPH
JOB_ALERT: #JobsPhilippines #HiringNow #PHjobs #OFWReturnees #TESDAFree #GovernmentJobs
OFW: #OFWLife #OFWStories #PinayOFW #Balikbayan #OFWPamilya #OFWSaudi
FOOD: #PinoyFood #LutongBahay #FilipinoCuisine #PalawanFood #SarapNito #PinoyKain
EARTH: #PhilippinesNature #RingOfFire #Philippines #SciencePH #EarthScience
NATURE: #SavePalawan #PalawanNature #ProtectPalawan #EcoPhilippines #KalikasanPH
GOV: #GovernmentScholarship #OWWAbenefits #4Ps #CHEDscholars #TESDAcourses

TONE RULE: Captions should sound like a Facebook post from a real person,
not a press release. Contractions, em dashes, ellipsis — use them.
Maximum caption length: 220 characters before hashtags (Instagram truncates at ~220).

OUTPUT FORMAT — return exactly this JSON, nothing else:
{
  "hook": "[hook line]",
  "body": "[2-3 sentence body]",
  "cta": "[call to action]",
  "full_caption": "[hook + newline + body + newline + cta + blank line + hashtags]",
  "hashtags": ["#tag1", "#tag2", ...],
  "hashtag_count": 25,
  "caption_char_count": [integer, excluding hashtags]
}\
"""

# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_user_prompt(
    pillar: str,
    verified_script: str,
    topic: str,
    recent_hashtags: list[str],
) -> str:
    # Truncate script to ~400 chars so Groq's 8192-token context isn't exceeded
    script_snippet = (verified_script or "")[:400]
    if len(verified_script or "") > 400:
        script_snippet += "…"
    # Limit recent hashtags to 15 to keep payload small
    recent = ", ".join((recent_hashtags or [])[:15]) or "none"
    return (
        f"PILLAR: {pillar}\n"
        f"VERIFIED_SCRIPT: {script_snippet}\n"
        f"TOPIC: {topic}\n"
        f"RECENT_HASHTAGS_USED: {recent}\n\n"
        "Generate caption now. Return JSON only."
    )




def _validate(data: dict) -> bool:
    tags = data.get("hashtags", [])
    return (
        isinstance(data.get("hook"), str) and len(data["hook"]) > 0
        and isinstance(data.get("body"), str) and len(data["body"]) > 0
        and isinstance(data.get("cta"), str) and len(data["cta"]) > 0
        and isinstance(data.get("full_caption"), str)
        and isinstance(tags, list) and len(tags) >= 20
        and isinstance(data.get("caption_char_count"), int)
    )


def get_recent_hashtags(days: int = 7) -> list[str]:
    """Pull hashtag sets used in the past N days from the task log."""
    try:
        from backend.database import get_connection
        conn = get_connection()
        rows = conn.execute(
            "SELECT result_json FROM tasks WHERE status = 'done'"
            " AND created_at >= datetime('now', ?)"
            " ORDER BY created_at DESC LIMIT 20",
            (f"-{days} days",),
        ).fetchall()
        conn.close()
        tags: list[str] = []
        for row in rows:
            if not row["result_json"]:
                continue
            try:
                data = json.loads(row["result_json"])
                caption = data.get("caption", {})
                tags.extend(caption.get("hashtags", []))
            except (json.JSONDecodeError, AttributeError):
                continue
        return list(dict.fromkeys(tags))  # deduplicate, preserve order
    except Exception as exc:
        logger.warning("get_recent_hashtags error=%s", exc)
        return []


# ── Public API ────────────────────────────────────────────────────────────────

async def generate_caption(
    pillar: str,
    verified_script: str,
    topic: str,
    recent_hashtags: list[str] | None = None,
    max_retries: int = 3,
    account: dict | None = None,
) -> dict:
    """Pass 3: generate Instagram caption with 25 hashtags from a verified script."""
    if recent_hashtags is None:
        recent_hashtags = get_recent_hashtags()

    if account:
        from backend.modules.accounts.manager import build_caption_system
        caption_system = build_caption_system(account)
    else:
        caption_system = CAPTION_SYSTEM

    user_prompt = _build_user_prompt(pillar, verified_script, topic, recent_hashtags)

    for attempt in range(1, max_retries + 1):
        raw = await llm_router.generate(caption_system, user_prompt)
        raw = _strip_fences(raw)

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            logger.warning("caption_gen attempt=%d json_error=%s", attempt, exc)
            user_prompt += "\n\nPrevious response was not valid JSON. Return pure JSON only."
            continue

        if not _validate(data):
            tag_count = len(data.get("hashtags", []))
            logger.warning(
                "caption_gen attempt=%d invalid tag_count=%d has_hook=%s",
                attempt, tag_count, bool(data.get("hook")),
            )
            user_prompt += (
                f"\n\nPrevious output invalid: got {tag_count} hashtags, need exactly 25."
                " Return the exact JSON schema. No extra text."
            )
            continue

        logger.info("caption_gen pillar=%s chars=%d attempt=%d", pillar, data["caption_char_count"], attempt)
        return data

    raise RuntimeError(f"Caption generation failed after {max_retries} attempts for pillar={pillar}")
