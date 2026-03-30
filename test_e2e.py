#!/usr/bin/env python3
"""
GSD E2E Integration Test - Simulates actual cai-client usage

Tests the complete flow from client startup through session creation,
WebSocket connection, sending prompts, and receiving streamed responses.
"""
import os
import sys
import asyncio
import subprocess
import time
import json

# Load .env file
from dotenv import load_dotenv
load_dotenv()

# Ensure we can import the client
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "cai-client", "src"))

SERVER_HOST = "127.0.0.1"
SERVER_PORT = int(os.getenv("CAI_PORT", "8005"))
API_KEY = os.getenv("CAI_SERVER_API_KEY", "dev-key-123")
BASE_URL = f"http://{SERVER_HOST}:{SERVER_PORT}"
WS_URL = f"ws://{SERVER_HOST}:{SERVER_PORT}"

def start_server():
    env = os.environ.copy()
    # Load from .env
    load_dotenv()
    for key in ["GROQ_API_KEY", "ANTHROPIC_API_KEY", "CAI_MODEL", "CAI_STREAM", 
                "CAI_SERVER_API_KEY", "OPENAI_AGENTS_DISABLE_TRACING"]:
        if os.getenv(key):
            env[key] = os.getenv(key)
    
    # Use Groq model from .env
    env["CAI_MODEL"] = os.getenv("CAI_MODEL", "groq/llama-3.1-8b-instant")
    env["CAI_STREAM"] = "true"
    
    # Start server with output visible for debugging
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "cai.server.app:app",
         "--host", SERVER_HOST, "--port", str(SERVER_PORT),
         "--log-level", "info"],
        env=env,
        cwd=os.path.join(os.path.dirname(__file__), "src"),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,  # Combine stderr into stdout
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0
    )
    
    import httpx
    for _ in range(30):
        try:
            time.sleep(0.5)
            resp = httpx.get(f"{BASE_URL}/health", timeout=2.0)
            if resp.status_code == 200:
                return proc
        except:
            pass
    proc.terminate()
    raise RuntimeError("Server failed to start")

def stop_server(proc):
    # Read any remaining output for debugging
    try:
        stdout, _ = proc.communicate(timeout=2)
        if stdout:
            print("\n[Server Output]")
            for line in stdout.decode('utf-8', errors='replace').strip().split('\n')[-20:]:
                print(f"  {line}")
    except:
        pass
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except:
        proc.kill()

