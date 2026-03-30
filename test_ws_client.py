#!/usr/bin/env python3
"""Quick WebSocket client test."""
import asyncio
import json
import websockets

async def test():
    API_KEY = "dev-key-123"
    
    # First create a session
    import httpx
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "http://127.0.0.1:8005/sessions/",
            headers={"Authorization": f"Bearer {API_KEY}"},
            json={"agent_id": "redteam_agent", "mode": "agentic"},
            timeout=10.0
        )
        session_id = resp.json()["session_id"]
        print(f"Session: {session_id}")
    
    # Connect WebSocket
    uri = f"ws://127.0.0.1:8005/ws/session/{session_id}/stream"
    async with websockets.connect(uri, ping_interval=None) as ws:
        # Auth
        await ws.send(json.dumps({"type": "auth", "token": API_KEY}))
        msg = await ws.recv()
        print(f"Auth response: {msg}")
        
        # Send prompt
        await ws.send(json.dumps({"type": "input", "message": "Say hi"}))
        print("Sent prompt, waiting for response...")
        
        # Collect all responses for 60 seconds
        try:
            for i in range(60):
                msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
                data = json.loads(msg)
                print(f"  [{i}] {data.get('type')}: {str(data.get('message', ''))[:60]}")
                if data.get("type") == "agent_response" and not data.get("streaming", True):
                    print("Got final response!")
                    break
        except asyncio.TimeoutError:
            print("Timeout waiting for more messages")

if __name__ == "__main__":
    asyncio.run(test())
