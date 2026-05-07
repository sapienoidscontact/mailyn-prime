import io
import logging
import edge_tts
from backend.config import TTS_VOICE

logger = logging.getLogger(__name__)


async def text_to_audio(text: str, voice: str = TTS_VOICE) -> bytes:
    """Convert text to MP3 bytes using edge-tts (fil-PH-BlessicaNeural)."""
    if not text or not text.strip():
        return b""
    try:
        communicate = edge_tts.Communicate(text.strip(), voice)
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                chunks.append(chunk["data"])
        audio = b"".join(chunks)
        logger.debug("tts chars=%d bytes=%d voice=%s", len(text), len(audio), voice)
        return audio
    except Exception as exc:
        logger.error("tts_error text=%r error=%s", text[:60], exc)
        return b""


async def text_to_audio_with_timestamps(
    text: str, voice: str = TTS_VOICE
) -> tuple[bytes, list[dict]]:
    """
    Convert text to MP3 bytes and return per-word timestamps.

    Timestamps are extracted from edge-tts WordBoundary events.
    edge-tts offset units are 100-nanoseconds → divide by 10,000 for milliseconds.

    Returns:
        (audio_bytes, timestamps)
        timestamps: [{"word": str, "start_ms": int, "end_ms": int}, ...]
    """
    if not text or not text.strip():
        return b"", []

    try:
        communicate  = edge_tts.Communicate(text.strip(), voice)
        audio_chunks: list[bytes] = []
        timestamps:   list[dict]  = []

        async for event in communicate.stream():
            if event["type"] == "audio":
                audio_chunks.append(event["data"])
            elif event["type"] == "WordBoundary":
                offset_100ns   = event.get("offset", 0)
                duration_100ns = event.get("duration", 0)
                start_ms = offset_100ns // 10_000
                end_ms   = (offset_100ns + duration_100ns) // 10_000
                timestamps.append({
                    "word":     event.get("text", ""),
                    "start_ms": start_ms,
                    "end_ms":   end_ms,
                })

        audio = b"".join(audio_chunks)
        logger.debug(
            "tts+timestamps chars=%d bytes=%d words=%d voice=%s",
            len(text), len(audio), len(timestamps), voice,
        )
        return audio, timestamps

    except Exception as exc:
        logger.error("tts_timestamps error text=%r: %s", text[:60], exc)
        return b"", []
