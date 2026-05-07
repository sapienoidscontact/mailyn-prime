from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.modules.api_keys.vault import get_key, set_key, delete_key

router = APIRouter(prefix="/api/keys", tags=["api-keys"])

PROVIDERS = ["gemini", "openrouter", "instagram", "ig_user_id", "pexels", "buffer"]


class KeyUpdate(BaseModel):
    provider: str
    key: str


@router.get("/")
async def list_providers():
    result = {}
    for p in PROVIDERS:
        val = await get_key(p)
        result[p] = {"configured": val is not None}
    return result


@router.put("/")
async def upsert_key(req: KeyUpdate):
    if req.provider not in PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {req.provider}")
    await set_key(req.provider, req.key)
    return {"status": "saved", "provider": req.provider}


@router.delete("/{provider}")
async def remove_key(provider: str):
    if provider not in PROVIDERS:
        raise HTTPException(status_code=400, detail=f"Unknown provider: {provider}")
    await delete_key(provider)
    return {"status": "deleted", "provider": provider}
