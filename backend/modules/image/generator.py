import hashlib
import logging
import random
from pathlib import Path
from urllib.parse import quote

import httpx

from backend.config import MEDIA_DIR
from backend.modules.video.ffmpeg_runner import run_ffmpeg as _run_ffmpeg

logger = logging.getLogger(__name__)

_IMAGE_DIR = MEDIA_DIR / "images"

PILLAR_PROMPTS = {
    "BALITA_NGAYON":     "Filipino news broadcast background, Puerto Princesa Palawan Philippines, warm golden morning light, tropical setting, cinematic",
    "JOB_ALERT":         "Philippine DOLE job fair, Filipino professionals smiling, modern office Palawan, hopeful atmosphere, clean design",
    "OFW_PAMILYA":       "Filipino OFW family reunion, airport Philippines, emotional warm embrace, golden hour, heartfelt",
    "LUTONG_PALAWAN":    "Traditional Palawan Filipino food spread, colorful tropical fruits, rustic wooden table, vibrant warm colors",
    "HIWAGA_KALIKASAN":  "Mystical Palawan underground river cave, bioluminescent, magical forest, ethereal blue green light",
    "KALIKASAN_PALAWAN": "Palawan pristine turquoise beach El Nido, crystal clear water, tropical paradise, breathtaking",
    "GOV_SCHEMES":       "Philippine barangay hall, Filipino community gathering, helpful government workers, warm community spirit",
}

_PEXELS_QUERIES = {
    "BALITA_NGAYON":     "Philippines community news",
    "JOB_ALERT":         "Filipino job interview office",
    "OFW_PAMILYA":       "Filipino family reunion airport",
    "LUTONG_PALAWAN":    "traditional Filipino food colorful",
    "HIWAGA_KALIKASAN":  "Palawan cave underground river",
    "KALIKASAN_PALAWAN": "Palawan beach tropical paradise",
    "GOV_SCHEMES":       "Philippines barangay community",
}

_FALLBACK_COLORS = [
    "0x1a1a2e", "0x16213e", "0x0f3460", "0x533483", "0x2d4059", "0x1b262c",
]


async def generate_image(
    pillar: str,
    custom_prompt: str | None = None,
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """
    Generate a background image. Tries in order:
      1. Pexels Photos (free, uses stored Pexels API key)
      2. Pollinations.ai (free AI image, no key)
      3. FFmpeg solid-colour (guaranteed offline fallback)
    """
    _IMAGE_DIR.mkdir(parents=True, exist_ok=True)

    prompt = custom_prompt or PILLAR_PROMPTS.get(
        pillar, "beautiful Palawan Philippines tropical nature photography"
    )
    slug     = hashlib.md5(prompt.encode()).hexdigest()[:10]
    out_path = _IMAGE_DIR / f"{pillar}_{slug}.jpg"

    if out_path.exists() and out_path.stat().st_size > 5_000:
        logger.debug("image cache hit %s", out_path.name)
        return out_path

    logger.info("image generate pillar=%s", pillar)

    # ── 1. Pexels Photos ──────────────────────────────────────────────────────
    try:
        from backend.modules.api_keys.vault import get_key
        pexels_key = await get_key("pexels")
        if pexels_key:
            query = _PEXELS_QUERIES.get(pillar, "Palawan Philippines tropical")
            async with httpx.AsyncClient(timeout=20) as client:
                r = await client.get(
                    "https://api.pexels.com/v1/search",
                    params={"query": query, "per_page": 5, "orientation": "portrait", "size": "large"},
                    headers={"Authorization": pexels_key},
                )
                if r.status_code == 200:
                    photos = r.json().get("photos", [])
                    if photos:
                        img_url = random.choice(photos)["src"]["large2x"]
                        r2 = await client.get(img_url, follow_redirects=True, timeout=30)
                        if r2.status_code == 200 and len(r2.content) > 5_000:
                            out_path.write_bytes(r2.content)
                            logger.info("image via Pexels %s (%d bytes)", out_path.name, len(r2.content))
                            return out_path
    except Exception as exc:
        logger.debug("Pexels image attempt failed: %s", exc)

    # ── 2. Pollinations.ai ────────────────────────────────────────────────────
    try:
        safe_prompt = quote(prompt, safe="")
        url = (
            f"https://image.pollinations.ai/prompt/{safe_prompt}"
            f"?width={width}&height={height}&nologo=true&model=turbo"
        )
        async with httpx.AsyncClient(timeout=45) as client:
            resp = await client.get(url, follow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 5_000:
                out_path.write_bytes(resp.content)
                logger.info("image via Pollinations %s (%d bytes)", out_path.name, len(resp.content))
                return out_path
            logger.warning("Pollinations returned %d for pillar=%s", resp.status_code, pillar)
    except Exception as exc:
        logger.debug("Pollinations image attempt failed: %s", exc)

    # ── 3. FFmpeg solid-colour fallback ───────────────────────────────────────
    color = random.choice(_FALLBACK_COLORS)
    rc, err = await _run_ffmpeg([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s={width}x{height}:r=1",
        "-frames:v", "1", str(out_path),
    ])
    if rc == 0:
        logger.info("image via colour fallback (%s) %s", color, out_path.name)
        return out_path

    raise RuntimeError(f"All image sources failed for pillar {pillar}")
