import asyncio
import json
import logging
import sys
import os

# Ensure we use 127.0.0.1 explicitly
os.environ["CAI_SERVER_URL"] = "http://127.0.0.1:8000"
os.environ["CAI_API_KEY"] = "dev-key-123"

# Add path to import cai_client
sys.path.append(os.path.join(os.getcwd(), "cai-client", "src"))

from cai_client.api import CaiApiClient
from cai_client.ws import CaiWebsocketClient, ContentRenderer

class TestRenderer(ContentRenderer):
    def print_output(self, message, style):
        print(f"OUTPUT [{style}]: {message}")
    def print_agent_update(self, agent, message, streaming):
        if streaming:
            sys.stdout.write(message)
            sys.stdout.flush()
        else:
            print(f"\nAGENT [{agent}]: {message}")
    def print_system(self, message):
        print(f"SYSTEM: {message}")

async def test_interaction():
    api = CaiApiClient()
    try:
        # Using redteam_agent
        session_id = api.create_session(agent_id="redteam_agent")
        print(f"Created session: {session_id}")
    except Exception as e:
        print(f"Failed to create session: {e}")
        return
    
    renderer = TestRenderer()
    ws = CaiWebsocketClient(session_id, renderer)
    print(f"Connecting to WebSocket: {ws.url}")
    
    # Task to listen for responses
    ws_task = asyncio.create_task(ws.connect_and_listen())
    
    # Wait for connection to be established and auth handshake to finish
    connected = False
    for _ in range(10):
        await asyncio.sleep(1)
        if ws.ws is not None:
            connected = True
            break
    
    if not connected:
        print("Error: Could not connect to WebSocket after 10 seconds.")
        ws_task.cancel()
        return

    print("Sending message: 'how are you'")
    await ws.send_input("how are you")
    
    # Wait for response (up to 30 seconds)
    print("Waiting for response...")
    await asyncio.sleep(25)
    
    ws_task.cancel()
    try:
        await ws_task
    except asyncio.CancelledError:
        pass

if __name__ == "__main__":
    asyncio.run(test_interaction())
