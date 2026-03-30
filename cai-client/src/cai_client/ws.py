import asyncio
import json
import logging
import websockets
from typing import Callable, Coroutine, Any
from .config import config

logger = logging.getLogger(__name__)

class ContentRenderer:
    """
    Abstract renderer that updates the UI depending on payload style.
    Bound dynamically by repl.py during initialization.
    """
    def print_output(self, message: str, style: str): pass
    def print_agent_update(self, agent: str, message: str, streaming: bool): pass
    def print_system(self, message: str): pass

class CaiWebsocketClient:
    """
    Stateful WebSocket connection for streaming Pentellia I/O interactions.
    """

    def __init__(self, session_id: str, renderer: ContentRenderer):
        self.session_id = session_id
        self.renderer = renderer
        self.url = f"{config.ws_url}/ws/session/{session_id}/stream"
        self.ws = None

        # Async hooks that REPL can supply for interactive prompting
        self.ask_yn_hook: Callable[[str], Coroutine[Any, Any, bool]] = None
        self.ask_password_hook: Callable[[str], Coroutine[Any, Any, str]] = None

    async def connect_and_listen(self):
        """
        Connects to the server and handles the real-time event loop.
        Uses ping_interval and ping_timeout to maintain connection liveness.
        """
        headers = {"Authorization": f"Bearer {config.api_key}"}

        try:
            # Configure WebSocket with ping/pong to keep connection alive
            async with websockets.connect(
                self.url, 
                additional_headers=headers,
                ping_interval=20,    # Send ping every 20 seconds
                ping_timeout=30,     # Wait 30 seconds for pong response
                close_timeout=10     # Timeout for close handshake
            ) as ws:
                self.ws = ws
                try:
                    # Perform handshake auth
                    await ws.send(json.dumps({
                        "type": "auth",
                        "token": config.api_key
                    }))

                    # Wait for frames and dispatch to proper UI renderers
                    async for message in ws:
                        try:
                            data = json.loads(message)
                            await self._handle_frame(data)
                        except json.JSONDecodeError:
                            logger.error(f"Received malformed WS frame: {message}")
                finally:
                    # Always clear the reference so send_input doesn't use a dead socket
                    self.ws = None

        except websockets.exceptions.ConnectionClosed as e:
            self.renderer.print_system(f"Connection closed by server: {e}")
        except Exception as e:
            self.renderer.print_system(f"WebSocket error: {e}")

    async def send_input(self, text: str):
        """Sends user input back to the server Engine."""
        ws = self.ws
        if ws is None:
            logger.warning("send_input called but WebSocket is not connected")
            return
        try:
            payload = {"type": "input", "message": text}
            await ws.send(json.dumps(payload))
        except websockets.exceptions.WebSocketException as exc:
            logger.error(f"send_input failed: {exc}")
            self.ws = None

    async def _handle_frame(self, data: dict):
        """Dispatches the event to the correct local hook/renderer."""
        msg_type = data.get("type")

        if msg_type == "output":
            self.renderer.print_output(data.get("message", ""), data.get("style", "normal"))

        elif msg_type == "agent_response":
            self.renderer.print_agent_update(
                data.get("agent", "CAI"),
                data.get("message", ""),
                data.get("streaming", False)
            )

        elif msg_type == "system":
            self.renderer.print_system(data.get("message", ""))

        elif msg_type == "error":
            self.renderer.print_output(data.get("message", ""), "error")

        elif msg_type == "ping":
            # Server-side ping, respond with pong to keep connection alive
            if self.ws:
                try:
                    await self.ws.send(json.dumps({"type": "pong"}))
                except Exception:
                    pass

        elif msg_type == "pong":
            # Response to our ping, connection is healthy
            pass

        elif msg_type == "prompt_yn" and self.ask_yn_hook:
            prompt_id = data.get("prompt_id")
            result = await self.ask_yn_hook(data.get("message", ""))
            if self.ws:
                await self.ws.send(json.dumps({
                    "type": "response_yn",
                    "prompt_id": prompt_id,
                    "value": result
                }))

        elif msg_type == "prompt_password" and self.ask_password_hook:
            prompt_id = data.get("prompt_id")
            pwd = await self.ask_password_hook(data.get("message", ""))
            if self.ws:
                await self.ws.send(json.dumps({
                    "type": "response_password",
                    "prompt_id": prompt_id,
                    "value": pwd
                }))

        elif msg_type == "tool_stream":
            event = data.get("event")
            tool_name = data.get("tool_name", "tool")
            content = data.get("output", "")
            if event == "start":
                self.renderer.print_output(f"[>] {tool_name} ...", "subtle")
            elif event == "update":
                if content:
                    self.renderer.print_output(content, "subtle")
            elif event == "finish":
                self.renderer.print_output(f"[[OK]] {tool_name} done", "subtle")
