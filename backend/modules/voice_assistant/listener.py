import json
import logging
from fastapi import WebSocket, WebSocketDisconnect

from backend.modules.voice_assistant.intent import classify
from backend.modules.voice_assistant.dispatcher import dispatch
from backend.modules.voice_assistant.responder import text_to_audio
from backend.database import get_connection

logger = logging.getLogger(__name__)

# Actions that write to external systems or trigger irreversible pipeline runs.
# These require an explicit "confirm" message from the client before execution
# (EU AI Act Art.14 / OWASP ASI HITL requirement for consequential agentic actions).
_HITL_REQUIRED = frozenset({"post_now", "generate_content", "start_automation"})


def _log_interaction(transcript: str, intent: str, response_hint: str) -> None:
    try:
        conn = get_connection()
        conn.execute(
            "INSERT INTO voice_log (transcript, intent, response) VALUES (?, ?, ?)",
            (transcript, intent, response_hint),
        )
        conn.commit()
        conn.close()
    except Exception as exc:
        logger.warning("voice_log write error=%s", exc)


async def _send_json(ws: WebSocket, msg_type: str, data: dict) -> None:
    await ws.send_text(json.dumps({"type": msg_type, "data": data}))


async def handle_voice_ws(websocket: WebSocket) -> None:
    """Main WebSocket session handler for the voice assistant."""
    await websocket.accept()
    logger.info("voice_ws connected client=%s", websocket.client)

    try:
        while True:
            raw = await websocket.receive_text()

            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                await _send_json(websocket, "error", {"detail": "Invalid JSON"})
                continue

            msg_type = msg.get("type")

            # ── Ping / keepalive ──────────────────────────────────────────────
            if msg_type == "ping":
                await _send_json(websocket, "pong", {})
                continue

            # ── Voice transcript ──────────────────────────────────────────────
            if msg_type == "transcript":
                transcript = msg.get("text", "").strip()
                if not transcript:
                    continue

                # Step 1: classify intent
                intent_result = await classify(transcript)
                await _send_json(websocket, "intent", intent_result)

                response_hint = intent_result.get("tagalog_response_hint", "")

                # Step 2: clarification needed → speak the question and stop
                if intent_result.get("clarification_needed"):
                    question = intent_result.get("clarification_question", response_hint)
                    audio = await text_to_audio(question)
                    if audio:
                        await websocket.send_bytes(audio)
                    _log_interaction(transcript, "UNCLEAR", question)
                    continue

                # Step 3: low confidence → just echo back, don't dispatch
                if intent_result.get("confidence", 0) < 0.7:
                    audio = await text_to_audio(response_hint)
                    if audio:
                        await websocket.send_bytes(audio)
                    _log_interaction(transcript, intent_result.get("intent", "?"), response_hint)
                    continue

                # Step 4: HITL gate — consequential write/trigger actions need
                # explicit user confirmation before the pipeline fires.
                action = intent_result.get("action", "")
                if action in _HITL_REQUIRED:
                    confirm_q = f"Sigurado ka? I-{action.replace('_', ' ')} na ngayon?"
                    await _send_json(websocket, "confirmation_required", {
                        "action":   action,
                        "question": confirm_q,
                    })
                    audio = await text_to_audio(confirm_q)
                    if audio:
                        await websocket.send_bytes(audio)

                    # Wait for a single confirm/cancel reply
                    try:
                        confirm_raw = await websocket.receive_text()
                        confirm_msg = json.loads(confirm_raw)
                    except (json.JSONDecodeError, WebSocketDisconnect):
                        _log_interaction(transcript, action, "confirmation_cancelled")
                        continue

                    if confirm_msg.get("type") != "confirm" or not confirm_msg.get("confirmed"):
                        cancel_msg = "Sige, hindi na itutuloy."
                        await _send_json(websocket, "action_cancelled", {"action": action})
                        audio = await text_to_audio(cancel_msg)
                        if audio:
                            await websocket.send_bytes(audio)
                        _log_interaction(transcript, action, "cancelled_by_user")
                        continue

                # Step 5: dispatch the (confirmed) action
                action_result = await dispatch(intent_result)
                await _send_json(websocket, "action_result", action_result)

                # Step 6: speak the Tagalog confirmation
                if response_hint:
                    audio = await text_to_audio(response_hint)
                    if audio:
                        await websocket.send_bytes(audio)

                _log_interaction(transcript, intent_result.get("intent", "?"), response_hint)

    except WebSocketDisconnect:
        logger.info("voice_ws disconnected client=%s", websocket.client)
    except Exception as exc:
        logger.error("voice_ws fatal error=%s", exc)
        try:
            await websocket.close(code=1011)
        except Exception:
            pass
