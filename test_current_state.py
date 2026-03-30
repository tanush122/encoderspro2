#!/usr/bin/env python3
"""
GSD Autonomous Loop - Comprehensive Client-Server Test Suite

Tests REST Auth + WebSocket Streaming between cai-client and the FastAPI server.
"""
import os
import sys
import asyncio
import subprocess
import time
import json

from dotenv import load_dotenv
load_dotenv()

# Test configuration - use values from .env or defaults
SERVER_HOST = "127.0.0.1"
SERVER_PORT = 8765
API_KEY = os.getenv("CAI_SERVER_API_KEY", "dev-key-123")
BASE_URL = f"http://{SERVER_HOST}:{SERVER_PORT}"
WS_URL = f"ws://{SERVER_HOST}:{SERVER_PORT}"

class TestResults:
    def __init__(self):
        self.results = []
        self.failures = []
    
    def add(self, name: str, ok: bool, detail: str = ""):
        status = "✓" if ok else "✗"
        print(f"  [{status}] {name}")
        if detail:
            print(f"      {detail}")
        self.results.append((name, ok))
        if not ok:
            self.failures.append((name, detail))
    
    def summary(self) -> int:
        passed = sum(1 for _, ok in self.results if ok)
        total = len(self.results)
        print("\n" + "="*60)
        if passed == total:
            print(f"RESULT: ALL {total} TESTS PASSED ✓")
        else:
            print(f"RESULT: {passed}/{total} TESTS PASSED")
            print("\nFAILURES:")
            for name, detail in self.failures:
                print(f"  - {name}: {detail}")
        print("="*60 + "\n")
        return 0 if passed == total else 1

def start_server():
    """Start the CAI server and wait until ready."""
    env = os.environ.copy()
    # Pass through all env vars needed for the server
    env["CAI_SERVER_API_KEY"] = API_KEY
    env["CAI_STREAM"] = "true"
    for key in ["GROQ_API_KEY", "ANTHROPIC_API_KEY", "CAI_MODEL", "OPENAI_AGENTS_DISABLE_TRACING"]:
        if os.getenv(key):
            env[key] = os.getenv(key)
    
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "cai.server.app:app", 
         "--host", SERVER_HOST, "--port", str(SERVER_PORT)],
        env=env,
        cwd=os.path.join(os.path.dirname(__file__), "src"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    )
    
    import httpx
    for _ in range(30):
        try:
            time.sleep(0.5)
            resp = httpx.get(f"{BASE_URL}/health", timeout=2.0)
            if resp.status_code == 200:
                return proc
        except Exception:
            pass
    
    proc.terminate()
    raise RuntimeError("Server failed to start")

def stop_server(proc):
    """Stop the server process."""
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        proc.kill()

# =============================================================================
# REST API TESTS
# =============================================================================

def test_rest_health(results: TestResults):
    import httpx
    try:
        resp = httpx.get(f"{BASE_URL}/health", timeout=5.0)
        ok = resp.status_code == 200 and resp.json().get("status") == "ok"
        results.add("REST: /health endpoint", ok)
    except Exception as e:
        results.add("REST: /health endpoint", False, str(e))

def test_rest_no_auth(results: TestResults):
    import httpx
    try:
        resp = httpx.get(f"{BASE_URL}/agents/", timeout=5.0)
        ok = resp.status_code in (401, 403)
        results.add("REST: Rejects unauthenticated requests", ok, f"status={resp.status_code}")
    except Exception as e:
        results.add("REST: Rejects unauthenticated requests", False, str(e))

def test_rest_wrong_auth(results: TestResults):
    import httpx
    try:
        headers = {"Authorization": "Bearer wrong-key"}
        resp = httpx.get(f"{BASE_URL}/agents/", headers=headers, timeout=5.0)
        ok = resp.status_code == 401
        results.add("REST: Rejects wrong API key", ok, f"status={resp.status_code}")
    except Exception as e:
        results.add("REST: Rejects wrong API key", False, str(e))

def test_rest_correct_auth(results: TestResults):
    import httpx
    try:
        headers = {"Authorization": f"Bearer {API_KEY}"}
        resp = httpx.get(f"{BASE_URL}/agents/", headers=headers, timeout=5.0)
        ok = resp.status_code == 200 and "agents" in resp.json()
        results.add("REST: Accepts correct API key", ok)
    except Exception as e:
        results.add("REST: Accepts correct API key", False, str(e))

def test_rest_create_session(results: TestResults) -> str:
    import httpx
    try:
        headers = {"Authorization": f"Bearer {API_KEY}"}
        payload = {"agent_id": "redteam_agent", "mode": "agentic"}
        resp = httpx.post(f"{BASE_URL}/sessions/", headers=headers, json=payload, timeout=10.0)
        if resp.status_code == 201:
            session_id = resp.json().get("session_id")
            results.add("REST: Create session", True, f"id={session_id[:8]}...")
            return session_id
        else:
            results.add("REST: Create session", False, f"status={resp.status_code}")
            return None
    except Exception as e:
        results.add("REST: Create session", False, str(e))
        return None

# =============================================================================
# WEBSOCKET TESTS
# =============================================================================

