import os
import asyncio
import pytest
from httpx import AsyncClient

# This is an integration test intended to run against a live server.
# To run this, start the Uvicorn server first:
# python -m cai.server.run_server

SERVER_URL = os.environ.get("CAI_TEST_SERVER_URL", "http://127.0.0.1:8000")
API_KEY = os.environ.get("CAI_SERVER_API_KEY", "dev-key-123")
HEADERS = {"Authorization": f"Bearer {API_KEY}"}

@pytest.mark.asyncio
async def test_end_to_end_session_flow():
    """
    Tests the full client -> server HTTP progression without websocket streams.
    Ensures that session creation, capability querying, and prompt injection work.
    """
    async with AsyncClient(base_url=SERVER_URL, headers=HEADERS) as client:
        # 1. Health check
        resp = await client.get("/health")
        assert resp.status_code == 200
        
        # 2. Query Agents
        resp = await client.get("/agents/")
        assert resp.status_code == 200
        assert len(resp.json()["agents"]) > 0
        
        # 3. Create Session
        resp = await client.post("/sessions/", json={"agent_id": "pentester", "mode": "agentic"})
        assert resp.status_code == 201
        session_id = resp.json()["session_id"]
        assert session_id is not None
        
        # 4. Inject prompt
        resp = await client.post(f"/sessions/{session_id}/prompt", json={"prompt": "Say hello world!"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "queued"
        
        # 5. Clean up session
        resp = await client.delete(f"/sessions/{session_id}")
        assert resp.status_code == 204
