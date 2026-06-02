import asyncio
import atexit
import hashlib
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote_plus

import feedparser

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=6, thread_name_prefix="rss")
# Ensure threads are released on process exit (covers both normal exit and Ctrl-C).
atexit.register(_executor.shutdown, wait=False)

MAX_PER_FEED = 5

RSS_FEEDS = [
    {
        "name": "Palawan Province",
        "url": "https://news.google.com/rss/search?q=palawan+province&hl=en-PH&gl=PH&ceid=PH:en",
    },
    {
        "name": "Puerto Princesa",
        "url": "https://news.google.com/rss/search?q=puerto+princesa+city&hl=en-PH&gl=PH&ceid=PH:en",
    },
    {
        "name": "OFW Overseas Workers",
        "url": "https://news.google.com/rss/search?q=OFW+overseas+Filipino+workers&hl=en-PH&gl=PH&ceid=PH:en",
    },
    {
        "name": "Gov Programs TESDA OWWA",
        "url": "https://news.google.com/rss/search?q=TESDA+OWWA+4Ps+CHED+scholarship+philippines&hl=en-PH&gl=PH&ceid=PH:en",
    },
    {
        "name": "Philippine Environment",
        "url": "https://news.google.com/rss/search?q=philippines+environment+conservation+coral+reef&hl=en-PH&gl=PH&ceid=PH:en",
    },
    {
        "name": "Philippines Jobs Hiring",
        "url": "https://news.google.com/rss/search?q=philippines+jobs+hiring+DOLE+employment&hl=en-PH&gl=PH&ceid=PH:en",
    },
]

# Per-pillar targeted search feeds for the Video Studio
_PILLAR_FEEDS = {
    "BALITA_NGAYON": [
        "https://news.google.com/rss/search?q=palawan+news+today&hl=en-PH&gl=PH&ceid=PH:en",
        "https://news.google.com/rss/search?q=puerto+princesa+latest&hl=en-PH&gl=PH&ceid=PH:en",
    ],
    "JOB_ALERT": [
        "https://news.google.com/rss/search?q=philippines+jobs+hiring+2026+DOLE&hl=en-PH&gl=PH&ceid=PH:en",
        "https://news.google.com/rss/search?q=TESDA+free+training+philippines+2026&hl=en-PH&gl=PH&ceid=PH:en",
    ],
    "OFW_PAMILYA": [
        "https://news.google.com/rss/search?q=OFW+philippines+news+2026&hl=en-PH&gl=PH&ceid=PH:en",
        "https://news.google.com/rss/search?q=OWWA+overseas+Filipino+workers+benefits&hl=en-PH&gl=PH&ceid=PH:en",
    ],
    "LUTONG_PALAWAN": [
        "https://news.google.com/rss/search?q=filipino+food+trending+recipe+2026&hl=en-PH&gl=PH&ceid=PH:en",
        "https://news.google.com/rss/search?q=palawan+cuisine+food+viral&hl=en-PH&gl=PH&ceid=PH:en",
    ],
    "HIWAGA_KALIKASAN": [
        "https://news.google.com/rss/search?q=palawan+wildlife+nature+discovery&hl=en-PH&gl=PH&ceid=PH:en",
        "https://news.google.com/rss/search?q=philippines+nature+science+biodiversity&hl=en-PH&gl=PH&ceid=PH:en",
    ],
    "KALIKASAN_PALAWAN": [
        "https://news.google.com/rss/search?q=palawan+environment+conservation+El+Nido&hl=en-PH&gl=PH&ceid=PH:en",
        "https://news.google.com/rss/search?q=philippines+coral+reef+ocean+pollution&hl=en-PH&gl=PH&ceid=PH:en",
    ],
    "GOV_SCHEMES": [
        "https://news.google.com/rss/search?q=philippines+government+program+benefits+2026&hl=en-PH&gl=PH&ceid=PH:en",
        "https://news.google.com/rss/search?q=4Ps+SSS+Philhealth+CHED+scholarship+Philippines&hl=en-PH&gl=PH&ceid=PH:en",
    ],
}

_TAG_RE = re.compile(r"<[^>]+>")


def _clean_html(text: str) -> str:
    return _TAG_RE.sub("", text).strip()


def _article_id(url: str, title: str) -> str:
    # MD5 is fine here — this is a dedup key, not a security hash.
    return hashlib.md5((url or title).encode()).hexdigest()[:8]


def _fetch_feed(feed: dict) -> list[dict]:
    try:
        parsed = feedparser.parse(feed["url"])
        articles = []
        for entry in parsed.entries[:MAX_PER_FEED]:
            title = _clean_html(entry.get("title", "")).strip()
            if not title:
                continue
            raw_summary = entry.get("summary", entry.get("description", ""))
            summary = _clean_html(raw_summary)[:600]
            url = entry.get("link", "")
            articles.append(
                {
                    "id": _article_id(url, title),
                    "title": title,
                    "summary": summary,
                    "source": feed["name"],
                    "url": url,
                    "published_at": entry.get("published", ""),
                }
            )
        return articles
    except Exception as exc:
        logger.warning("rss_fetch source=%s error=%s", feed["name"], exc)
        return []


async def fetch_for_pillar(pillar: str, max_results: int = 8) -> list[str]:
    """
    Fetch recent news headlines for a specific pillar using targeted Google News RSS.
    Returns plain headline strings, newest first.
    """
    urls = _PILLAR_FEEDS.get(pillar, [])
    if not urls:
        # Custom pillar: build a Google News search from the pillar name
        query = pillar.replace("_", " ").lower().strip()
        encoded = quote_plus(query)
        urls = [f"https://news.google.com/rss/search?q={encoded}&hl=en-PH&gl=PH&ceid=PH:en"]
    loop = asyncio.get_running_loop()
    fake_feeds = [{"name": pillar, "url": u} for u in urls]
    batches = await asyncio.gather(
        *[loop.run_in_executor(_executor, _fetch_feed, f) for f in fake_feeds]
    )
    seen: set[str] = set()
    headlines: list[str] = []
    for batch in batches:
        for article in batch:
            title = article["title"]
            if title not in seen:
                seen.add(title)
                # Strip the " - Source Name" suffix Google News appends
                clean = re.sub(r"\s*[-–]\s*\S+\s*$", "", title).strip()
                headlines.append(clean or title)
    logger.info("fetch_for_pillar pillar=%s headlines=%d", pillar, len(headlines))
    return headlines[:max_results]


async def fetch_all() -> list[dict]:
    """Fetch all 6 RSS feeds concurrently and deduplicate by article ID."""
    loop = asyncio.get_running_loop()
    batches = await asyncio.gather(
        *[loop.run_in_executor(_executor, _fetch_feed, f) for f in RSS_FEEDS]
    )
    seen: set[str] = set()
    articles: list[dict] = []
    for batch in batches:
        for article in batch:
            if article["id"] not in seen:
                seen.add(article["id"])
                articles.append(article)
    logger.info("aggregator total=%d articles feeds=%d", len(articles), len(RSS_FEEDS))
    return articles
