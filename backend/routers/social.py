import secrets

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from backend.modules.api_keys.vault import get_key, set_key
from backend.modules.social.instagram import verify_token, post_image, post_reel

router = APIRouter(prefix="/api/social", tags=["social"])

_GRAPH       = "https://graph.facebook.com/v19.0"
_REDIRECT_URI = "http://localhost:8765/api/social/auth/callback"
_SCOPES      = "instagram_basic,instagram_content_publish,pages_show_list,pages_read_engagement,business_management"

# In-memory state store (dev only — single user, single instance)
_pending_states: set[str] = set()


# ── Request models ────────────────────────────────────────────────────────────

class ImagePostRequest(BaseModel):
    image_url: str
    caption:   str


class ReelPostRequest(BaseModel):
    video_url: str
    caption:   str


# ── Token verification ────────────────────────────────────────────────────────

@router.get("/verify-token")
async def api_verify_token():
    return await verify_token()


# ── OAuth 2.0 login flow ──────────────────────────────────────────────────────

@router.get("/auth/url")
async def get_auth_url():
    """Return the Facebook OAuth URL. Frontend opens this in a new tab."""
    app_id = await get_key("fb_app_id")
    if not app_id:
        raise HTTPException(status_code=400, detail="fb_app_id not configured — add it in API Keys first")

    state = secrets.token_urlsafe(16)
    _pending_states.add(state)

    url = (
        f"https://www.facebook.com/dialog/oauth"
        f"?client_id={app_id}"
        f"&redirect_uri={_REDIRECT_URI}"
        f"&scope={_SCOPES}"
        f"&response_type=code"
        f"&state={state}"
    )
    return {"url": url, "redirect_uri": _REDIRECT_URI}


@router.get("/auth/callback", response_class=HTMLResponse)
async def auth_callback(request: Request):
    """
    Facebook redirects here after the user grants permission.
    Exchanges the code for a long-lived token, fetches the Instagram Business
    Account ID, and stores both in the vault.
    """
    params = dict(request.query_params)
    code  = params.get("code")
    state = params.get("state")
    error = params.get("error")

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
        return _html("Access Denied", f"Instagram login was cancelled or denied.<br><br>{error}", ok=False)

    if not code:
        return _html("Missing Code", "No authorization code received from Facebook.", ok=False)

    if state not in _pending_states:
        return _html("Invalid State", "Security check failed — please try again.", ok=False)
    _pending_states.discard(state)

    app_id     = await get_key("fb_app_id")
    app_secret = await get_key("fb_app_secret")
    if not app_id or not app_secret:
        return _html("App Not Configured", "fb_app_id and fb_app_secret must be saved in API Keys.", ok=False)

    try:
        async with httpx.AsyncClient(timeout=20) as client:

            # Step 1 — exchange code → short-lived user token
            token_resp = await client.get(
                f"{_GRAPH}/oauth/access_token",
                params={
                    "client_id":     app_id,
                    "client_secret": app_secret,
                    "redirect_uri":  _REDIRECT_URI,
                    "code":          code,
                },
            )
            token_data = token_resp.json()
            if "error" in token_data:
                return _html("Token Exchange Failed",
                             token_data["error"].get("message", "Unknown error"), ok=False)

            short_token = token_data["access_token"]

            # Step 2 — exchange → long-lived token (60 days)
            ll_resp = await client.get(
                f"{_GRAPH}/oauth/access_token",
                params={
                    "grant_type":      "fb_exchange_token",
                    "client_id":       app_id,
                    "client_secret":   app_secret,
                    "fb_exchange_token": short_token,
                },
            )
            ll_data = ll_resp.json()
            if "error" in ll_data:
                return _html("Long-lived Token Failed",
                             ll_data["error"].get("message", "Unknown error"), ok=False)

            long_token = ll_data["access_token"]

            # Step 3 — get Facebook Pages to find Instagram Business Account
            pages_resp = await client.get(
                f"{_GRAPH}/me/accounts",
                params={"access_token": long_token},
            )
            pages_data = pages_resp.json()
            pages = pages_data.get("data", [])

            ig_user_id   = None
            ig_username  = None
            page_token   = None

            for page in pages:
                page_id = page["id"]
                p_token = page.get("access_token", long_token)
                ig_resp = await client.get(
                    f"{_GRAPH}/{page_id}",
                    params={
                        "fields":       "instagram_business_account",
                        "access_token": p_token,
                    },
                )
                ig_data = ig_resp.json()
                iba = ig_data.get("instagram_business_account")
                if iba:
                    ig_user_id = iba["id"]
                    page_token = p_token
                    # Fetch username
                    u_resp = await client.get(
                        f"{_GRAPH}/{ig_user_id}",
                        params={"fields": "username", "access_token": long_token},
                    )
                    ig_username = u_resp.json().get("username", ig_user_id)
                    break

            if not ig_user_id:
                return _html(
                    "No Instagram Business Account",
                    "No Instagram Business or Creator account is linked to any of your Facebook Pages.<br><br>"
                    "Make sure your Instagram account is set to Business or Creator and is connected to a Facebook Page.",
                    ok=False,
                )

            # Step 4 — save to vault (slot 1)
            await set_key("instagram",  long_token)
            await set_key("ig_user_id", ig_user_id)

            return _html(
                "Connected!",
                f"Instagram account <strong style='color:#f9fafb'>@{ig_username}</strong> is now connected.<br><br>"
                "You can close this tab. The app is ready to post.",
            )

    except Exception as exc:
        return _html("Connection Error", str(exc), ok=False)


