import logging
from pathlib import Path

import httpx

from backend.modules.api_keys.vault import get_key, get_setting

logger = logging.getLogger(__name__)

_GRAPH = "https://graph.facebook.com/v19.0"
_POLL_INTERVAL = 5   # seconds between status checks
_POLL_MAX      = 24  # max polls before timeout (~2 minutes)


async def _credentials() -> tuple[str, str] | None:
    """Return (ig_user_id, access_token) for the active account, or None."""
    active = await get_setting("active_ig_account") or "1"
    if active == "2":
        ig_user_id   = await get_key("ig_user_id_2")
        access_token = await get_key("instagram_2")
    else:
        ig_user_id   = await get_key("ig_user_id")
        access_token = await get_key("instagram")
    if ig_user_id and access_token:
        return ig_user_id, access_token
    return None


async def verify_token() -> dict:
    """Check whether the stored Instagram token is valid and return account info."""
    creds = await _credentials()
    if not creds:
        return {"valid": False, "reason": "credentials not configured"}

    ig_user_id, access_token = creds
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                f"{_GRAPH}/{ig_user_id}",
                params={
                    "fields": "id,username,account_type,followers_count",
                    "access_token": access_token,
                },
            )
            data = resp.json()
            if "error" in data:
                return {"valid": False, "reason": data["error"].get("message", "unknown")}

            # Check token expiry
            debug = await client.get(
                f"{_GRAPH}/debug_token",
                params={"input_token": access_token, "access_token": access_token},
            )
            debug_data = debug.json().get("data", {})
            expires_at = debug_data.get("expires_at", 0)
            import time
            expires_in_days = max(0, int((expires_at - time.time()) / 86400)) if expires_at else 9999

            return {
                "valid":           True,
                "ig_user_id":      data.get("id"),
                "username":        data.get("username"),
                "account_type":    data.get("account_type"),
                "followers_count": data.get("followers_count"),
                "expires_in_days": expires_in_days,
            }
    except Exception as exc:
        logger.error("instagram verify_token failed: %s", exc)
        return {"valid": False, "reason": str(exc)}


async def post_image(image_url: str, caption: str) -> dict:
    """
    Post a single image to Instagram via the Graph API.
    image_url must be a publicly accessible URL.
    """
    creds = await _credentials()
    if not creds:
        return {"success": False, "manual_post_required": True,
                "reason": "Instagram credentials not configured"}

    ig_user_id, access_token = creds
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            # Step 1: Create media container
            create = await client.post(
                f"{_GRAPH}/{ig_user_id}/media",
                params={
                    "image_url":    image_url,
                    "caption":      caption,
                    "access_token": access_token,
                },
            )
            create_data = create.json()
            if "error" in create_data:
                return {"success": False, "error": create_data["error"].get("message")}

            creation_id = create_data["id"]

            # Step 2: Publish
            publish = await client.post(
                f"{_GRAPH}/{ig_user_id}/media_publish",
                params={"creation_id": creation_id, "access_token": access_token},
            )
            pub_data = publish.json()
            if "error" in pub_data:
                return {"success": False, "error": pub_data["error"].get("message")}

            return {"success": True, "instagram_media_id": pub_data.get("id")}
    except Exception as exc:
        logger.error("instagram post_image failed: %s", exc)
        return {"success": False, "error": str(exc)}


async def post_reel(video_url: str, caption: str) -> dict:
    """
    Post a Reel (video) to Instagram.
    video_url must be a publicly accessible MP4 URL.
    If PUBLIC_BASE_URL is not configured, returns manual_post_required.
    """
    creds = await _credentials()
    if not creds:
        return {"success": False, "manual_post_required": True,
                "reason": "Instagram credentials not configured"}

    ig_user_id, access_token = creds
    import asyncio as _asyncio

    try:
        async with httpx.AsyncClient(timeout=60) as client:
            # Step 1: Create Reel container
            create = await client.post(
                f"{_GRAPH}/{ig_user_id}/media",
                params={
                    "video_url":    video_url,
                    "caption":      caption,
                    "media_type":   "REELS",
                    "share_to_feed": "true",
                    "access_token": access_token,
                },
            )
            create_data = create.json()
            if "error" in create_data:
                return {"success": False, "error": create_data["error"].get("message")}

            creation_id = create_data["id"]

            # Step 2: Poll until FINISHED
            for _ in range(_POLL_MAX):
                await _asyncio.sleep(_POLL_INTERVAL)
                status_resp = await client.get(
                    f"{_GRAPH}/{creation_id}",
                    params={"fields": "status_code", "access_token": access_token},
                )
                code = status_resp.json().get("status_code", "")
                if code == "FINISHED":
                    break
                if code == "ERROR":
                    return {"success": False, "error": "Instagram rejected the video"}
            else:
                return {"success": False, "error": "Upload timed out waiting for FINISHED status"}

            # Step 3: Publish
            publish = await client.post(
                f"{_GRAPH}/{ig_user_id}/media_publish",
                params={"creation_id": creation_id, "access_token": access_token},
            )
            pub_data = publish.json()
            if "error" in pub_data:
                return {"success": False, "error": pub_data["error"].get("message")}

            return {"success": True, "instagram_media_id": pub_data.get("id")}
    except Exception as exc:
        logger.error("instagram post_reel failed: %s", exc)
        return {"success": False, "error": str(exc)}
