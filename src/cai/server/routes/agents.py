from fastapi import APIRouter, Depends
from cai.server.auth import get_api_key
from cai.server.models import AgentListResponse, AgentInfo

router = APIRouter(prefix="/agents", tags=["agents"])

@router.get("/", response_model=AgentListResponse)
async def list_agents(token: str = Depends(get_api_key)):
    """
    Returns all available CAI agent personas discovered from the agents module.
    """
    try:
        from cai.agents import get_available_agents
        available = get_available_agents()
        agents = []
        for name, agent in available.items():
            description = getattr(agent, "description", "") or getattr(agent, "handoff_description", "") or name
            tools = getattr(agent, "tools", [])
            capabilities = [
                getattr(t, "name", None) or (t.__name__ if callable(t) else None) or type(t).__name__
                for t in tools
            ][:5]
            agents.append(AgentInfo(id=name, description=description, capabilities=capabilities))
    except Exception:
        # Fallback to known defaults if discovery fails
        agents = [
            AgentInfo(id="redteam_agent", description="Red team offensive agent.", capabilities=["shell", "python"]),
            AgentInfo(id="ctf_agent", description="CTF challenge agent.", capabilities=["shell"]),
        ]
    return AgentListResponse(agents=agents)
