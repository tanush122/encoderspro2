import os
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

# --- Request Models ---

class SessionCreateRequest(BaseModel):
    agent_id: str = "pentester"
    model_name: Optional[str] = None  # Will use CAI_MODEL env var if not provided
    mode: str = "agentic"

class PromptRequest(BaseModel):
    prompt: str
    target_scope: Optional[str] = None

class ModeChangeRequest(BaseModel):
    mode: str

class McpConnectRequest(BaseModel):
    server_name: str
    command: str
    args: List[str] = Field(default_factory=list)
    env: Dict[str, str] = Field(default_factory=dict)

# --- Response Models ---

class SessionResponse(BaseModel):
    session_id: str
    agent_id: str
    mode: str
    status: str

class ErrorResponse(BaseModel):
    error: str

class AgentInfo(BaseModel):
    id: str
    description: str
    capabilities: List[str]

class AgentListResponse(BaseModel):
    agents: List[AgentInfo]
