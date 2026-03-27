from fastapi import APIRouter, Depends, HTTPException
from cai.server.auth import get_api_key
from cai.server.models import PromptRequest, ErrorResponse
from cai.server.session_store import session_store
import asyncio

router = APIRouter(prefix="/sessions", tags=["prompt"])

@router.post("/{session_id}/prompt")
async def send_prompt(session_id: str, request: PromptRequest, token: str = Depends(get_api_key)):
    """
    Synchronously injects a prompt into an active session.
    Note: For true streaming, clients should use the WebSocket endpoint instead.
    """
    session = session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
        
    # Launch async turn execution
    asyncio.create_task(
        session_store.run_turn(
            session_id=session.session_id,
            user_input=request.prompt,
            stream=False
        )
    )
    
    return {"status": "queued", "prompt": request.prompt}