# ── Manual token exchange ─────────────────────────────────────────────────────

class ExchangeTokenRequest(BaseModel):
    short_lived_token: str


@router.post("/auth/exchange-token")
async def exchange_token(req: ExchangeTokenRequest):
    """
    Takes a short-lived token from Graph API Explorer, exchanges it for a
    long-lived token (60 days), fetches the Instagram Business Account ID,
    and saves both to the vault.
    """
    app_id     = await get_key("fb_app_id")
    app_secret = await get_key("fb_app_secret")
    if not app_id or not app_secret:
        raise HTTPException(status_code=400,
            detail="fb_app_id and fb_app_secret must be saved in API Keys first")

    short_token = req.short_lived_token.strip()
    if not short_token:
        raise HTTPException(status_code=400, detail="token is required")

    try:
        async with httpx.AsyncClient(timeout=20) as client:

            # Step 1 — exchange for long-lived token (60 days)
            ll_resp = await client.get(
                f"{_GRAPH}/oauth/access_token",
                params={
                    "grant_type":        "fb_exchange_token",
                    "client_id":         app_id,
                    "client_secret":     app_secret,
                    "fb_exchange_token": short_token,
                },
            )
            ll_data = ll_resp.json()
            if "error" in ll_data:
                # Short token might already be long-lived — try using it directly
                long_token = short_token
            else:
                long_token = ll_data["access_token"]

            # Step 2 — find Instagram Business Account via Facebook Pages
            pages_resp = await client.get(
                f"{_GRAPH}/me/accounts",
                params={"access_token": long_token},
            )
            pages = pages_resp.json().get("data", [])

            ig_user_id  = None
            ig_username = None

            for page in pages:
                ig_resp = await client.get(
                    f"{_GRAPH}/{page['id']}",
                    params={
                        "fields":       "instagram_business_account",
                        "access_token": page.get("access_token", long_token),
                    },
                )
                iba = ig_resp.json().get("instagram_business_account")
                if iba:
                    ig_user_id = iba["id"]
                    u = await client.get(
                        f"{_GRAPH}/{ig_user_id}",
                        params={"fields": "username,followers_count", "access_token": long_token},
                    )
                    u_data = u.json()
                    ig_username = u_data.get("username", ig_user_id)
                    break

            if not ig_user_id:
                raise HTTPException(status_code=400,
                    detail="No Instagram Business/Creator account found on your Facebook Pages. "
                           "Make sure your Instagram is set to Business or Creator and linked to a Page.")

            # Step 3 — save
            await set_key("instagram",  long_token)
            await set_key("ig_user_id", ig_user_id)

            return {
                "success":    True,
                "username":   ig_username,
                "ig_user_id": ig_user_id,
                "token_type": "long-lived (60 days)" if "access_token" in ll_data else "as-provided",
            }

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc))


# ── Post endpoints ────────────────────────────────────────────────────────────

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
