from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from backend.config import PILLARS
from backend.modules.image.generator import generate_image, PILLAR_PROMPTS

router = APIRouter(prefix="/api/image", tags=["image"])


class ImageRequest(BaseModel):
    pillar: str
    prompt: str | None = None
    width:  int = 1080
    height: int = 1920


@router.post("/generate")
async def api_generate_image(req: ImageRequest):
    if req.pillar not in PILLARS:
        raise HTTPException(status_code=400, detail=f"Unknown pillar: {req.pillar}")
    try:
        path = await generate_image(
            pillar=req.pillar,
            custom_prompt=req.prompt,
            width=req.width,
            height=req.height,
        )
        return FileResponse(str(path), media_type="image/jpeg",
                            filename=path.name)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/prompts")
async def list_prompts():
    return {"prompts": PILLAR_PROMPTS}
