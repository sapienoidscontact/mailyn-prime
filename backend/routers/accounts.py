"""
Accounts router — CRUD for multi-account management + per-account Instagram auth.
"""
import secrets
import time

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from backend.modules.accounts.manager import (
    TTS_VOICES,
    LANGUAGE_OPTIONS,
    auto_setup_account,
    clear_ig_credentials,
    create_account,
    delete_account,
    get_account,
    get_account_prompts,
    get_ig_credentials,
    get_pipeline_settings,
    list_accounts,
    set_account_prompts,
    set_ig_credentials,
    set_pipeline_settings,
    suggest_pillars,
    update_account,
)
from backend.modules.api_keys.vault import get_key
from backend.modules.social.instagram import verify_token

router = APIRouter(prefix="/api/accounts", tags=["accounts"])

_GRAPH        = "https://graph.facebook.com/v19.0"
_BASE_REDIRECT = "http://localhost:8765/api/accounts/auth/callback"
_SCOPES       = "instagram_basic,instagram_content_publish,pages_show_list,pages_read_engagement,business_management"

# In-memory pending OAuth states: state_token → (account_id, created_epoch)
# TTL of 10 minutes prevents unbounded growth if flows are abandoned.
_pending: dict[str, tuple[int, float]] = {}
_PENDING_TTL = 600  # seconds


def _pending_set(state: str, account_id: int) -> None:
    _pending[state] = (account_id, time.monotonic())


def _pending_pop(state: str) -> int | None:
    now = time.monotonic()
    # Evict expired entries opportunistically
    expired = [k for k, (_, ts) in _pending.items() if now - ts > _PENDING_TTL]
    for k in expired:
        del _pending[k]
    entry = _pending.pop(state, None)
    if entry is None:
        return None
    account_id, ts = entry
    if now - ts > _PENDING_TTL:
        return None  # expired
    return account_id


# ── Request models ────────────────────────────────────────────────────────────

class CreateAccountRequest(BaseModel):
    slug:         str
    name:         str
    niche:        str = ""
    language:     str = "en"
    tts_voice:    str = "en-US-JennyNeural"
    pillars:      list[str] | None = None
    persona:      str = ""
    interval_min: int = 90


class UpdateAccountRequest(BaseModel):
    name:         str | None = None
    niche:        str | None = None
    language:     str | None = None
    tts_voice:    str | None = None
    pillars:      list[str] | None = None
    persona:      str | None = None
    interval_min: int | None = None
    is_active:    int | None = None


class ExchangeTokenRequest(BaseModel):
    short_lived_token: str
    account_id:        int


class AutoSetupRequest(BaseModel):
    name:         str
    niche_brief:  str
    language:     str = "tl"


class SuggestPillarsRequest(BaseModel):
    niche:    str
    language: str = "tl"
    count:    int = 8


class PromptsUpdate(BaseModel):
    master_context: str | None = None
    script_system:  str | None = None
    caption_system: str | None = None


class PipelineSettingsUpdate(BaseModel):
    content_style:           str        | None = None
    hashtag_style:           str        | None = None
    auto_post:               bool       | None = None
    max_posts_per_day:       int        | None = None
    breaking_news_enabled:   bool       | None = None
    # Advanced preferences
    content_goals:           list[str]  | None = None
    target_audience:         dict       | None = None
    posting_schedule:        dict       | None = None
    brand_tone:              dict       | None = None
    video_style:             dict       | None = None
    pillar_weights:          dict       | None = None


# ── CRUD ──────────────────────────────────────────────────────────────────────

@router.get("")
@router.get("/")
def get_accounts():
    return {"accounts": list_accounts()}


@router.get("/options")
def get_options():
    """Return available languages and TTS voices for the UI dropdowns."""
    return {
        "languages": LANGUAGE_OPTIONS,
        "tts_voices": TTS_VOICES,
    }


@router.get("/{account_id}")
def get_one(account_id: int):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")
    return acct


@router.post("")
def create(body: CreateAccountRequest):
    try:
        acct = create_account(
            slug=body.slug,
            name=body.name,
            niche=body.niche,
            language=body.language,
            tts_voice=body.tts_voice,
            pillars=body.pillars,
            persona=body.persona,
            interval_min=body.interval_min,
        )
        return acct
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.patch("/{account_id}")
def update(account_id: int, body: UpdateAccountRequest):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    return update_account(account_id, **updates)


