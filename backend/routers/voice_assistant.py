from fastapi import APIRouter, HTTPException, WebSocket
from pydantic import BaseModel, field_validator

from backend.modules.voice_assistant.listener import handle_voice_ws
from backend.modules.voice_assistant.responder import text_to_audio, text_to_audio_with_timestamps
from backend.modules.voice_assistant.intent import classify
from backend.database import get_connection

router = APIRouter(tags=["voice-assistant"])


@router.websocket("/ws/voice")
async def voice_websocket(websocket: WebSocket):
    await handle_voice_ws(websocket)


# ── Request schemas ───────────────────────────────────────────────────────────

_TTS_MAX_CHARS = 2000  # edge-tts is a free Microsoft service; cap abuse

class TTSRequest(BaseModel):
    text:               str
    voice:              str = "en-US-JennyNeural"
    return_timestamps:  bool = False

    @field_validator("text")
    @classmethod
    def _cap_text(cls, v: str) -> str:
        if len(v) > _TTS_MAX_CHARS:
            raise ValueError(f"TTS text exceeds {_TTS_MAX_CHARS} character limit")
        return v


class ClassifyRequest(BaseModel):
    transcript: str


# ── REST endpoints ────────────────────────────────────────────────────────────

@router.post("/api/voice/tts")
async def tts_preview(req: TTSRequest):
    """Generate TTS audio (MP3 bytes). Returns timestamps JSON if requested."""
    from fastapi.responses import Response, JSONResponse
    if req.return_timestamps:
        audio, timestamps = await text_to_audio_with_timestamps(req.text, voice=req.voice)
        if not audio:
            raise HTTPException(status_code=503, detail="TTS generation failed — edge-tts returned empty audio. Check internet connection.")
        import base64
        return JSONResponse({
            "audio_b64":  base64.b64encode(audio).decode(),
            "timestamps": timestamps,
            "word_count": len(timestamps),
        })
    audio = await text_to_audio(req.text, voice=req.voice)
    if not audio:
        raise HTTPException(status_code=503, detail="TTS generation failed — edge-tts returned empty audio. Check internet connection.")
    return Response(content=audio, media_type="audio/mpeg")


# Alias expected by health check
@router.post("/api/voice/generate")
async def tts_generate(req: TTSRequest):
    return await tts_preview(req)


@router.post("/api/voice/classify")
async def classify_transcript(req: ClassifyRequest):
    return await classify(req.transcript)


@router.get("/api/voice/history")
async def get_voice_history():
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, transcript, intent, response, created_at"
        " FROM voice_log ORDER BY id DESC LIMIT 50"
    ).fetchall()
    conn.close()
    return {"history": [dict(r) for r in rows]}
