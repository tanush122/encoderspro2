from fastapi import APIRouter, Depends
from cai.server.auth import get_api_key
from cai.server.models import AgentListResponse, AgentInfo

router = APIRouter(prefix="/agents", tags=["agents"])

@router.get("/", response_model=AgentListResponse)
async def list_agents(token: str = Depends(get_api_key)):
    """
    Returns available personas and execution templates.
    """
    return AgentListResponse(agents=[
        AgentInfo(
            id="pentester",
            description="Default Python offensive agent with MCP and Linux tools.",
            capabilities=["mcp", "shell", "python"]
        ),
        AgentInfo(
            id="recon",
            description="Specialized Phase 2B discovery agent.",
            capabilities=["nmap", "websearch"]
        )
    ])
