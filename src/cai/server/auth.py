import os
from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader

api_key_header = APIKeyHeader(name="Authorization", auto_error=True)

def get_api_key(api_key_header: str = Security(api_key_header)) -> str:
    """
    Validates the Bearer token sent by the client.
    Expects format: `Bearer <token>` OR just `<token>` if configured that way.
    """
    expected_key = os.environ.get("CAI_SERVER_API_KEY", "dev-key-123")
    
    # Strip Bearer if present
    token = api_key_header.replace("Bearer ", "").strip()
    
    if token != expected_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API Key",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return token
