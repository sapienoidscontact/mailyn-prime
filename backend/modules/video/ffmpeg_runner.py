"""
Shared FFmpeg runner for the Palawan Creator video pipeline.

A single process-level ThreadPoolExecutor is used for ALL FFmpeg calls across
scene_builder, assembler, and studio_pipeline.  This prevents multiple
simultaneous FFmpeg subprocesses from competing for CPU on consumer hardware
(laptops, entry-level desktops) and causing thermal throttling or frame drops.

max_workers=1  — one FFmpeg job at a time.
  • FFmpeg already uses every available core internally via its own thread model.
  • Running two FFmpeg processes in parallel on a consumer machine competes
    for the same cores, increases memory pressure, and triggers thermal throttling
    faster than it saves real clock time.
  • For a sequential content pipeline (script → scenes → concat → publish) there
    is no user-visible benefit to parallel FFmpeg execution.

To increase parallelism on a workstation / server with many cores, raise
_FFMPEG_WORKERS via the FFMPEG_WORKERS environment variable:
    FFMPEG_WORKERS=2 python -m uvicorn backend.main:app
"""
import asyncio
import logging
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

logger = logging.getLogger(__name__)

# ── Binary detection ──────────────────────────────────────────────────────────
# Try system PATH first; fall back to a bundled ffmpeg.exe in the project root
# (used by the Electron packager / .exe distribution).
_PROJECT_ROOT = Path(__file__).parent.parent.parent.parent   # palawan-creator/
FFMPEG_BIN: str = shutil.which("ffmpeg") or str(_PROJECT_ROOT / "ffmpeg.exe")

# ── Worker count ──────────────────────────────────────────────────────────────
_FFMPEG_WORKERS = int(os.environ.get("FFMPEG_WORKERS", "1"))
if _FFMPEG_WORKERS < 1:
    _FFMPEG_WORKERS = 1

logger.debug("ffmpeg_runner: binary=%s workers=%d", FFMPEG_BIN, _FFMPEG_WORKERS)

_pool = ThreadPoolExecutor(
    max_workers=_FFMPEG_WORKERS,
    thread_name_prefix="ffmpeg",
)


async def run_ffmpeg(cmd: list[str]) -> tuple[int, bytes]:
    """
    Run an FFmpeg command asynchronously via the shared thread pool.

    Args:
        cmd: Command list where the first element may be "ffmpeg" (resolved
             to FFMPEG_BIN automatically) or any other executable.

    Returns:
        (returncode, stderr_bytes)
    """
    resolved = [FFMPEG_BIN if c == "ffmpeg" else c for c in cmd]
    loop = asyncio.get_running_loop()

    def _sync() -> tuple[int, bytes]:
        result = subprocess.run(
            resolved,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        return result.returncode, result.stderr

    return await loop.run_in_executor(_pool, _sync)
