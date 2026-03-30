import pytest
from fastapi.testclient import TestClient
from cai.server.app import app

client = TestClient(app)

# We use the default hardcoded dev key from auth.py
VALID_HEADERS = {"Authorization": "Bearer dev-key-123"}
INVALID_HEADERS = {"Authorization": "Bearer wrong-key"}

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"

def test_create_session_unauthorized():
    response = client.post("/sessions/", json={"agent_id": "pentester", "mode": "agentic"})
    assert response.status_code == 401

def test_create_session_authorized():
    response = client.post(
        "/sessions/", 
        headers=VALID_HEADERS,
        json={"agent_id": "pentester", "mode": "agentic"}
    )
    assert response.status_code == 201
    data = response.json()
    assert "session_id" in data
    assert data["agent_id"] == "pentester"
    
def test_list_agents():
    response = client.get("/agents/", headers=VALID_HEADERS)
    assert response.status_code == 200
    data = response.json()
    assert len(data["agents"]) >= 2
    # Each agent must have the required fields
    for agent in data["agents"]:
        assert "id" in agent
        assert "description" in agent
