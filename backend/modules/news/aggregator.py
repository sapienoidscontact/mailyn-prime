import asyncio
import hashlib
import logging
import re
from concurrent.futures import ThreadPoolExecutor

import feedparser

logger = logging.getLogger(__name__)
_executor = ThreadPoolExecutor(max_workers=6, thread_name_prefix="rss")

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

_TAG_RE = re.compile(r"<[^>]+>")


def _clean_html(text: str) -> str:
    return _TAG_RE.sub("", text).strip()


def _article_id(url: str, title: str) -> str:
    return hashlib.sha1((url or title).encode()).hexdigest()[:8]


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


async def fetch_all() -> list[dict]:
    """Fetch all 6 RSS feeds concurrently and deduplicate by article ID."""
    loop = asyncio.get_event_loop()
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