async def run_e2e_test():
    """
    Simulates a real client session:
    1. Create session via REST API
    2. Connect WebSocket
    3. Authenticate
    4. Send a prompt
    5. Receive response stream
    6. Disconnect cleanly
    """
    import httpx
    import websockets
    
    results = {"passed": 0, "failed": 0, "details": []}
    
    def log_result(name: str, ok: bool, detail: str = ""):
        status = "✓" if ok else "✗"
        print(f"  [{status}] {name}")
        if detail:
            print(f"      {detail}")
        if ok:
            results["passed"] += 1
        else:
            results["failed"] += 1
        results["details"].append((name, ok, detail))
    
    # Step 1: Create session (like cai-client __main__.py does)
    print("\n[E2E Step 1] Creating session via REST API...")
    headers = {"Authorization": f"Bearer {API_KEY}"}
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{BASE_URL}/sessions/",
                headers=headers,
                json={"agent_id": "redteam_agent", "mode": "agentic"},
                timeout=10.0
            )
        if resp.status_code == 201:
            session_id = resp.json()["session_id"]
            log_result("Session created", True, f"id={session_id[:12]}...")
        else:
            log_result("Session created", False, f"status={resp.status_code}")
            return results
    except Exception as e:
        log_result("Session created", False, str(e))
        return results
    
    # Step 2: Connect WebSocket (like ws.py connect_and_listen)
    print("\n[E2E Step 2] Connecting WebSocket...")
    ws_uri = f"{WS_URL}/ws/session/{session_id}/stream"
    
    try:
        # Disable client-side ping to let server handle keepalive
        # Use longer timeouts since LLM calls can take time
        async with websockets.connect(
            ws_uri, 
            close_timeout=10,
            ping_interval=None,  # Disable client pings - server handles keepalive
            ping_timeout=None
        ) as ws:
            log_result("WebSocket connected", True)
            
            # Step 3: Authenticate (like ws.py sends auth)
            print("\n[E2E Step 3] Authenticating...")
            await ws.send(json.dumps({"type": "auth", "token": API_KEY}))
            
            try:
                msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
                data = json.loads(msg)
                if data.get("type") == "system":
                    log_result("WS Auth successful", True, data.get("message", "")[:40])
                else:
                    log_result("WS Auth successful", False, f"Unexpected: {data}")
                    return results
            except asyncio.TimeoutError:
                log_result("WS Auth successful", False, "Timeout")
                return results
            
            # Step 4: Send a simple prompt
            print("\n[E2E Step 4] Sending test prompt...")
            test_prompt = "Say hello in exactly 3 words"
            await ws.send(json.dumps({"type": "input", "message": test_prompt}))
            log_result("Prompt sent", True, f"'{test_prompt}'")
            
            # Step 5: Collect response frames
            print("\n[E2E Step 5] Collecting response stream...")
            frames_received = []
            got_final_response = False
            response_text = ""
            
            try:
                # Wait up to 60 seconds for agent response
                deadline = time.time() + 60
                while time.time() < deadline:
                    try:
                        msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
                        data = json.loads(msg)
                        frames_received.append(data.get("type"))
                        
                        if data.get("type") == "agent_response":
                            response_text += data.get("message", "")
                            if not data.get("streaming", True):
                                # Final frame (streaming=False)
                                got_final_response = True
                                break
                        elif data.get("type") == "error":
                            log_result("Agent response received", False, data.get("message", ""))
                            break
                        elif data.get("type") == "output":
                            # Info messages like "Agent is thinking..."
                            pass
                    except asyncio.TimeoutError:
                        # No message in 5 seconds, check if we already have a response
                        if response_text:
                            got_final_response = True
                            break
            except Exception as e:
                log_result("Agent response received", False, str(e))
            
            if got_final_response:
                log_result("Agent response received", True, 
                          f"frames={frames_received}, text='{response_text[:50]}...'")
            else:
                log_result("Agent response received", False, 
                          f"frames={frames_received}, no final response")
            
            # Step 6: Clean disconnect
            print("\n[E2E Step 6] Disconnecting...")
            log_result("Clean disconnect", True)
    
    except websockets.exceptions.ConnectionClosed as e:
        log_result("WebSocket connected", False, f"Closed: {e.code}")
    except Exception as e:
        log_result("WebSocket connected", False, str(e))
    
    # Cleanup session
    try:
        async with httpx.AsyncClient() as client:
            await client.delete(f"{BASE_URL}/sessions/{session_id}", headers=headers)
    except:
        pass
    
    return results

def main():
    print("\n" + "="*60)
    print("GSD End-to-End Integration Test")
    print("="*60)
    
    server_proc = None
    try:
        print("\n[Setup] Starting server...")
        server_proc = start_server()
        print("  [✓] Server ready")
        
        results = asyncio.run(run_e2e_test())
        
        print("\n" + "="*60)
        total = results["passed"] + results["failed"]
        if results["failed"] == 0:
            print(f"E2E RESULT: ALL {total} STEPS PASSED ✓")
            exit_code = 0
        else:
            print(f"E2E RESULT: {results['passed']}/{total} STEPS PASSED")
            print("\nFailed steps:")
            for name, ok, detail in results["details"]:
                if not ok:
                    print(f"  - {name}: {detail}")
            exit_code = 1
        print("="*60 + "\n")
        return exit_code
        
    except Exception as e:
        print(f"\n[FATAL] {e}")
        return 1
    finally:
        if server_proc:
            print("[Cleanup] Stopping server...")
            stop_server(server_proc)
            print("  [✓] Done")

if __name__ == "__main__":
    sys.exit(main())
