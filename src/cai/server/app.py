import sys
import logging
from fastapi import FastAPI

# Force UTF-8 on Windows so agent emoji / Unicode output doesn't raise
# UnicodeEncodeError when printed to the console inside uvicorn workers.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from fastapi.middleware.cors import CORSMiddleware
from cai.server.routes import sessions

from cai.server.routes import agents, prompt
from cai.server.ws import handler as ws_handler

logging.basicConfig(level=logging.INFO)

# Disable OpenAI SDK tracing — we use litellm/Groq which don't support
# the OpenAI tracing endpoint, causing non-fatal 401 errors that block turns.
from cai.sdk.agents import set_tracing_disabled
set_tracing_disabled(True)


app = FastAPI(
    title="Pentellia Engine API",
    description="REST & WebSocket API wrapping the CAI framework for remote operator sessions.",
    version="0.1.0"
)

# Allow client SDK or web panels to connect
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Routers
app.include_router(sessions.router)
app.include_router(agents.router)
app.include_router(prompt.router)
app.add_api_websocket_route("/ws/session/{session_id}/stream", ws_handler.websocket_endpoint)

@app.get("/health", tags=["system"])
async def health_check():
    """Liveness probe."""
    return {"status": "ok", "engine": "cai-pentellia"}
