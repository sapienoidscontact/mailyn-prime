from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from backend.modules.api_keys.vault import get_key, set_key, delete_key, get_setting, set_setting

router = APIRouter(prefix="/api/keys", tags=["api-keys"])

PROVIDERS = [
    "gemini", "gemini_2",
    "groq",
    "openrouter",
    "instagram", "ig_user_id",
    "instagram_2", "ig_user_id_2",
    "fb_app_id", "fb_app_secret",
    "pexels",
]


class KeyUpdate(BaseModel):
    provider: str
    key: str


class AccountSwitch(BaseModel):
    account: str  # "1" or "2"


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


@router.get("/active-account")
async def get_active_account():
    account = await get_setting("active_ig_account") or "1"
    return {"account": account}


@router.put("/active-account")
async def switch_active_account(req: AccountSwitch):
    if req.account not in ("1", "2"):
        raise HTTPException(status_code=400, detail="account must be '1' or '2'")
    await set_setting("active_ig_account", req.account)
    return {"status": "switched", "active_account": req.account}