async def test_ws_no_auth(results: TestResults):
    """Test that WebSocket rejects connections without auth."""
    try:
        import websockets
        uri = f"{WS_URL}/ws/session/fake-session-id/stream"
        async with websockets.connect(uri) as ws:
            # Send a non-auth message first
            await ws.send(json.dumps({"type": "input", "message": "test"}))
            # Server should close connection
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
                results.add("WS: Rejects without auth handshake", False, f"Got: {msg[:50]}")
            except websockets.exceptions.ConnectionClosed as e:
                results.add("WS: Rejects without auth handshake", True, f"code={e.code}")
    except websockets.exceptions.ConnectionClosed as e:
        results.add("WS: Rejects without auth handshake", True, f"code={e.code}")
    except Exception as e:
        results.add("WS: Rejects without auth handshake", False, str(e))

async def test_ws_wrong_token(results: TestResults, session_id: str):
    """Test that WebSocket rejects wrong auth token."""
    if not session_id:
        results.add("WS: Rejects wrong token", False, "No session_id")
        return
    try:
        import websockets
        uri = f"{WS_URL}/ws/session/{session_id}/stream"
        async with websockets.connect(uri) as ws:
            await ws.send(json.dumps({"type": "auth", "token": "wrong-token"}))
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=3.0)
                results.add("WS: Rejects wrong token", False, f"Got: {msg[:50]}")
            except websockets.exceptions.ConnectionClosed as e:
                ok = e.code == 1008  # Policy violation
                results.add("WS: Rejects wrong token", ok, f"code={e.code}")
    except websockets.exceptions.ConnectionClosed as e:
        ok = e.code == 1008
        results.add("WS: Rejects wrong token", ok, f"code={e.code}")
    except Exception as e:
        results.add("WS: Rejects wrong token", False, str(e))

async def test_ws_correct_auth(results: TestResults, session_id: str):
    """Test that WebSocket accepts correct auth and sends system message."""
    if not session_id:
        results.add("WS: Accepts correct auth", False, "No session_id")
        return
    try:
        import websockets
        uri = f"{WS_URL}/ws/session/{session_id}/stream"
        async with websockets.connect(uri) as ws:
            # Send correct auth
            await ws.send(json.dumps({"type": "auth", "token": API_KEY}))
            
            # Should receive system message
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
                data = json.loads(msg)
                ok = data.get("type") == "system"
                results.add("WS: Accepts correct auth", ok, f"type={data.get('type')}")
            except asyncio.TimeoutError:
                results.add("WS: Accepts correct auth", False, "Timeout waiting for system msg")
    except websockets.exceptions.ConnectionClosed as e:
        results.add("WS: Accepts correct auth", False, f"Closed: code={e.code} reason={e.reason}")
    except Exception as e:
        results.add("WS: Accepts correct auth", False, str(e))

async def test_ws_send_receive(results: TestResults, session_id: str):
    """Test sending input and receiving agent response over WebSocket."""
    if not session_id:
        results.add("WS: Send/Receive flow", False, "No session_id")
        return
    try:
        import websockets
        uri = f"{WS_URL}/ws/session/{session_id}/stream"
        async with websockets.connect(uri) as ws:
            # Auth handshake
            await ws.send(json.dumps({"type": "auth", "token": API_KEY}))
            
            # Wait for system message
            msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
            data = json.loads(msg)
            if data.get("type") != "system":
                results.add("WS: Send/Receive flow", False, f"Expected system, got {data.get('type')}")
                return
            
            # Send a simple input
            await ws.send(json.dumps({"type": "input", "message": "echo hello"}))
            
            # Wait for ANY response (output, agent_response, error, etc.)
            received_types = []
            got_response = False
            try:
                for _ in range(20):  # Max 20 messages or 30 seconds
                    msg = await asyncio.wait_for(ws.recv(), timeout=30.0)
                    data = json.loads(msg)
                    received_types.append(data.get("type"))
                    
                    if data.get("type") in ("agent_response", "output", "error"):
                        got_response = True
                        # Don't break - keep collecting to see the full flow
                        if data.get("type") == "agent_response" and not data.get("streaming", True):
                            # Final response (streaming=False) signals turn complete
                            break
            except asyncio.TimeoutError:
                pass
            
            if got_response:
                results.add("WS: Send/Receive flow", True, f"types={received_types}")
            else:
                results.add("WS: Send/Receive flow", False, f"No response. types={received_types}")
                
    except websockets.exceptions.ConnectionClosed as e:
        results.add("WS: Send/Receive flow", False, f"Closed: code={e.code}")
    except Exception as e:
        results.add("WS: Send/Receive flow", False, str(e))

# =============================================================================
# MAIN
# =============================================================================

async def run_ws_tests(results: TestResults, session_id: str):
    """Run all WebSocket tests."""
    await test_ws_no_auth(results)
    await test_ws_wrong_token(results, session_id)
    await test_ws_correct_auth(results, session_id)
    await test_ws_send_receive(results, session_id)

def main():
    print("\n" + "="*60)
    print("GSD Client-Server Integration Test Suite")
    print("="*60 + "\n")
    
    results = TestResults()
    server_proc = None
    
    try:
        print("[Phase 1] Starting server...")
        server_proc = start_server()
        print("  [✓] Server started\n")
        
        print("[Phase 2] REST API Tests...")
        test_rest_health(results)
        test_rest_no_auth(results)
        test_rest_wrong_auth(results)
        test_rest_correct_auth(results)
        session_id = test_rest_create_session(results)
        
        print("\n[Phase 3] WebSocket Tests...")
        asyncio.run(run_ws_tests(results, session_id))
        
    except Exception as e:
        print(f"\n[FATAL] {e}")
        return 1
    finally:
        if server_proc:
            print("\n[Cleanup] Stopping server...")
            stop_server(server_proc)
            print("  [✓] Server stopped")
    
    return results.summary()

if __name__ == "__main__":
    sys.exit(main())
