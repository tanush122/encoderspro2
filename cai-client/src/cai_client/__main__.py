import asyncio
import logging
import sys

# Configure logging for the client
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stderr
)

from .api import CaiApiClient
from .ws import CaiWebsocketClient, ContentRenderer
from .repl import PentelliaRepl

# Disable third-party logging noise
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("websockets").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

async def _async_main():
    api = CaiApiClient()
    
    print("[*] Connecting to Pentellia API...")
    if not api.get_health():
        print("[-] Error: Could not connect to the remote Pentellia Server.")
        print("    Ensure CAI_SERVER_URL and CAI_API_KEY are correct.")
        sys.exit(1)
        
    # Initialize a new session on the server
    session_id = api.create_session()
    print(f"[+] Session created: {session_id}")
    
    # Init blank renderer that will be replaced by REPL
    ws = CaiWebsocketClient(session_id, ContentRenderer())
    repl = PentelliaRepl(api, ws)
    
    # Start the background websocket listener
    ws_task = asyncio.create_task(ws.connect_and_listen())
    
    # Run the interactive terminal loop in the foreground
    await repl.run_loop()
    
    # Cleanup
    ws_task.cancel()
    try:
        await ws_task
    except asyncio.CancelledError:
        pass
    api.delete_session(session_id)

def main():
    try:
        asyncio.run(_async_main())
    except KeyboardInterrupt:
        sys.exit(0)

if __name__ == "__main__":
    main()
