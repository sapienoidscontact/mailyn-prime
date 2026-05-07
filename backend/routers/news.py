from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.modules.news.aggregator import fetch_all
from backend.modules.news.scorer import score_articles

router = APIRouter(prefix="/api/news", tags=["news"])


class ArticleList(BaseModel):
    articles: list[dict]


@router.get("/feed")
async def get_feed():
    """Fetch latest articles from all 6 RSS feeds."""
    try:
        articles = await fetch_all()
        return {"articles": articles, "count": len(articles)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# Alias expected by health check
@router.get("/fetch")
async def fetch_alias():
    return await get_feed()


@router.post("/score")
async def score(req: ArticleList):
    if not req.articles:
        raise HTTPException(status_code=400, detail="No articles provided")
    try:
        return await score_articles(req.articles)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/pipeline")
async def news_pipeline():
    """Fetch all RSS feeds then score everything in one call."""
    try:
        articles = await fetch_all()
        if not articles:
            return {"scored_articles": [], "top_pick": None, "blocked_count": 0,
                    "post_count": 0, "articles_fetched": 0}
        result = await score_articles(articles)
        result["articles_fetched"] = len(articles)
        return result
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
