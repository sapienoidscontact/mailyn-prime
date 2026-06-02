"""
Scene-based video generator — free, CPU-only, no GPU required.

Pipeline per call:
  LLM → 6-scene script → parallel (image + TTS per scene)
  → FFmpeg scene videos (pan-animated) → concat → subtitle burn
  → final 1080×1920 portrait MP4 ready for Instagram Reels
"""
import asyncio
import hashlib
import json
import logging
import os
import re
import uuid
from pathlib import Path
from urllib.parse import quote

from backend.modules.video.ffmpeg_runner import run_ffmpeg as _run_ffmpeg

import httpx

from backend.config import MEDIA_DIR, PILLARS, TTS_VOICE
from backend.modules.llm import router as llm_router
from backend.modules.voice_assistant.responder import text_to_audio_with_timestamps

logger = logging.getLogger(__name__)

_TMP   = MEDIA_DIR / "tmp_scenes"
_VDIR  = MEDIA_DIR / "videos"

# ── Pan effects cycling per scene ─────────────────────────────────────────────
# Uses scale+crop (CPU-fast) to create motion from a still image.
# {d} is replaced with the scene duration in seconds.
_EFFECTS = [
    "scale=1280:2276,crop=1080:1920:x=0:y='(2276-1920)*t/{d}',setsar=1",
    "scale=1280:2276,crop=1080:1920:x='(1280-1080)*t/{d}':y=178,setsar=1",
    "scale=1280:2276,crop=1080:1920:x=0:y='(2276-1920)*(1-t/{d})',setsar=1",
    "scale=1280:2276,crop=1080:1920:x='(1280-1080)*(1-t/{d})':y=178,setsar=1",
    "scale=1180:2098,crop=1080:1920:x=50:y=89,setsar=1",
    "scale=1280:2276,crop=1080:1920:x='(1280-1080)/2':y='(2276-1920)*t/{d}',setsar=1",
]

# ── Pillar image prompts (scene-varied via suffix) ────────────────────────────
_BASE_PROMPTS = {
    "BALITA_NGAYON":     "Filipino community news, Puerto Princesa Palawan, warm golden morning",
    "JOB_ALERT":         "Filipino professionals hopeful job interview, modern office Palawan",
    "OFW_PAMILYA":       "OFW family reunion Philippines airport, emotional warm embrace",
    "LUTONG_PALAWAN":    "Traditional Palawan Filipino food colorful tropical, rustic wooden table",
    "HIWAGA_KALIKASAN":  "Mystical Palawan underground river cave bioluminescent, ethereal blue green",
    "KALIKASAN_PALAWAN": "Palawan pristine turquoise beach El Nido, crystal clear tropical paradise",
    "GOV_SCHEMES":       "Philippine barangay community gathering, helpful government workers warm",
}
_SUFFIXES = [
    ", cinematic wide shot, golden hour, photorealistic",
    ", aerial drone view, vibrant saturated colors",
    ", close-up detail, natural bokeh, warm tones",
    ", portrait photography, soft natural light, candid",
    ", dramatic sky, landscape photography, vivid",
    ", street level view, community warmth, authentic",
]

# ── Long-form script system prompt ───────────────────────────────────────────
_SCRIPT_SYSTEM = """\
You are a Filipino Instagram Reel script writer for Palawan Creator.

Write a multi-scene video script for the given pillar and topic.
Each scene is ONE conversational paragraph: 3–5 sentences, 45–65 words minimum.
Write exactly 9 scenes. Total word count: 400–550 words (targets ~90 seconds spoken).

Scene 0 MUST open with a hook: bold claim, question, or cliffhanger.
Scene 8 MUST close with a CTA: "Mag-follow, mag-share, o mag-comment" type ending.

Stay in Taglish — Filipino grammar, English nouns mixed naturally.
Write in the voice of the pillar character. Never name living political figures.
Never invent facts. No political content.

Return ONLY this JSON, no markdown, no explanation:
{
  "pillar": "PILLAR_NAME",
  "topic": "topic string",
  "scenes": [
    {"idx": 0, "text": "scene 0 text (hook)"},
    {"idx": 1, "text": "scene 1 text"},
    {"idx": 2, "text": "scene 2 text"},
    {"idx": 3, "text": "scene 3 text"},
    {"idx": 4, "text": "scene 4 text"},
    {"idx": 5, "text": "scene 5 text"},
    {"idx": 6, "text": "scene 6 text"},
    {"idx": 7, "text": "scene 7 text"},
    {"idx": 8, "text": "scene 8 text (CTA)"}
  ]
}
"""


