import asyncio
import json
import logging
import os
from fastapi import WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState
from cai.server.session_store import session_store
from cai.core.server_provider import ServerProvider

logger = logging.getLogger(__name__)

async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint that attaches the client UI to the engine's IOProvider loop.

    Architecture: The receive loop runs concurrently with agent execution.
    We use short timeouts on receive to allow periodic connection checks,
    and the agent turn runs in a separate task.
    """
    await websocket.accept()

    # Auth with timeout
    try:
        auth_msg = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
        data = json.loads(auth_msg)
        if data.get("type") != "auth" or not data.get("token"):
            await websocket.close(code=1008, reason="Missing authentication")
            return
        expected_key = os.environ.get("CAI_SERVER_API_KEY", "dev-key-123")
        provided_token = str(data.get("token", "")).strip()
        if provided_token != expected_key:
            await websocket.close(code=1008, reason="Invalid authentication token")
            return
    except asyncio.TimeoutError:
        await websocket.close(code=1008, reason="Authentication timeout")
        return
    except Exception:
        await websocket.close(code=1008, reason="Authentication failed")
        return

    session = session_store.get_session(session_id)
    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return

    # Message queue for provider
    inbox: asyncio.Queue = asyncio.Queue()
    connected = True
    active_turn: asyncio.Task = None

    async def safe_send(payload: dict):
        """Send JSON payload, handling disconnection gracefully."""
        nonlocal connected
        if not connected:
            return
        try:
            if websocket.client_state == WebSocketState.CONNECTED:
                await websocket.send_text(json.dumps(payload))
        except Exception as e:
            logger.warning(f"Send failed: {e}")
            connected = False

    async def async_recv() -> dict:
        return await inbox.get()

    old_io = session.io
    session.io = ServerProvider(send_fn=safe_send, receive_fn=async_recv)

    async def run_agent_turn(user_msg: str):
        """Execute agent turn with proper error handling."""
        nonlocal connected
        should_stream = os.getenv("CAI_STREAM", "true").lower() == "true"
        try:
            logger.info(f"Starting agent turn for session {session_id}")
            await session_store.run_turn(
                session_id=session_id,
                user_input=user_msg,
                stream=should_stream
            )
            logger.info(f"Agent turn completed for session {session_id}")
        except Exception as exc:
            logger.exception("run_turn failed: %s", exc)
            if connected:
                await safe_send({"type": "error", "message": f"Agent error: {exc}"})

    try:
        await safe_send({"type": "system", "message": "Connected to Pentellia Engine."})

        # Main receive loop - handles messages while agent runs in background
        while connected:
            try:
                # Short timeout allows us to check connection state frequently
                raw = await asyncio.wait_for(websocket.receive_text(), timeout=10.0)
                payload = json.loads(raw)
                msg_type = payload.get("type")
                logger.info(f"WS [{session_id}] recv: {msg_type}")

                if msg_type == "input":
                    # Start agent turn as background task
                    user_msg = payload.get("message", "")
                    if active_turn and not active_turn.done():
                        active_turn.cancel()
                        try:
                            await active_turn
                        except asyncio.CancelledError:
                            pass
                    active_turn = asyncio.create_task(run_agent_turn(user_msg))

                elif msg_type in ("response_yn", "response_password"):
                    await inbox.put(payload)

                elif msg_type == "ping":
                    await safe_send({"type": "pong"})

                elif msg_type == "pong":
                    pass  # Response to our ping

                else:
                    await inbox.put(payload)

            except asyncio.TimeoutError:
                # No message in 10 seconds - connection still alive, continue
                # Check if we're still connected
                if websocket.client_state != WebSocketState.CONNECTED:
                    logger.info(f"WebSocket no longer connected for {session_id}")
                    break
                continue

    except WebSocketDisconnect:
        logger.info(f"Client disconnected from session {session_id}")
    except Exception as e:
        logger.warning(f"WebSocket error: {e}")
    finally:
        connected = False
        if active_turn and not active_turn.done():
            active_turn.cancel()
            try:
                await active_turn
            except asyncio.CancelledError:
                pass
        session.io = old_io
