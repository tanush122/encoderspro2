import asyncio
import json
import logging
import os
from fastapi import WebSocket, WebSocketDisconnect
from cai.server.session_store import session_store
from cai.core.server_provider import ServerProvider

logger = logging.getLogger(__name__)

async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint that attaches the client UI to the engine's IOProvider loop.

    Architecture: One coroutine owns all WebSocket receives and fans messages
    out via an asyncio.Queue to the ServerProvider. This prevents race conditions
    where the handler loop and ServerProvider.get_input() compete for the same socket.
    """
    await websocket.accept()

    # Auth
    try:
        auth_msg = await websocket.receive_text()
        data = json.loads(auth_msg)
        if data.get("type") != "auth" or not data.get("token"):
            await websocket.close(code=1008, reason="Missing authentication")
            return
        # Validate token against the configured API key
        expected_key = os.environ.get("CAI_SERVER_API_KEY", "dev-key-123")
        provided_token = str(data.get("token", "")).strip()
        if provided_token != expected_key:
            await websocket.close(code=1008, reason="Invalid authentication token")
            return
    except Exception:
        await websocket.close(code=1008, reason="Authentication failed")
        return

    session = session_store.get_session(session_id)
    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return

    # Single queue: the receive loop puts all messages here;
    # ServerProvider reads from it instead of the raw socket.
    inbox: asyncio.Queue = asyncio.Queue()

    async def async_send(payload: dict):
        await websocket.send_text(json.dumps(payload))

    async def async_recv() -> dict:
        return await inbox.get()

    old_io = session.io
    session.io = ServerProvider(send_fn=async_send, receive_fn=async_recv)

    async def _safe_run_turn(sid: str, msg: str) -> None:
        """Fire-and-forget wrapper: runs one agent turn and forwards errors to the client."""
        import os
        should_stream = os.getenv("CAI_STREAM", "true").lower() == "true"
        try:
            await session_store.run_turn(
                session_id=sid,
                user_input=msg,
                stream=should_stream
            )
        except Exception as exc:
            logger.exception("run_turn failed for session %s: %s", sid, exc)
            try:
                await websocket.send_text(json.dumps({
                    "type": "error",
                    "message": f"Agent error: {exc}"
                }))
            except Exception:
                pass

    try:
        await websocket.send_text(json.dumps({
            "type": "system",
            "message": "Connected to Pentellia Engine."
        }))

        while True:
            raw = await websocket.receive_text()
            payload = json.loads(raw)
            msg_type = payload.get("type")
            logger.info(f"WS [{session_id}] recv: {msg_type}")

            if msg_type == "input":
                user_msg = payload.get("message", "")
                asyncio.create_task(_safe_run_turn(session_id, user_msg))

            elif msg_type in ("response_yn", "response_password"):
                # Route back to the provider which is waiting on inbox.get()
                await inbox.put(payload)

            else:
                # Any other message type — put in inbox for provider to handle
                await inbox.put(payload)

    except WebSocketDisconnect:
        logger.info(f"Client disconnected from session {session_id}")
    finally:
        session.io = old_io
