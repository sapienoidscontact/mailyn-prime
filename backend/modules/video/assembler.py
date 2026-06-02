import asyncio
import logging
import os
import re
import tempfile
from pathlib import Path

from backend.modules.video.ffmpeg_runner import run_ffmpeg as _run_ffmpeg

from backend.config import MEDIA_DIR

logger = logging.getLogger(__name__)

_VIDEO_DIR = MEDIA_DIR / "videos"
_PORTRAIT = "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1"


def _ms_to_srt(ms: int) -> str:
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, ms_  = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms_:03d}"


def _build_srt(timestamps: list[dict]) -> str:
    """Convert word-boundary timestamps to SRT subtitle format."""
    lines = []
    for i, t in enumerate(timestamps, 1):
        start = _ms_to_srt(t["start_ms"])
        end   = _ms_to_srt(t["end_ms"])
        lines.append(f"{i}\n{start} --> {end}\n{t['word']}\n")
    return "\n".join(lines)


async def assemble(
    clip_path: Path | None,
    audio_path: Path,
    output_name: str,
    timestamps: list[dict] | None = None,
    image_path: Path | None = None,
) -> Path:
    """
    Assemble a portrait MP4 (1080×1920) from a stock clip + audio.

    Priority:
      clip_path  → loop the clip for audio duration, add audio track
      image_path → static image + audio (if no clip available)
      Neither    → solid colour background + audio

    If timestamps provided, burn word subtitles into the video.
    Returns path to the output MP4.
    """
    _VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    out_path = _VIDEO_DIR / f"{output_name}.mp4"

    # ── probe audio duration ──────────────────────────────────────────────────
    _, probe_err = await _run_ffmpeg(["ffmpeg", "-i", str(audio_path)])
    m = re.search(r"Duration:\s+(\d+):(\d+):(\d+\.?\d*)", probe_err.decode(errors="ignore"))
    if m:
        duration = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    else:
        duration = 30.0

    # ── write SRT if timestamps supplied ─────────────────────────────────────
    srt_path: Path | None = None
    if timestamps:
        srt_path = _VIDEO_DIR / f"{output_name}.srt"
        srt_path.write_text(_build_srt(timestamps), encoding="utf-8")

    # ── build FFmpeg command ──────────────────────────────────────────────────
    cmd: list[str]

    # Windows paths: convert backslashes to forward-slashes AND escape spaces/colons
    # so FFmpeg's filter parser does not split the path mid-token.
    def _srt_filter(p: Path) -> str:
        posix = p.as_posix()
        # Escape characters that FFmpeg's filtergraph parser treats as delimiters
        escaped = posix.replace("\\", "/").replace(":", "\\:").replace(" ", "\\ ")
        return (
            f",subtitles='{escaped}'"
            ":force_style='FontSize=36,FontName=Arial,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,Outline=2,Alignment=2'"
        )

    subtitle_filter = _srt_filter(srt_path) if srt_path else ""

    if clip_path and clip_path.exists():
        # Loop stock clip for audio duration
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", "-1", "-i", str(clip_path),
            "-i", str(audio_path),
            "-filter_complex", f"[0:v]{_PORTRAIT}{subtitle_filter}[vout]",
            "-map", "[vout]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-t", str(duration),
            "-movflags", "+faststart",
            str(out_path),
        ]
    elif image_path and image_path.exists():
        # Freeze-frame from still image
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(image_path),
            "-i", str(audio_path),
            "-filter_complex", f"[0:v]{_PORTRAIT}{subtitle_filter}[vout]",
            "-map", "[vout]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-t", str(duration),
            "-movflags", "+faststart",
            str(out_path),
        ]
    else:
        # Solid teal background
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=0x065f46:s=1080x1920:r=25",
            "-i", str(audio_path),
            "-filter_complex", f"[0:v]{subtitle_filter[1:] if subtitle_filter.startswith(',') else subtitle_filter or 'null'}[vout]",
            "-map", "[vout]", "-map", "1:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "23",
            "-c:a", "aac", "-b:a", "128k",
            "-t", str(duration),
            "-movflags", "+faststart",
            str(out_path),
        ]
        # Simpler command for colour background (no complex filter needed if no subs)
        if not subtitle_filter:
            cmd = [
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", f"color=c=0x065f46:s=1080x1920:r=25:d={duration}",
                "-i", str(audio_path),
                "-map", "0:v", "-map", "1:a",
                "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                str(out_path),
            ]

    logger.info("ffmpeg assemble output=%s duration=%.1fs", out_path.name, duration)

    rc, stderr = await _run_ffmpeg(cmd)

    if rc != 0:
        logger.error("ffmpeg failed: %s", stderr.decode()[-500:])
        raise RuntimeError(f"FFmpeg returned {rc}")

    size = out_path.stat().st_size if out_path.exists() else 0
    if size < 10_240:
        raise RuntimeError(f"Output file too small ({size} bytes) — FFmpeg may have failed silently")

    # Clean up the SRT temp file — the subtitles are now burned into the video
    if srt_path and srt_path.exists():
        try:
            srt_path.unlink()
        except Exception:
            pass  # non-fatal; OS will clean it up eventually

    logger.info("video assembled %s (%d bytes)", out_path.name, size)
    return out_path
