#!/usr/bin/env python3
"""
GSD WebSocket-Only Test - Tests WS transport without LLM dependencies

Creates a minimal FastAPI server that echoes messages back,
to verify the WebSocket transport layer works independently.
"""
import os
import sys
import asyncio
import subprocess
import time
import json
import tempfile

SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8767
API_KEY = "ws-test-key"
WS_URL = f"ws://{SERVER_HOST}:{SERVER_PORT}"

# Minimal mock server that echoes WebSocket messages
MOCK_SERVER_CODE = '''
import asyncio
import json
import os
from fastapi import FastAPI, WebSocket
import uvicorn

app = FastAPI()

API_KEY = os.environ.get("TEST_API_KEY", "ws-test-key")

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.websocket("/ws/session/{session_id}/stream")
async def ws_endpoint(websocket: WebSocket, session_id: str):
    await websocket.accept()
    
    # Auth
    try:
        auth_msg = await asyncio.wait_for(websocket.receive_text(), timeout=10.0)
        data = json.loads(auth_msg)
        if data.get("type") != "auth" or data.get("token") != API_KEY:
            await websocket.close(code=1008, reason="Auth failed")
            return
    except:
        await websocket.close(code=1008, reason="Auth failed")
        return
    
    # Send system message
    await websocket.send_text(json.dumps({
        "type": "system",
        "message": "Connected to mock server"
    }))
    
    # Echo loop with ping handling
    try:
        while True:
            try:
                raw = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
                data = json.loads(raw)
                
                if data.get("type") == "input":
                    # Simulate agent thinking
                    await websocket.send_text(json.dumps({
                        "type": "output",
                        "style": "info",
                        "message": "Agent is thinking..."
                    }))
                    
                    # Small delay to simulate processing
                    await asyncio.sleep(0.5)
                    
                    # Send streaming response
                    user_msg = data.get("message", "")
                    await websocket.send_text(json.dumps({
                        "type": "agent_response",
                        "agent": "MockAgent",
                        "message": f"Echo: {user_msg}",
                        "streaming": True
                    }))
                    
                    # Send final response
                    await websocket.send_text(json.dumps({
                        "type": "agent_response",
                        "agent": "MockAgent",
                        "message": f"Echo: {user_msg}",
                        "streaming": False
                    }))
                    
                elif data.get("type") == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
                    
            except asyncio.TimeoutError:
                # Send ping to keep alive
                await websocket.send_text(json.dumps({"type": "ping"}))
                
    except Exception as e:
        print(f"WS error: {e}")

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("PORT", "8767")))
'''

def main():
    print("\n" + "="*60)
    print("GSD WebSocket Transport Test (Mock Server)")
    print("="*60 + "\n")
    
    # Write mock server to temp file
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(MOCK_SERVER_CODE)
        mock_server_path = f.name
    
    server_proc = None
    try:
        # Start mock server
        print("[1] Starting mock server...")
        env = os.environ.copy()
        env["TEST_API_KEY"] = API_KEY
        env["PORT"] = str(SERVER_PORT)
        
        server_proc = subprocess.Popen(
            [sys.executable, mock_server_path],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
        )
        
        # Wait for server
        import httpx
        for _ in range(20):
            try:
                time.sleep(0.3)
                resp = httpx.get(f"http://{SERVER_HOST}:{SERVER_PORT}/health", timeout=2.0)
                if resp.status_code == 200:
                    print("  [✓] Server ready\n")
                    break
            except:
                pass
        else:
            print("  [✗] Server failed to start")
            return 1
        
        # Run WebSocket test
        print("[2] Testing WebSocket connection...")
        result = asyncio.run(test_websocket())
        
        return 0 if result else 1
        
    finally:
        if server_proc:
            print("\n[Cleanup] Stopping server...")
            server_proc.terminate()
            try:
                server_proc.wait(timeout=3)
            except:
                server_proc.kill()
        os.unlink(mock_server_path)
        print("  [✓] Done")

async def test_websocket():
    import websockets
    
    uri = f"{WS_URL}/ws/session/test-session/stream"
    
    try:
        async with websockets.connect(
            uri,
            ping_interval=20,
            ping_timeout=30,
            close_timeout=5
        ) as ws:
            print("  [✓] Connected\n")
            
            # Auth
            print("[3] Authenticating...")
            await ws.send(json.dumps({"type": "auth", "token": API_KEY}))
            msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
            data = json.loads(msg)
            if data.get("type") == "system":
                print(f"  [✓] Auth OK: {data.get('message')}\n")
            else:
                print(f"  [✗] Unexpected: {data}")
                return False
            
            # Send test message
            print("[4] Sending test message...")
            await ws.send(json.dumps({"type": "input", "message": "Hello World"}))
            print("  [✓] Sent\n")
            
            # Collect responses
            print("[5] Receiving responses...")
            responses = []
            try:
                for _ in range(10):
                    msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
                    data = json.loads(msg)
                    responses.append(data)
                    print(f"  - {data.get('type')}: {data.get('message', '')[:40]}")
                    
                    if data.get("type") == "agent_response" and not data.get("streaming", True):
                        break
            except asyncio.TimeoutError:
                pass
            
            # Verify we got the expected flow
            types = [r.get("type") for r in responses]
            expected = ["output", "agent_response", "agent_response"]
            
            if types == expected:
                print(f"\n  [✓] Response flow correct: {types}\n")
                return True
            else:
                print(f"\n  [✗] Unexpected flow: {types} (expected {expected})\n")
                return False
                
    except Exception as e:
        print(f"  [✗] Error: {e}")
        return False

if __name__ == "__main__":
    sys.exit(main())
