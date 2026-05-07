from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.modules.social.instagram import verify_token, post_image, post_reel

router = APIRouter(prefix="/api/social", tags=["social"])


class ImagePostRequest(BaseModel):
    image_url: str
    caption:   str


class ReelPostRequest(BaseModel):
    video_url: str
    caption:   str


@router.get("/verify-token")
async def api_verify_token():
    return await verify_token()


@router.post("/post-image")
async def api_post_image(req: ImagePostRequest):
    result = await post_image(image_url=req.image_url, caption=req.caption)
    if not result.get("success") and not result.get("manual_post_required"):
        raise HTTPException(status_code=502, detail=result.get("error", "Post failed"))
    return result


@router.post("/post-reel")
async def api_post_reel(req: ReelPostRequest):
    result = await post_reel(video_url=req.video_url, caption=req.caption)
    if not result.get("success") and not result.get("manual_post_required"):
        raise HTTPException(status_code=502, detail=result.get("error", "Reel upload failed"))
    return result