def _ms_to_srt(ms: int) -> str:
    h, r = divmod(ms, 3_600_000)
    m, r = divmod(r, 60_000)
    s, ms_ = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_:03d}"


# ── Step 1: long-form script ──────────────────────────────────────────────────

_SCENE_COUNT = 9   # target scenes for ~90 s video


def _template_scenes(pillar: str, topic: str) -> list[str]:
    """Split a template script into _SCENE_COUNT chunks."""
    import random
    from backend.modules.llm import templates as _tmpl
    pool = _tmpl._TEMPLATES.get(pillar, _tmpl._FALLBACK)
    base = random.choice(pool).replace("{topic}", topic or "mga balita sa Palawan")
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', base) if len(s.strip()) > 8]
    while len(sentences) < _SCENE_COUNT:
        extra = random.choice(pool).replace("{topic}", topic or "Palawan")
        sentences.extend(s.strip() for s in re.split(r'(?<=[.!?])\s+', extra) if len(s.strip()) > 8)
    return sentences[:_SCENE_COUNT]


async def generate_video_script(pillar: str, topic: str) -> list[str]:
    """Call LLM → return list of _SCENE_COUNT scene texts. Falls back to offline templates."""
    from backend.utils import strip_fences as _strip_fences
    user_prompt = (
        f"PILLAR: {pillar}\nTOPIC: {topic or 'trending Palawan news'}\n\n"
        f"Write the {_SCENE_COUNT}-scene script now. JSON only."
    )
    try:
        raw, used_template = await llm_router.generate_with_fallback(
            _SCRIPT_SYSTEM, user_prompt, pillar=pillar, topic=topic
        )
        if used_template:
            logger.warning("scene_builder using offline templates pillar=%s", pillar)
            return _template_scenes(pillar, topic)

        raw    = _strip_fences(raw.strip())
        data   = json.loads(raw)
        scenes = data.get("scenes", [])
        texts  = [s["text"] for s in sorted(scenes, key=lambda x: x.get("idx", 0))]
        if texts:
            return texts
    except Exception as exc:
        logger.error("generate_video_script failed, using templates: %s", exc)

    return _template_scenes(pillar, topic)


# ── Scene background color palette (FFmpeg fallback) ─────────────────────────
_SCENE_COLORS = [
    "0x1a1a2e", "0x16213e", "0x0f3460", "0x533483",
    "0x2d4059", "0x1b262c", "0x2c003e", "0x132226", "0x0d0d2b",
]

# ── Pillar → Pexels search keywords ──────────────────────────────────────────
_PEXELS_QUERIES = {
    "BALITA_NGAYON":     "Philippines community news",
    "JOB_ALERT":         "Filipino job interview office",
    "OFW_PAMILYA":       "Filipino family reunion airport",
    "LUTONG_PALAWAN":    "traditional Filipino food colorful",
    "HIWAGA_KALIKASAN":  "Palawan cave underground river",
    "KALIKASAN_PALAWAN": "Palawan beach tropical paradise",
    "GOV_SCHEMES":       "Philippines barangay community",
}

# ── Step 2: per-scene image (parallel-safe) ──────────────────────────────────

