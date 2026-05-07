import hashlib
import logging
from pathlib import Path

import httpx

from backend.config import MEDIA_DIR

logger = logging.getLogger(__name__)

_IMAGE_DIR = MEDIA_DIR / "images"

# Pillar-specific visual prompts tuned for Instagram portrait (1080×1920)
PILLAR_PROMPTS = {
    "BALITA_NGAYON":     "Filipino news broadcast background, Puerto Princesa Palawan Philippines, warm golden morning light, tropical setting, cinematic",
    "JOB_ALERT":         "Philippine DOLE job fair, Filipino professionals smiling, modern office Palawan, hopeful atmosphere, clean design",
    "OFW_PAMILYA":       "Filipino OFW family reunion, airport Philippines, emotional warm embrace, golden hour, heartfelt",
    "LUTONG_PALAWAN":    "Traditional Palawan Filipino food spread, colorful tropical fruits, rustic wooden table, vibrant warm colors",
    "HIWAGA_KALIKASAN":  "Mystical Palawan underground river cave, bioluminescent, magical forest, ethereal blue green light",
    "KALIKASAN_PALAWAN": "Palawan pristine turquoise beach El Nido, crystal clear water, tropical paradise, breathtaking",
    "GOV_SCHEMES":       "Philippine barangay hall, Filipino community gathering, helpful government workers, warm community spirit",
}


async def generate_image(
    pillar: str,
    custom_prompt: str | None = None,
    width: int = 1080,
    height: int = 1920,
) -> Path:
    """
    Call Pollinations.ai to generate a background image for the given pillar.
    Returns the saved local path.  No API key required.
    """
    _IMAGE_DIR.mkdir(parents=True, exist_ok=True)

    prompt = custom_prompt or PILLAR_PROMPTS.get(
        pillar, "beautiful Palawan Philippines tropical nature photography"
    )
    safe_prompt = prompt.replace(" ", "%20")
    url = (
        f"https://image.pollinations.ai/prompt/{safe_prompt}"
        f"?width={width}&height={height}&nologo=true&model=flux"
    )

    slug = hashlib.md5(prompt.encode()).hexdigest()[:10]
    out_path = _IMAGE_DIR / f"{pillar}_{slug}.jpg"

    if out_path.exists():
        logger.debug("image cache hit %s", out_path.name)
        return out_path

    logger.info("image generate pillar=%s prompt=%r", pillar, prompt[:60])
    try:
        async with httpx.AsyncClient(timeout=45) as client:
            resp = await client.get(url, follow_redirects=True)
            resp.raise_for_status()
            out_path.write_bytes(resp.content)
            logger.info("image saved %s (%d bytes)", out_path.name, len(resp.content))
            return out_path
    except Exception as exc:
        logger.error("image generation failed: %s", exc)
        raise
