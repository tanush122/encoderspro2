import json
import logging
from fastapi import WebSocket, WebSocketDisconnect
from cai.server.session_store import session_store
from cai.core.server_provider import ServerProvider

logger = logging.getLogger(__name__)

async def websocket_endpoint(websocket: WebSocket, session_id: str):
    """
    WebSocket endpoint that attaches the client UI to the engine's IOProvider loop.
    All print(), prompt_yn(), and agent generation outputs are routed through
    here as JSON frames.
    """
    await websocket.accept()
    
    # Simple auth check for websocket (expecting first message to be auth token)
    try:
        auth_msg = await websocket.receive_text()
        data = json.loads(auth_msg)
        if data.get("type") != "auth" or not data.get("token"):
            await websocket.close(code=1008, reason="Missing authentication")
            return
    except Exception:
        await websocket.close(code=1008, reason="Authentication failed")
        return

    session = session_store.get_session(session_id)
    if not session:
        await websocket.close(code=4004, reason="Session not found")
        return

    # Attach live websocket hooks to the session's background provider
    async def async_send(msg: str):
        # The ServerProvider already dumps to json string, so we just send text
        await websocket.send_text(msg)
        
    async def async_recv() -> str:
        return await websocket.receive_text()

    old_io = session.io
    session.io = ServerProvider(send_fn=async_send, receive_fn=async_recv)

    try:
        # Inform the client that the stream is ready
        await websocket.send_text(json.dumps({
            "type": "system",
            "message": "Connected to Pentellia Engine."
        }))
        
        # Keep connection alive and route incoming user inputs to the engine
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            msg_type = payload.get("type")
            
            logger.info(f"WS [{session_id}] recv: {msg_type}")
            
            if msg_type == "input":
                # User pressed Enter in REPL. Trigger a turn in the background SessionService.
                user_msg = payload.get("message", "")
                
                # We do NOT await the run_turn directly blocking the websocket receive loop,
                # as the agent may take 10s to reply and we need to pump WS events.
                # Instead, fire and forget as an asyncio task
                import asyncio
                asyncio.create_task(
                    session_store.run_turn(
                        session_id=session_id,
                        user_input=user_msg,
                        stream=True
                    )
                )
            elif msg_type == "response_yn" or msg_type == "response_password":
                # Pass interactive prompt responses back to the IOProvider future
                provider = session.io
                if hasattr(provider, "handle_client_response"):
                    provider.handle_client_response(payload)
            
    except WebSocketDisconnect:
        logger.info(f"Client disconnected from session {session_id}")
    finally:
        # Restore old disconnected state upon client disconnect
        session.io = old_io