@router.delete("/{account_id}")
def remove(account_id: int):
    if account_id == 1:
        raise HTTPException(status_code=400, detail="Cannot delete the default account")
    ok = delete_account(account_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"deleted": True}


# ── AI auto-setup ─────────────────────────────────────────────────────────────

@router.post("/auto-setup")
async def ai_auto_setup(body: AutoSetupRequest):
    """LLM generates a complete account config from a brief description."""
    try:
        return await auto_setup_account(
            name=body.name,
            niche_brief=body.niche_brief,
            language=body.language,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.post("/suggest-pillars")
async def ai_suggest_pillars(body: SuggestPillarsRequest):
    """LLM suggests content pillar names for the given niche."""
    try:
        pillars = await suggest_pillars(
            niche=body.niche,
            language=body.language,
            count=body.count,
        )
        return {"pillars": pillars}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


# ── Per-account prompts ───────────────────────────────────────────────────────

@router.get("/{account_id}/prompts")
def get_prompts(account_id: int):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")
    prompts = get_account_prompts(account_id)
    # Always return all three keys (empty string = use default)
    return {
        "account_id":     account_id,
        "master_context": prompts.get("master_context", ""),
        "script_system":  prompts.get("script_system",  ""),
        "caption_system": prompts.get("caption_system", ""),
    }


@router.put("/{account_id}/prompts")
def save_prompts(account_id: int, body: PromptsUpdate):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")
    current = get_account_prompts(account_id)
    updated = {
        "master_context": body.master_context if body.master_context is not None else current.get("master_context", ""),
        "script_system":  body.script_system  if body.script_system  is not None else current.get("script_system",  ""),
        "caption_system": body.caption_system if body.caption_system is not None else current.get("caption_system", ""),
    }
    set_account_prompts(account_id, updated)
    return {"saved": True, "account_id": account_id, **updated}


# ── Per-account pipeline settings ─────────────────────────────────────────────

@router.get("/{account_id}/pipeline")
def get_pipeline(account_id: int):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")
    return {"account_id": account_id, **get_pipeline_settings(account_id)}


@router.put("/{account_id}/pipeline")
def save_pipeline(account_id: int, body: PipelineSettingsUpdate):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")
    current = get_pipeline_settings(account_id)
    patch = body.model_dump(exclude_none=True)
    updated = {**current, **patch}
    set_pipeline_settings(account_id, updated)
    return {"saved": True, "account_id": account_id, **updated}


# ── Smart Recommendations ────────────────────────────────────────────────────

_DAY_LABELS = {"mon":"Monday","tue":"Tuesday","wed":"Wednesday","thu":"Thursday",
               "fri":"Friday","sat":"Saturday","sun":"Sunday"}
_TIME_LABELS = {"morning":"6–9 AM","midday":"12–2 PM","evening":"6–9 PM","night":"9 PM–12 AM"}


@router.get("/{account_id}/recommendations")
def get_recommendations(account_id: int):
    """Return personalised content recommendations for this account."""
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")

    from backend.database import get_connection
    pipeline = get_pipeline_settings(account_id)
    pillars  = acct.get("pillars") or []

    # Pillar usage — last 14 days (tasks table uses old UPPERCASE pillars; use index rotation)
    conn = get_connection()
    recent_rows = conn.execute(
        "SELECT pillar, COUNT(*) as cnt FROM tasks "
        "WHERE created_at > datetime('now', '-14 days') GROUP BY pillar"
    ).fetchall()
    conn.close()
    pillar_counts = {r["pillar"]: r["cnt"] for r in recent_rows}

    # Map account's custom pillars → usage count by rough keyword match
    def _usage(p: str) -> int:
        p_lower = p.lower().replace(" ", "_")
        for k, v in pillar_counts.items():
            if k.lower() in p_lower or p_lower in k.lower():
                return v
        return 0

    pillar_usage = {p: _usage(p) for p in pillars}
    # Next recommended: least used first
    next_pillar = min(pillars, key=lambda p: pillar_usage.get(p, 0)) if pillars else None

    schedule   = pipeline.get("posting_schedule") or {}
    best_days  = [_DAY_LABELS.get(d, d) for d in schedule.get("days", ["Mon","Tue","Wed","Thu","Fri"])]
    best_times = [_TIME_LABELS.get(t, t) for t in schedule.get("times", ["morning","evening"])]

    # Content tip based on brand_tone
    tone   = pipeline.get("brand_tone") or {}
    energy = tone.get("energy", 50)
    tip = ("Try an energetic hook — short punchy opening line." if energy > 60
           else "Lead with a calm, thoughtful insight your audience can save.")

    return {
        "account_id":       account_id,
        "account_name":     acct["name"],
        "niche":            acct.get("niche", ""),
        "language":         acct.get("language", "en"),
        "tts_voice":        acct.get("tts_voice", ""),
        "next_pillar":      next_pillar,
        "all_pillars":      pillars,
        "pillar_usage":     pillar_usage,
        "best_days":        best_days,
        "best_times":       best_times,
        "content_goals":    pipeline.get("content_goals", []),
        "brand_tone":       pipeline.get("brand_tone", {}),
        "video_style":      pipeline.get("video_style", {}),
        "max_posts_per_day":pipeline.get("max_posts_per_day", 4),
        "auto_post":        pipeline.get("auto_post", False),
        "content_tip":      tip,
    }


# ── Instagram connection status ───────────────────────────────────────────────

@router.get("/{account_id}/instagram")
async def get_ig_status(account_id: int):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")
    result = await verify_token(account_slug=acct["slug"])
    return {"account_id": account_id, "slug": acct["slug"], **result}


@router.delete("/{account_id}/instagram")
async def disconnect_ig(account_id: int):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")
    await clear_ig_credentials(acct["slug"])
    return {"disconnected": True, "account_id": account_id}


# ── OAuth flow (per-account) ──────────────────────────────────────────────────

@router.get("/{account_id}/auth/url")
async def get_auth_url(account_id: int):
    acct = get_account(account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")

    app_id = await get_key("fb_app_id")
    if not app_id:
        raise HTTPException(status_code=400, detail="fb_app_id not configured — add it in API Keys first")

    state = secrets.token_urlsafe(16)
    _pending_set(state, account_id)

    url = (
        f"https://www.facebook.com/dialog/oauth"
        f"?client_id={app_id}"
        f"&redirect_uri={_BASE_REDIRECT}"
        f"&scope={_SCOPES}"
        f"&response_type=code"
        f"&state={state}"
    )
    return {"url": url, "account_id": account_id}


@router.get("/auth/callback", response_class=HTMLResponse)
async def auth_callback(request: Request):
    params     = dict(request.query_params)
    code       = params.get("code")
    state      = params.get("state")
    error      = params.get("error")
    account_id = _pending_pop(state) if state else None

    def _html(title: str, body: str, ok: bool = True) -> HTMLResponse:
        color = "#059669" if ok else "#dc2626"
        return HTMLResponse(f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>{title}</title>
<style>
  body{{margin:0;background:#111827;display:flex;align-items:center;justify-content:center;
        height:100vh;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif}}
  .box{{background:#1f2937;border-radius:16px;padding:40px 48px;text-align:center;max-width:420px}}
  h2{{color:{color};margin:0 0 12px}}
  p{{color:#9ca3af;font-size:14px;margin:0 0 20px;line-height:1.6}}
  button{{background:{color};color:#fff;border:none;padding:10px 24px;border-radius:8px;
           font-size:14px;font-weight:600;cursor:pointer}}
</style></head>
<body><div class="box">
  <h2>{title}</h2><p>{body}</p>
  <button onclick="window.close()">Close this tab</button>
</div></body></html>""")

    if error:
        return _html("Access Denied", f"Instagram login was cancelled.<br><br>{error}", ok=False)
    if not code or account_id is None:
        return _html("Error", "Invalid OAuth state or missing code.", ok=False)

    acct = get_account(account_id)
    if not acct:
        return _html("Error", f"Account {account_id} not found.", ok=False)

    app_id     = await get_key("fb_app_id")
    app_secret = await get_key("fb_app_secret")
    if not app_id or not app_secret:
        return _html("App Not Configured", "fb_app_id and fb_app_secret must be saved in API Keys.", ok=False)

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            # Exchange code → long-lived token
            tr = await client.get(
                f"{_GRAPH}/oauth/access_token",
                params={"client_id": app_id, "client_secret": app_secret,
                        "redirect_uri": _BASE_REDIRECT, "code": code},
            )
            td = tr.json()
            if "error" in td:
                return _html("Token Error", td["error"].get("message", ""), ok=False)
            short = td["access_token"]

            ll = await client.get(
                f"{_GRAPH}/oauth/access_token",
                params={"grant_type": "fb_exchange_token", "client_id": app_id,
                        "client_secret": app_secret, "fb_exchange_token": short},
            )
            ll_data = ll.json()
            long_token = ll_data.get("access_token", short)

            # Find Instagram Business Account — use Authorization header, not URL param
            _auth_hdr = {"Authorization": f"Bearer {long_token}"}
            pages = (await client.get(
                f"{_GRAPH}/me/accounts", headers=_auth_hdr
            )).json().get("data", [])

            ig_user_id = ig_username = None
            for page in pages:
                page_token = page.get("access_token", long_token)
                ig_r = await client.get(
                    f"{_GRAPH}/{page['id']}",
                    params={"fields": "instagram_business_account"},
                    headers={"Authorization": f"Bearer {page_token}"},
                )
                iba = ig_r.json().get("instagram_business_account")
                if iba:
                    ig_user_id = iba["id"]
                    u = await client.get(
                        f"{_GRAPH}/{ig_user_id}",
                        params={"fields": "username"},
                        headers=_auth_hdr,
                    )
                    ig_username = u.json().get("username", ig_user_id)
                    break

            if not ig_user_id:
                return _html(
                    "No Instagram Business Account",
                    "No Instagram Business or Creator account found on your Facebook Pages.",
                    ok=False,
                )

            await set_ig_credentials(acct["slug"], ig_user_id, long_token)
            return _html(
                "Connected!",
                f"Account <strong style='color:#f9fafb'>{acct['name']}</strong> is now linked to "
                f"Instagram @{ig_username}. You can close this tab.",
            )
    except Exception as exc:
        return _html("Connection Error", str(exc), ok=False)


# ── Manual token exchange (per-account) ──────────────────────────────────────

@router.post("/auth/exchange-token")
async def exchange_token(req: ExchangeTokenRequest):
    acct = get_account(req.account_id)
    if not acct:
        raise HTTPException(status_code=404, detail="Account not found")

    app_id     = await get_key("fb_app_id")
    app_secret = await get_key("fb_app_secret")
    if not app_id or not app_secret:
        raise HTTPException(status_code=400, detail="fb_app_id and fb_app_secret must be saved in API Keys first")

    try:
        async with httpx.AsyncClient(timeout=20) as client:
            ll = await client.get(
                f"{_GRAPH}/oauth/access_token",
                params={"grant_type": "fb_exchange_token", "client_id": app_id,
                        "client_secret": app_secret, "fb_exchange_token": req.short_lived_token},
            )
            ll_data = ll.json()
            long_token = ll_data.get("access_token", req.short_lived_token)

            pages = (await client.get(
                f"{_GRAPH}/me/accounts", params={"access_token": long_token}
            )).json().get("data", [])

            ig_user_id = ig_username = None
            for page in pages:
                ig_r = await client.get(
                    f"{_GRAPH}/{page['id']}",
                    params={"fields": "instagram_business_account",
                            "access_token": page.get("access_token", long_token)},
                )
                iba = ig_r.json().get("instagram_business_account")
                if iba:
                    ig_user_id = iba["id"]
                    u = await client.get(
                        f"{_GRAPH}/{ig_user_id}",
                        params={"fields": "username,followers_count", "access_token": long_token},
                    )
                    ig_username = u.json().get("username", ig_user_id)
                    break

            if not ig_user_id:
                raise HTTPException(status_code=400,
                    detail="No Instagram Business/Creator account found. Make sure it's connected to a Facebook Page.")

            await set_ig_credentials(acct["slug"], ig_user_id, long_token)
            return {"success": True, "username": ig_username, "ig_user_id": ig_user_id,
                    "account_id": req.account_id, "account_name": acct["name"]}

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))
