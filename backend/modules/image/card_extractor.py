"""
Extracts headline, bullet points, background prompt, pillar, and a full
AI-written Instagram caption from a news article — single LLM call.
"""
import json
import logging
from backend.modules.llm import router as llm_router
from backend.utils import strip_fences as _strip_fences

logger = logging.getLogger(__name__)

SYSTEM = """\
You are a social media content editor. Given a news article, produce everything
needed for a news card image post — in a single response.

OUTPUT FIELDS:

1. HEADLINE — 4-7 words, ALL CAPS, punchy and emotional. NOT a copy of the title.
2. BULLETS — exactly 3-4 key facts, each max 8 words. Most important fact first.
3. BG_PROMPT — 6-8 words English describing the ideal background photo (photographic scene, not abstract).
4. PILLAR — a short content category label that best fits the article (e.g. "Breaking News", "Tech", "Health", "Finance", "Environment"). Invent one if needed.
5. CAPTION — full Instagram caption structured as:
   - Hook: 1 punchy sentence ending with "—" or "..." to create tension
   - Body: 2-3 sentences rewriting the news as a human story with key facts
   - Source mention: "📌 Source: [source name]" on its own line
   - CTA: 1 specific call to action (not generic "like and share")
   - Blank line
   - 20-25 hashtags in one block

   Tone: conversational, not a press release. Max 220 characters before the hashtags.

OUTPUT FORMAT — return exactly this JSON, nothing else:
{
  "headline": "MAJOR EARTHQUAKE STRIKES REGION",
  "bullets": [
    "6.2 magnitude recorded",
    "No tsunami warning issued",
    "Minor structural damage reported",
    "Authorities urge residents to stay alert"
  ],
  "bg_prompt": "earthquake aftermath dramatic aerial photography urban destruction",
  "pillar": "Breaking News",
  "caption": "The ground shook and people stopped everything they were doing...\\n\\nA 6.2 magnitude earthquake struck the region today, with no tsunami warning issued and only minor damage reported. Authorities are asking residents to stay alert for aftershocks and check on vulnerable neighbors.\\n\\n📌 Source: Regional News Network\\n\\nSave this and share it with someone who needs to know.\\n\\n#earthquake #breakingnews #reels #viral #fyp #trending #naturaldisaster #safety #news #factcheck #informative #mustwatch #currentevents #worldnews #stayinformed #alert #community #awareness #share #follow"
}\
"""




async def extract_card_content(
    title: str,
    summary: str,
    source: str = "",
    pillar: str | None = None,
    language: str = "tl",
    account: dict | None = None,
) -> dict:
    """Extract card content + write Instagram caption from article data."""
    pillar_hint = f"\nForce pillar to: {pillar}" if pillar else ""
    source_hint = f"\nArticle source: {source}" if source else ""

    # Use per-account caption system prompt if available
    if account:
        custom_caption = (account.get("custom_prompts") or {}).get("caption_system", "")
        system = custom_caption if custom_caption else SYSTEM
        master_ctx = (account.get("custom_prompts") or {}).get("master_context", "")
        if master_ctx:
            system = f"ACCOUNT CONTEXT:\n{master_ctx}\n\n" + system
    else:
        system = SYSTEM

    if language and language != "en":
        lang_names = {"tl": "Filipino/Taglish", "es": "Spanish", "id": "Indonesian (Bahasa)"}
        lang_name = lang_names.get(language, language.upper())
        system += (
            f"\n\nLANGUAGE: Write ALL output fields (headline, bullets, caption) in {lang_name}."
        )

    user_prompt = (
        f"TITLE: {title}\n"
        f"SUMMARY: {summary[:900]}"
        f"{source_hint}"
        f"{pillar_hint}\n\n"
        "Extract all card content and write the caption now. JSON only."
    )

    for attempt in range(1, 4):
        raw = await llm_router.generate(system, user_prompt)
        raw = _strip_fences(raw)
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            user_prompt += "\n\nPrevious response was not valid JSON. Return pure JSON only."
            continue

        if not data.get("headline") or not isinstance(data.get("bullets"), list):
            user_prompt += "\n\nMissing headline or bullets. Follow the JSON schema exactly."
            continue

        if pillar:
            data["pillar"] = pillar

        data["bullets"] = [b for b in data["bullets"] if b][:4]

        # Ensure source appears in caption if missing
        caption = data.get("caption", "")
        if source and source not in caption:
            data["caption"] = caption.replace(
                "📌 Source:", f"📌 Source: {source}\n\n📌 Source:"
            ).replace(
                "\n\n📌 Source:\n\n📌 Source:", f"\n\n📌 Source: {source}"
            ) if "📌 Source:" not in caption else caption
            if "📌 Source:" not in data["caption"]:
                data["caption"] = caption + f"\n\n📌 Source: {source}"

        logger.info(
            "card extract headline=%r bullets=%d caption_len=%d",
            data["headline"], len(data["bullets"]), len(data.get("caption", "")),
        )
        return data

    # Fallback
    fallback_caption = (
        f"{title}\n\n{summary[:200]}\n\n"
        f"{'📌 Source: ' + source + chr(10) + chr(10) if source else ''}"
        "#reels #viral #fyp #trending #news #informative #breakingnews #mustwatch"
    )
    return {
        "headline": title[:50].upper(),
        "bullets": [summary[:100]] if summary else ["Read the full article for details."],
        "bg_prompt": f"news event dramatic cinematic photography {title[:40]}",
        "pillar": pillar or "News",
        "caption": fallback_caption,
    }