async def _fetch_scene_image(pillar: str, scene_idx: int, seed: str) -> Path:
    """
    Fetch one background image. Tries in order:
      1. Pexels Photos (uses stored Pexels API key — same key as video clips)
      2. Pollinations.ai (free AI image, no key)
      3. FFmpeg solid-colour frame (guaranteed offline fallback)
    """
    _TMP.mkdir(parents=True, exist_ok=True)
    slug = hashlib.md5(f"{seed}{scene_idx}".encode()).hexdigest()[:10]
    out  = _TMP / f"img_{slug}.jpg"
    if out.exists() and out.stat().st_size > 5_000:
        return out

    # ── 1. Pexels Photos ──────────────────────────────────────────────────────
    try:
        from backend.modules.api_keys.vault import get_key
        import random
        pexels_key = await get_key("pexels")
        if pexels_key:
            query = _PEXELS_QUERIES.get(pillar, "Palawan Philippines tropical")
            async with httpx.AsyncClient(timeout=20) as c:
                r = await c.get(
                    "https://api.pexels.com/v1/search",
                    params={"query": query, "per_page": 5, "orientation": "portrait", "size": "large"},
                    headers={"Authorization": pexels_key},
                )
                if r.status_code == 200:
                    photos = r.json().get("photos", [])
                    if photos:
                        img_url = random.choice(photos)["src"]["large2x"]
                        r2 = await c.get(img_url, follow_redirects=True, timeout=30)
                        if r2.status_code == 200 and len(r2.content) > 5_000:
                            out.write_bytes(r2.content)
                            logger.info("scene img via Pexels %s %d bytes", out.name, len(r2.content))
                            return out
    except Exception as exc:
        logger.debug("Pexels photo attempt failed for scene %d: %s", scene_idx, exc)

    # ── 2. Pollinations.ai ────────────────────────────────────────────────────
    try:
        base   = _BASE_PROMPTS.get(pillar, "beautiful Palawan Philippines tropical nature")
        suffix = _SUFFIXES[scene_idx % len(_SUFFIXES)]
        safe   = quote(base + suffix, safe="")
        url    = f"https://image.pollinations.ai/prompt/{safe}?width=1280&height=2276&nologo=true&model=turbo&seed={scene_idx}"
        async with httpx.AsyncClient(timeout=90) as c:
            r = await c.get(url, follow_redirects=True)
            if r.status_code == 200 and len(r.content) > 5_000:
                out.write_bytes(r.content)
                logger.info("scene img via Pollinations %s %d bytes", out.name, len(r.content))
                return out
            logger.warning("Pollinations returned %d for scene %d", r.status_code, scene_idx)
    except Exception as exc:
        logger.debug("Pollinations attempt failed for scene %d: %s", scene_idx, exc)

    # ── 3. FFmpeg solid-colour fallback ───────────────────────────────────────
    color = _SCENE_COLORS[scene_idx % len(_SCENE_COLORS)]
    rc, err = await _run_ffmpeg([
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s=1280x2276:r=1",
        "-frames:v", "1", str(out),
    ])
    if rc == 0:
        logger.info("scene img via colour fallback (%s) %s", color, out.name)
        return out

    raise RuntimeError(f"All image sources failed for scene {scene_idx}: {err.decode(errors='replace')[-200:]}")


# ── Step 3: generate all scene assets in parallel ────────────────────────────

async def generate_scene_assets(
    texts: list[str],
    pillar: str,
    job_id: str,
    voice: str = TTS_VOICE,
) -> list[dict]:
    """
    For each scene text, fetch image + TTS simultaneously.
    Returns list of scene dicts with paths and timestamps.
    """
    _TMP.mkdir(parents=True, exist_ok=True)

    async def _one(idx: int, text: str) -> dict:
        img_task = asyncio.create_task(_fetch_scene_image(pillar, idx, job_id))
        tts_task = asyncio.create_task(text_to_audio_with_timestamps(text, voice))

        image_path           = await img_task
        audio_bytes, ts_list = await tts_task

        audio_path = _TMP / f"{job_id}_{idx}.mp3"
        audio_path.write_bytes(audio_bytes)

        _, probe_err = await _run_ffmpeg(["ffmpeg", "-i", str(audio_path)])
        m = re.search(r"Duration:\s+(\d+):(\d+):(\d+\.?\d*)", probe_err.decode(errors="ignore"))
        if m:
            dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
        else:
            dur = max(len(text.split()) / 2.3, 3.0)

        return {
            "idx":        idx,
            "text":       text,
            "image_path": image_path,
            "audio_path": audio_path,
            "timestamps": ts_list,
            "duration_s": dur,
        }

    # Stagger image requests slightly to avoid Pollinations hammering
    tasks = []
    for i, t in enumerate(texts):
        if i > 0:
            await asyncio.sleep(0.5)
        tasks.append(asyncio.create_task(_one(i, t)))

    return await asyncio.gather(*tasks)


# ── Step 4: encode one scene video ───────────────────────────────────────────

async def encode_scene(scene: dict, job_id: str) -> Path:
    """image + audio → portrait MP4 with pan animation."""
    out = _TMP / f"{job_id}_sc{scene['idx']}.mp4"
    dur = max(scene["duration_s"] + 0.15, 1.0)
    d   = f"{dur:.3f}"
    vf  = _EFFECTS[scene["idx"] % len(_EFFECTS)].replace("{d}", d)

    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(scene["image_path"]),
        "-i",          str(scene["audio_path"]),
        "-filter_complex", f"[0:v]{vf}[vout]",
        "-map", "[vout]", "-map", "1:a",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
        "-c:a", "aac", "-b:a", "128k",
        "-t", d,
        "-movflags", "+faststart",
        str(out),
    ]
    rc, err = await _run_ffmpeg(cmd)
    if rc != 0:
        raise RuntimeError(f"scene {scene['idx']} encode failed: {err.decode(errors='replace')[-400:]}")
    logger.info("scene %d encoded %.1fs -> %s", scene["idx"], dur, out.name)
    return out


