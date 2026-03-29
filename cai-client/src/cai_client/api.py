import httpx
from typing import Dict, Any, List, Optional
from .config import config

class CaiApiClient:
    """
    REST API client for communicating with the Pentellia Server.
    Handles session creation, querying agents, and MCP connections.
    """
    
    def __init__(self):
        self.base_url = config.server_url
        self.headers = {"Authorization": f"Bearer {config.api_key}"}

    def _request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        url = f"{self.base_url}{endpoint}"

        with httpx.Client(headers=self.headers, timeout=10.0) as client:
            # Strip Bearer if the server expects it handled differently
            # but current server handler.py expects Bearer token
            response = client.request(method, url, **kwargs)
            response.raise_for_status()

            # 204 No Content won't have JSON
            if response.status_code == 204:
                return {}
            return response.json()

    def get_health(self) -> bool:
        """Checks if the server is reachable."""
        try:
            resp = self._request("GET", "/health")
            return resp.get("status") == "ok"
        except Exception:
            return False

    def list_agents(self) -> List[Dict[str, Any]]:
        """Queries available CAI personas from the server."""
        resp = self._request("GET", "/agents/")
        return resp.get("agents", [])

    def create_session(self, agent_id: str = "redteam_agent", mode: str = "agentic") -> str:
        """Creates a new stateful session. Returns the session_id."""
        payload = {"agent_id": agent_id, "mode": mode, "model_name": None}
        resp = self._request("POST", "/sessions/", json=payload)
        return resp.get("session_id")


    def delete_session(self, session_id: str) -> bool:
        """Terminates a remote session."""
        try:
            self._request("DELETE", f"/sessions/{session_id}")
            return True
        except Exception:
            return False

    def send_prompt_sync(self, session_id: str, prompt: str) -> Dict[str, Any]:
        """
        Sends a prompt synchronously.
        Note: For streaming output, this should be sent across the WS instead.
        """
        payload = {"prompt": prompt}
        return self._request("POST", f"/sessions/{session_id}/prompt", json=payload)
