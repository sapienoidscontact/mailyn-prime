import os

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.config import MEDIA_DIR
from backend.modules.image.card_composer import compose_news_card
from backend.modules.image.card_extractor import extract_card_content
from backend.modules.image.generator import PILLAR_PROMPTS, generate_image
from backend.modules.accounts.manager import get_account

router = APIRouter(prefix="/api/image", tags=["image"])


# ── Request models ────────────────────────────────────────────────────────────

class ImageRequest(BaseModel):
    pillar: str
    prompt: str | None = None
    width:  int = 1080
    height: int = 1920


class ExtractRequest(BaseModel):
    title:      str
    summary:    str
    source:     str = ""        # RSS feed source name, included in caption
    pillar:     str | None = None
    language:   str = "tl"
    account_id: int | None = None


class ComposeRequest(BaseModel):
    pillar:    str
    headline:  str
    bullets:   list[str]
    bg_prompt: str | None = None


class NewsCardPostRequest(BaseModel):
    pillar:    str
    headline:  str
    bullets:   list[str]
    bg_prompt: str | None = None
    caption:   str = ""


# ── Background image ──────────────────────────────────────────────────────────

@router.post("/generate")
async def api_generate_image(req: ImageRequest):
    try:
        path = await generate_image(
            pillar=req.pillar,
            custom_prompt=req.prompt,
            width=req.width,
            height=req.height,
        )
        return FileResponse(str(path), media_type="image/jpeg", filename=path.name)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/prompts")
async def list_prompts():
    return {"prompts": PILLAR_PROMPTS}


# ── News card — step 1: extract content + write caption ───────────────────────

@router.post("/news-card/extract")
async def api_extract_card(req: ExtractRequest):
    """
    LLM extracts headline, bullets, bg_prompt, pillar, and writes a full
    AI Instagram caption (Taglish, with source mention and hashtags).
    """
    try:
        account = get_account(req.account_id) if req.account_id else None
        return await extract_card_content(
            title=req.title,
            summary=req.summary,
            source=req.source,
            pillar=req.pillar,
            language=req.language,
            account=account,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── News card — step 2: compose image ─────────────────────────────────────────

@router.post("/news-card/compose")
async def api_compose_card(req: ComposeRequest):
    """Pollinations bg + Pillow text overlay → returns 1080×1080 JPEG."""
    if not req.headline.strip():
        raise HTTPException(status_code=400, detail="headline is required")
    if not req.bullets:
        raise HTTPException(status_code=400, detail="at least one bullet is required")
    try:
        path = await compose_news_card(
            pillar=req.pillar,
            headline=req.headline,
            bullets=req.bullets,
            bg_prompt=req.bg_prompt,
        )
        return FileResponse(str(path), media_type="image/jpeg", filename=path.name)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── News card — step 3: compose + auto-upload + post to Instagram ─────────────

@router.post("/news-card/post")
async def api_post_news_card(req: NewsCardPostRequest):
    """
    Compose the card, auto-upload to catbox.moe for a public URL (no
    PUBLIC_BASE_URL needed), then post to Instagram.
    Returns {success, post_id, public_url, local_path} or error details.
    """
    # Compose card image
    try:
        card_path = await compose_news_card(
            pillar=req.pillar,
            headline=req.headline,
            bullets=req.bullets,
            bg_prompt=req.bg_prompt,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Card compose failed: {exc}")

    # Get public URL (tries PUBLIC_BASE_URL first, then catbox.moe)
    from backend.modules.social.image_host import upload_for_instagram
    try:
        public_url = await upload_for_instagram(card_path)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Image upload failed: {exc}")

    # Post to Instagram
    from backend.modules.social.instagram import post_image
    caption = req.caption.strip() or (
        f"{req.headline}\n\n"
        + "\n".join(f"• {b}" for b in req.bullets)
        + "\n\n#Palawan #PuertoPrincesa #PalawanCreator"
    )
    result = await post_image(image_url=public_url, caption=caption)
    result["public_url"] = public_url
    result["local_path"] = str(card_path)
    return result