# ── Step 5: build full SRT (offset per scene) ────────────────────────────────

def _build_srt(scenes: list[dict]) -> str:
    lines = []
    idx = 1
    offset_ms = 0
    for sc in scenes:
        for ts in sc.get("timestamps", []):
            start = offset_ms + ts["start_ms"]
            end   = offset_ms + ts["end_ms"]
            lines.append(f"{idx}\n{_ms_to_srt(start)} --> {_ms_to_srt(end)}\n{ts['word']}\n")
            idx += 1
        offset_ms += int(sc["duration_s"] * 1000)
    return "\n".join(lines)


# ── Step 6: concat + subtitle burn ───────────────────────────────────────────

async def concat_and_burn(scene_paths: list[Path], srt_path: Path | None, out_path: Path) -> Path:
    _VDIR.mkdir(parents=True, exist_ok=True)

    concat_txt = _TMP / f"{out_path.stem}_list.txt"
    concat_txt.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in scene_paths),
        encoding="utf-8",
    )

    raw = _TMP / f"{out_path.stem}_raw.mp4"

    # Concat
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_txt),
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        "-movflags", "+faststart",
        str(raw),
    ]
    rc, err = await _run_ffmpeg(cmd)
    if rc != 0:
        raise RuntimeError(f"concat failed: {err.decode(errors='replace')[-400:]}")

    # Subtitle burn (optional)
    if srt_path and srt_path.exists() and srt_path.stat().st_size > 0:
        srt_posix = srt_path.as_posix()
        sub_filter = (
            f"subtitles='{srt_posix}'"
            ":force_style='FontSize=38,FontName=Arial,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,Outline=2,Shadow=1,Alignment=2,MarginV=80'"
        )
        rc2, err2 = await _run_ffmpeg([
            "ffmpeg", "-y", "-i", str(raw),
            "-vf", sub_filter,
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-c:a", "copy", "-movflags", "+faststart",
            str(out_path),
        ])
        if rc2 != 0:
            logger.warning("subtitle burn failed, using video without subs: %s", err2.decode(errors="replace")[-200:])
            raw.rename(out_path)
        else:
            raw.unlink(missing_ok=True)
    else:
        raw.rename(out_path)

    concat_txt.unlink(missing_ok=True)
    logger.info("video ready: %s (%d bytes)", out_path.name, out_path.stat().st_size)
    return out_path


# ── Public entry point ────────────────────────────────────────────────────────

async def build_video(pillar: str, topic: str | None = None) -> Path:
    """
    Full pipeline: script → images+TTS → scene videos → concat → final MP4.
    Returns path to the finished video.
    """
    if pillar not in PILLARS:
        raise ValueError(f"Unknown pillar: {pillar}")

    job_id = uuid.uuid4().hex[:8]
    _TMP.mkdir(parents=True, exist_ok=True)

    # 1. Script
    logger.info("[%s] generating script pillar=%s topic=%s", job_id, pillar, topic)
    texts = await generate_video_script(pillar, topic or "trending Palawan news")
    logger.info("[%s] %d scenes", job_id, len(texts))

    # 2. Images + TTS (parallel)
    logger.info("[%s] fetching images and TTS", job_id)
    scenes = await generate_scene_assets(texts, pillar, job_id)

    # 3. Encode scene videos (sequential — CPU can't handle parallel encodes well)
    logger.info("[%s] encoding scene videos", job_id)
    scene_paths = []
    for sc in scenes:
        sp = await encode_scene(sc, job_id)
        scene_paths.append(sp)

    # 4. SRT
    srt_content = _build_srt(scenes)
    srt_path = _TMP / f"{job_id}.srt"
    srt_path.write_text(srt_content, encoding="utf-8")

    # 5. Concat + burn
    logger.info("[%s] concat + subtitle burn", job_id)
    out_path = _VDIR / f"{job_id}.mp4"
    await concat_and_burn(scene_paths, srt_path, out_path)

    # 6. Cleanup temp files
    for sp in scene_paths:
        sp.unlink(missing_ok=True)
    for sc in scenes:
        sc["audio_path"].unlink(missing_ok=True)
    srt_path.unlink(missing_ok=True)

    return out_path
