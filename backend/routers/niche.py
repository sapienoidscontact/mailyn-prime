from fastapi import APIRouter
from pydantic import BaseModel
from backend.modules.niche.manager import get_active_niche, set_niche, list_niches

router = APIRouter(prefix="/api/niche", tags=["niche"])


class NicheUpdate(BaseModel):
    name: str
    description: str = ""


@router.get("/")
async def get_niche():
    return {"niche": get_active_niche()}


@router.get("/history")
async def get_history():
    return list_niches()


@router.put("/")
async def update_niche(req: NicheUpdate):
    set_niche(req.name, req.description)
    return {"status": "updated", "niche": req.name}
