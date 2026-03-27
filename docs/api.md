# Pentellia Engine API Specification

## Authentication
All requests must include the `Authorization` header.
Format: `Bearer <your-api-key>`

## REST Endpoints

### `GET /health`
Liveness probe to verify the engine is responding.
**Returns 200 OK**: `{"status": "ok", "engine": "cai-pentellia"}`

### `GET /agents/`
Lists all available personas and capabilities loaded into the engine.
**Returns 200 OK**:
```json
{
  "agents": [
    {
      "id": "pentester",
      "description": "Default Python offensive agent...",
      "capabilities": ["mcp", "shell", "python"]
    }
  ]
}
```

### `POST /sessions/`
Initializes a new background execution loop on the engine.
**Body**:
```json
{
  "agent_id": "pentester",
  "mode": "agentic"
}
```
**Returns 201 Created**: `{"session_id": "uuid"}`

### `POST /sessions/{id}/prompt`
Injects a prompt synchronously. Note: responses will not stream.
**Body**: `{"prompt": "Run nmap on 10.0.0.1"}`

### `DELETE /sessions/{id}`
Destroys the session and stops the agent.

---

## WebSocket Stream

### `ws://<server>/sessions/{id}/stream`
The primary multiplexed I/O channel for interactive sessions.

**Server to Client Frames:**
- `{"type": "system", "message": "Connected..."}`
- `{"type": "output", "style": "success", "message": "[+] Scan done"}`
- `{"type": "agent_response", "agent": "pentester", "message": "I found...", "streaming": true}`
- `{"type": "prompt_yn", "message": "Execute root kit?", "prompt_id": "1"}`
- `{"type": "prompt_password", "message": "Sudo req:", "prompt_id": "2"}`

**Client to Server Frames:**
- `{"type": "auth", "token": "key-123"}` -> *Must be first frame sent!*
- `{"type": "input", "message": "Run recon."}`
- `{"type": "response_yn", "prompt_id": "1", "value": true}`
- `{"type": "response_password", "prompt_id": "2", "value": "password123"}`
