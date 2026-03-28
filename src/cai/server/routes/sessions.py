from fastapi import APIRouter, Depends, HTTPException, status
from cai.server.models import SessionCreateRequest, SessionResponse
from cai.server.session_store import session_store
from cai.server.auth import get_api_key
from cai.core.server_provider import ServerProvider

router = APIRouter(prefix="/sessions", tags=["sessions"])

async def noop_send(payload: dict) -> None: pass
async def noop_recv() -> dict: return {}

@router.post("/", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
async def create_session(request: SessionCreateRequest, token: str = Depends(get_api_key)):
    """
    Initializes a new Pentellia agent session on the server.
    """
    try:
        # Create a stub ServerProvider. The real websockets send/recv 
        # Callables will be injected when the client connects to ws/handler.py
        provider = ServerProvider(send_fn=noop_send, receive_fn=noop_recv)
        
        session = session_store.create_session(
            io=provider,
            agent_name=request.agent_id,
            model=request.model_name or None,
        )
        
        return SessionResponse(
            session_id=session.session_id,
            agent_id=session.agent_name,
            mode=session.mode.value,
            status="initialized"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{session_id}", tags=["sessions"])
async def get_session(session_id: str, token: str = Depends(get_api_key)):
    """Returns session info including current state."""
    session = session_store.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session.to_dict()

@router.get("/", tags=["sessions"])
async def list_sessions(token: str = Depends(get_api_key)):
    """Returns all active sessions."""
    return {"sessions": session_store.list_sessions()}

@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(session_id: str, token: str = Depends(get_api_key)):
    """
    Terminates a session.
    """
    success = session_store.remove_session(session_id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
