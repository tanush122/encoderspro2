from cai.agents import get_agent_by_name
try:
    agent = get_agent_by_name("redteam_agent")
    print(f"Success: Agent {agent.name} found.")
except Exception as e:
    print(f"Error: {e}")
