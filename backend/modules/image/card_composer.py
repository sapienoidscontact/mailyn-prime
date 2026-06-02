"""
News card composer — 1080×1080 JPEG with background image + text overlay.
Background: Pexels Photos → Pollinations.ai → solid-colour fallback.
"""
import hashlib
import logging
import random
import textwrap
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont

from backend.config import MEDIA_DIR, PILLAR_CHARACTERS

logger = logging.getLogger(__name__)

_CARD_DIR = MEDIA_DIR / "cards"
W, H = 1080, 1080

PILLAR_LABEL = {
    "BALITA_NGAYON":     "BALITA NGAYON",
    "JOB_ALERT":         "JOB ALERT",
    "OFW_PAMILYA":       "OFW PAMILYA",
    "LUTONG_PALAWAN":    "LUTONG PALAWAN",
    "HIWAGA_KALIKASAN":  "HIWAGA NG KALIKASAN",
    "KALIKASAN_PALAWAN": "KALIKASAN NG PALAWAN",
    "GOV_SCHEMES":       "GOV'T SCHEMES",
}

PILLAR_ACCENT = {
    "BALITA_NGAYON":     (220, 38,  38),
    "JOB_ALERT":         (5,   150, 105),
    "OFW_PAMILYA":       (37,  99,  235),
    "LUTONG_PALAWAN":    (217, 119, 6),
    "HIWAGA_KALIKASAN":  (124, 58,  237),
    "KALIKASAN_PALAWAN": (16,  185, 129),
    "GOV_SCHEMES":       (245, 158, 11),
}


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [
        f"C:/Windows/Fonts/{'Arialbd' if bold else 'Arial'}.ttf",
        f"C:/Windows/Fonts/{'calibrib' if bold else 'calibri'}.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-{}.ttf".format(
            "Bold" if bold else "Regular"
        ),
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


_PEXELS_CARD_QUERIES = {
    "BALITA_NGAYON":     "Philippines community news",
    "JOB_ALERT":         "Filipino job interview professional",
    "OFW_PAMILYA":       "Filipino family reunion",
    "LUTONG_PALAWAN":    "traditional Filipino food colorful",
    "HIWAGA_KALIKASAN":  "Palawan cave underground river",
    "KALIKASAN_PALAWAN": "Palawan beach tropical",
    "GOV_SCHEMES":       "Philippines barangay community",
}
_CARD_COLORS = [
    (26, 26, 46), (22, 33, 62), (15, 52, 96),
    (83, 52, 131), (45, 64, 89), (27, 38, 44),
]


async def _fetch_background(prompt: str, pillar: str = "") -> Image.Image:
    """
    Fetch card background. Tries: Pexels → Pollinations → solid colour.
    """
    from urllib.parse import quote as _quote

    # ── 1. Pexels ─────────────────────────────────────────────────────────────
    try:
        from backend.modules.api_keys.vault import get_key
        pexels_key = await get_key("pexels")
        if pexels_key:
            query = _PEXELS_CARD_QUERIES.get(pillar, "Palawan Philippines tropical")
            async with httpx.AsyncClient(timeout=20) as client:
                r = await client.get(
                    "https://api.pexels.com/v1/search",
                    params={"query": query, "per_page": 5, "orientation": "square", "size": "large"},
                    headers={"Authorization": pexels_key},
                )
                if r.status_code == 200:
                    photos = r.json().get("photos", [])
                    if photos:
                        img_url = random.choice(photos)["src"]["large2x"]
                        r2 = await client.get(img_url, follow_redirects=True, timeout=30)
                        if r2.status_code == 200 and len(r2.content) > 5_000:
                            img = Image.open(BytesIO(r2.content)).convert("RGB")
                            return img.resize((W, H), Image.LANCZOS)
    except Exception as exc:
        logger.debug("Pexels card background failed: %s", exc)

    # ── 2. Pollinations ───────────────────────────────────────────────────────
    try:
        safe = _quote(prompt, safe="")
        url  = f"https://image.pollinations.ai/prompt/{safe}?width={W}&height={H}&nologo=true&model=turbo"
        async with httpx.AsyncClient(timeout=60) as client:
            resp = await client.get(url, follow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 5_000:
                img = Image.open(BytesIO(resp.content)).convert("RGB")
                return img.resize((W, H), Image.LANCZOS)
            logger.warning("Pollinations card bg returned %d", resp.status_code)
    except Exception as exc:
        logger.debug("Pollinations card background failed: %s", exc)

    # ── 3. Solid-colour fallback ──────────────────────────────────────────────
    color = random.choice(_CARD_COLORS)
    img = Image.new("RGB", (W, H), color)
    logger.info("card background using solid colour %s", color)
    return img


def _apply_overlay(img: Image.Image) -> Image.Image:
    """Dark gradient — lighter at top, heavy at bottom for text legibility."""
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for y in range(H):
        # Gradient: 0 alpha at top → 210 at bottom, with a steeper curve in the lower half
        frac = y / H
        alpha = int(210 * (frac ** 1.4))
        draw.line([(0, y), (W, y)], fill=(0, 0, 0, alpha))
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def _compose(
    bg: Image.Image,
    pillar: str,
    headline: str,
    bullets: list[str],
) -> Image.Image:
    card = _apply_overlay(bg)
    draw = ImageDraw.Draw(card)
    accent = PILLAR_ACCENT.get(pillar, (5, 150, 105))

    margin_x = 52
    # ── Pillar label badge (top-left) ─────────────────────────────────────────
    label_font = _load_font(24, bold=True)
    label_text = PILLAR_LABEL.get(pillar, pillar)
    lb = draw.textbbox((0, 0), label_text, font=label_font)
    lw, lh = lb[2] - lb[0], lb[3] - lb[1]
    pad_x, pad_y = 18, 10
    bx1, by1 = margin_x - pad_x, 40
    bx2, by2 = bx1 + lw + pad_x * 2, by1 + lh + pad_y * 2
    draw.rounded_rectangle([bx1, by1, bx2, by2], radius=8, fill=(*accent, 230))
    draw.text((bx1 + pad_x, by1 + pad_y), label_text, font=label_font, fill=(255, 255, 255))

    # ── Content block starts at 38% of height ─────────────────────────────────
    y = int(H * 0.38)

    # Accent left bar
    bar_h_estimate = int(H * 0.54)
    draw.rectangle([margin_x, y, margin_x + 5, y + bar_h_estimate], fill=accent)
    text_x = margin_x + 20

    # ── Headline ──────────────────────────────────────────────────────────────
    hl_font = _load_font(60, bold=True)
    headline_upper = headline.upper()
    wrapped = textwrap.fill(headline_upper, width=17)
    for line in wrapped.split("\n"):
        # Drop shadow
        draw.text((text_x + 2, y + 2), line, font=hl_font, fill=(0, 0, 0, 160))
        draw.text((text_x, y), line, font=hl_font, fill=(255, 255, 255))
        lb = draw.textbbox((0, 0), line, font=hl_font)
        y += (lb[3] - lb[1]) + 10
    y += 22

    # Accent divider line
    draw.rectangle([text_x, y, text_x + 70, y + 4], fill=accent)
    y += 22

    # ── Bullet points ─────────────────────────────────────────────────────────
    bullet_font = _load_font(32)
    for point in bullets[:4]:
        if y + 48 > H - 90:
            break
        # Dot
        dot_cy = y + 14
        draw.ellipse([text_x, dot_cy, text_x + 11, dot_cy + 11], fill=(*accent, 255))
        # Text
        short = textwrap.shorten(point, width=36, placeholder="…")
        draw.text((text_x + 22, y), short, font=bullet_font, fill=(230, 230, 230))
        y += 50

    # ── Bottom branding ───────────────────────────────────────────────────────
    char = PILLAR_CHARACTERS.get(pillar, "")
    if char:
        char_font = _load_font(24)
        char_text = f"[mic] {char}"
        cb = draw.textbbox((0, 0), char_text, font=char_font)
        cw = cb[2] - cb[0]
        draw.text(((W - cw) // 2, H - 88), char_text, font=char_font, fill=(180, 180, 180))

    brand_font = _load_font(30, bold=True)
    brand = "PALAWAN CREATOR"
    bb = draw.textbbox((0, 0), brand, font=brand_font)
    bw = bb[2] - bb[0]
    draw.text(((W - bw) // 2, H - 56), brand, font=brand_font, fill=(210, 210, 210))

    return card


async def compose_news_card(
    pillar: str,
    headline: str,
    bullets: list[str],
    bg_prompt: str | None = None,
) -> Path:
    """
    Generate and save a 1080×1080 news card JPEG.
    Returns the local file path.
    """
    _CARD_DIR.mkdir(parents=True, exist_ok=True)

    slug = hashlib.md5((pillar + headline).encode()).hexdigest()[:10]
    out_path = _CARD_DIR / f"card_{pillar}_{slug}.jpg"

    if out_path.exists():
        logger.debug("card cache hit %s", out_path.name)
        return out_path

    prompt = bg_prompt or (
        f"Philippine news event, {headline}, dramatic cinematic photography Palawan Philippines"
    )
    logger.info("card compose pillar=%s headline=%r", pillar, headline[:50])

    bg = await _fetch_background(prompt, pillar=pillar)
    card = _compose(bg, pillar, headline, bullets)
    card.save(str(out_path), "JPEG", quality=92, optimize=True)
    logger.info("card saved %s (%d bytes)", out_path.name, out_path.stat().st_size)
    return out_path
