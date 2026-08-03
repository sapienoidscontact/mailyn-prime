"""
Research context builder — gathers REAL information for script generation.

The script LLM is only as informative as the material it is given. This module
assembles a grounding block from free, commercially-usable sources:

  1. Google News RSS (via aggregator) — timely articles: title + summary
  2. Wikipedia MediaWiki API           — evergreen background facts (no key,
     facts are not copyrightable; used as LLM grounding, not verbatim copy)

Both sources are best-effort: any failure degrades to a smaller context rather
than raising. An empty string means "no research available" — the caller
decides how to handle that (the script prompt falls back to the LLM's own
well-established knowledge with an explicit instruction to stay factual).
"""
import asyncio
import html
import logging
import re

import httpx

logger = logging.getLogger(__name__)

# Wikipedia asks API clients to identify themselves
_WIKI_HEADERS = {"User-Agent": "PalawanCreator/1.0 (content research; contact: local desktop app)"}
_WIKI_API = "https://en.wikipedia.org/w/api.php"

# Keep the research block bounded so it never crowds out the script instructions
_MAX_NEWS_CHARS = 3500
_MAX_WIKI_CHARS = 2500


async def _wikipedia_extract(topic: str) -> str:
    """Search Wikipedia for the topic and return a plain-text extract ('' on failure)."""
    if not topic.strip():
        return ""
    try:
        async with httpx.AsyncClient(timeout=12, headers=_WIKI_HEADERS) as client:
            # 1. Find the best-matching article
            r = await client.get(_WIKI_API, params={
                "action": "query", "list": "search", "srsearch": topic,
                "srlimit": 5, "format": "json",
            })
            r.raise_for_status()
            hits = r.json().get("query", {}).get("search", [])
            # Skip entertainment/disambiguation articles that happen to share the
            # topic's name (e.g. "black hole" matching "The Black Hole (1979 film)")
            _bad_re = re.compile(
                r"\([^)]*\b(film|tv|series|album|song|band|game|comics|novel|"
                r"soundtrack|miniseries)\b[^)]*\)|disambiguation",
                re.IGNORECASE,
            )
            title = next(
                (h["title"] for h in hits if not _bad_re.search(h["title"])),
                None,
            )
            if not title:
                return ""

            # 2. Pull a plain-text extract of that article
            r = await client.get(_WIKI_API, params={
                "action": "query", "prop": "extracts", "explaintext": 1,
                "exchars": _MAX_WIKI_CHARS, "titles": title,
                "redirects": 1, "format": "json",
            })
            r.raise_for_status()
            pages = r.json().get("query", {}).get("pages", {})
            for page in pages.values():
                extract = (page.get("extract") or "").strip()
                if extract:
                    logger.info("wikipedia extract title=%r chars=%d", title, len(extract))
                    return f"[Wikipedia: {title}]\n{extract}"
    except Exception as exc:
        logger.warning("wikipedia lookup failed for %r: %s", topic, exc)
    return ""


def _format_news(articles: list[dict]) -> str:
    """Format articles as bullet lines, skipping summaries that just repeat the title."""
    lines: list[str] = []
    total = 0
    for a in articles:
        title = html.unescape(a.get("title", "")).strip()
        summary = " ".join(html.unescape(a.get("summary", "")).split())
        if not title:
            continue
        # Google News summaries are often the title repeated (plus source name) — drop those
        if (
            summary
            and not summary.lower().startswith(title.lower()[:40])
            and len(summary) > len(title) + 20
        ):
            line = f"• {title} — {summary}"
        else:
            line = f"• {title}"
        if total + len(line) > _MAX_NEWS_CHARS:
            break
        lines.append(line)
        total += len(line)
    return "\n".join(lines)


async def build_research_context(pillar: str, topic: str) -> str:
    """
    Return a research block for the script prompt, or '' if nothing was found.

    Fetches news (topic-targeted first) and Wikipedia background concurrently.
    """
    from backend.modules.news.aggregator import fetch_context_for_pillar

    news_task = fetch_context_for_pillar(pillar, max_results=8, topic=topic)
    wiki_task = _wikipedia_extract(topic)
    articles, wiki = await asyncio.gather(news_task, wiki_task, return_exceptions=True)

    if isinstance(articles, Exception):
        logger.warning("news fetch failed: %s", articles)
        articles = []
    if isinstance(wiki, Exception):
        logger.warning("wikipedia fetch failed: %s", wiki)
        wiki = ""

    sections: list[str] = []
    news_block = _format_news(articles)
    if news_block:
        sections.append(f"=== RECENT NEWS REPORTS ===\n{news_block}")
    if wiki:
        sections.append(f"=== BACKGROUND KNOWLEDGE ===\n{wiki}")

    context = "\n\n".join(sections)
    logger.info(
        "research_context pillar=%s topic=%r news_chars=%d wiki_chars=%d",
        pillar, topic, len(news_block), len(wiki),
    )
    return context
