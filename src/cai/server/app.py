import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from cai.server.routes import sessions

from cai.server.routes import agents, prompt
from cai.server.ws import handler as ws_handler

logging.basicConfig(level=logging.INFO)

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
