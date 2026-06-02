import asyncio
import io
import logging
import edge_tts
from backend.config import TTS_VOICE

logger = logging.getLogger(__name__)


async def _edge_tts_audio(text: str, voice: str) -> bytes:
    communicate = edge_tts.Communicate(text.strip(), voice)
    chunks: list[bytes] = []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
    return b"".join(chunks)


async def _edge_tts_with_timestamps(text: str, voice: str) -> tuple[bytes, list[dict]]:
    communicate = edge_tts.Communicate(text.strip(), voice, boundary="WordBoundary")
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
    return b"".join(audio_chunks), timestamps


def _voice_to_gtts_lang(voice: str) -> str:
    """Map an edge-tts voice name to the closest gTTS language code."""
    prefix = voice.split("-")[0].lower() if voice else "en"
    return {"fil": "tl", "en": "en", "es": "es", "id": "id", "tl": "tl"}.get(prefix, "en")


def _gtts_sync(text: str, lang: str = "en") -> bytes:
    """Synchronous Google TTS — call via run_in_executor to avoid blocking."""
    from gtts import gTTS
    buf = io.BytesIO()
    gTTS(text=text, lang=lang).write_to_fp(buf)
    return buf.getvalue()


async def _gtts_fallback(text: str, voice: str = "en-US-JennyNeural") -> bytes:
    """Google TTS fallback — language derived from the requested edge-tts voice."""
    lang = _voice_to_gtts_lang(voice)
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _gtts_sync, text, lang)


async def text_to_audio(text: str, voice: str = TTS_VOICE) -> bytes:
    if not text or not text.strip():
        return b""
    try:
        audio = await _edge_tts_audio(text.strip(), voice)
        if audio:
            logger.debug("tts(edge) voice=%s chars=%d bytes=%d", voice, len(text), len(audio))
            return audio
        logger.warning("edge-tts returned empty audio for voice=%s, trying gTTS fallback", voice)
    except Exception as exc:
        logger.warning("edge-tts failed voice=%s (%s), trying gTTS fallback", voice, exc)

    try:
        audio = await _gtts_fallback(text.strip(), voice)
        logger.info("tts(gtts-fallback) voice=%s lang=%s chars=%d bytes=%d", voice, _voice_to_gtts_lang(voice), len(text), len(audio))
        return audio
    except Exception as exc:
        logger.error("gtts fallback also failed: %s", exc)
        return b""


async def text_to_audio_with_timestamps(
    text: str, voice: str = TTS_VOICE
) -> tuple[bytes, list[dict]]:
    """
    Returns (audio_bytes, word_timestamps).
    Timestamps come from edge-tts WordBoundary events.
    Falls back to gTTS (no timestamps) if edge-tts is blocked.
    """
    if not text or not text.strip():
        return b"", []

    try:
        audio, timestamps = await _edge_tts_with_timestamps(text.strip(), voice)
        if audio:
            logger.debug(
                "tts+ts(edge) chars=%d bytes=%d words=%d",
                len(text), len(audio), len(timestamps),
            )
            return audio, timestamps
        logger.warning("edge-tts returned empty audio, trying gTTS fallback")
    except Exception as exc:
        logger.warning("edge-tts failed (%s), trying gTTS fallback", exc)

    try:
        audio = await _gtts_fallback(text.strip(), voice)
        logger.info("tts+ts(gtts-fallback) voice=%s lang=%s chars=%d bytes=%d (no timestamps)", voice, _voice_to_gtts_lang(voice), len(text), len(audio))
        return audio, []
    except Exception as exc:
        logger.error("gtts fallback also failed: %s", exc)
        return b"", []
