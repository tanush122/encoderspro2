"""
Server I/O Provider — WebSocket transport implementation.

Sends all engine output as structured JSON messages over a
WebSocket connection. Input methods (get_input, prompt_yn,
prompt_password) use an async Future pattern: the server sends
a prompt message to the client, then awaits the client's
response on the same connection.

WebSocket Message Protocol
--------------------------

Server → Client (outbound):
    {"type": "output",          "style": "<OutputStyle>", "message": "..."}
    {"type": "agent_response",  "agent": "...",  "message": "...", "streaming": bool}
    {"type": "tool_stream",     "event": "start|update|finish", "tool_name": "...",
     "tool_args": {...}, "call_id": "...", "output": "...", "execution_info": {...}}
    {"type": "prompt_yn",       "message": "...", "prompt_id": "..."}
    {"type": "prompt_password",  "message": "...", "prompt_id": "..."}
    {"type": "error",           "message": "..."}

Client → Server (inbound):
    {"type": "input",           "message": "..."}
    {"type": "response_yn",     "prompt_id": "...", "value": true|false}
    {"type": "response_password","prompt_id": "...", "value": "..."}

Security Notes (HITL):
    - prompt_password values are transmitted ONLY over TLS (wss://).
    - The server MUST NOT log, persist, or echo password values.
    - prompt_id prevents prompt-confusion attacks (each prompt has
      a unique correlation ID).
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Any, Callable, Coroutine, Dict, Optional

from cai.core.io_provider import (
    IOProvider,
    OutputStyle,
    ToolStreamEvent,
    ToolStreamPhase,
)


class ServerProvider(IOProvider):
    """
    WebSocket-based IOProvider for the FastAPI server.

    Parameters:
        send_fn:     Async callable that sends a JSON-serializable
                     dict to the connected WebSocket client.
        receive_fn:  Async callable that returns the next parsed
                     JSON message from the client.  Must block until
                     a message is available.
    """

    def __init__(
        self,
        send_fn: Callable[[Dict[str, Any]], Coroutine[Any, Any, None]],
        receive_fn: Callable[[], Coroutine[Any, Any, Dict[str, Any]]],
    ) -> None:
        self._send = send_fn
        self._receive = receive_fn
        self._pending_prompts: Dict[str, asyncio.Future[Any]] = {}

    # ------------------------------------------------------------------ #
    # Output
    # ------------------------------------------------------------------ #

    async def send_output(
        self,
        message: str,
        style: OutputStyle = OutputStyle.INFO,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "output",
            "style": style.value,
            "message": message,
        }
        if metadata:
            payload["metadata"] = metadata
        await self._send(payload)

    async def send_agent_response(
        self,
        agent_name: str,
        message: str,
        *,
        streaming: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "agent_response",
            "agent": agent_name,
            "message": message,
            "streaming": streaming,
        }
        if metadata:
            payload["metadata"] = metadata
        await self._send(payload)

    async def send_tool_stream(self, event: ToolStreamEvent) -> None:
        payload: Dict[str, Any] = {
            "type": "tool_stream",
            "event": event.phase.value,
            "tool_name": event.tool_name,
            "tool_args": event.tool_args,
            "call_id": event.call_id,
            "output": event.output,
        }
        if event.execution_info:
            payload["execution_info"] = event.execution_info
        if event.token_info:
            payload["token_info"] = event.token_info
        await self._send(payload)

    async def send_error(
        self,
        message: str,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "error",
            "message": message,
        }
        if metadata:
            payload["metadata"] = metadata
        await self._send(payload)

    # ------------------------------------------------------------------ #
    # Input
    # ------------------------------------------------------------------ #

    async def get_input(self, prompt: str = "") -> str:
        """
        Request input from the remote client.

        Sends a prompt message then awaits a {"type": "input"} response.
        """
        if prompt:
            await self.send_output(prompt, OutputStyle.PROMPT)

        # Wait for a client message of type "input"
        while True:
            msg = await self._receive()
            if msg.get("type") == "input":
                return msg.get("message", "")
            # Handle other message types that arrive while waiting
            await self._handle_incoming(msg)

    async def prompt_yn(
        self,
        message: str,
        *,
        prompt_id: Optional[str] = None,
    ) -> bool:
        """Send a Y/N prompt and await the client's boolean response."""
        pid = prompt_id or str(uuid.uuid4())
        await self._send({
            "type": "prompt_yn",
            "message": message,
            "prompt_id": pid,
        })

        # Await a matching response
        while True:
            msg = await self._receive()
            if (
                msg.get("type") == "response_yn"
                and msg.get("prompt_id") == pid
            ):
                return bool(msg.get("value", False))
            await self._handle_incoming(msg)

    async def prompt_password(
        self,
        message: str,
        *,
        prompt_id: Optional[str] = None,
    ) -> str:
        """
        Securely request a password from the remote client.

        **SECURITY CONTRACT**:
            - The password is transmitted ONLY over TLS (wss://).
            - The server NEVER logs, stores, or echoes the password.
            - The value is discarded immediately after use.
        """
        pid = prompt_id or str(uuid.uuid4())
        await self._send({
            "type": "prompt_password",
            "message": message,
            "prompt_id": pid,
        })

        while True:
            msg = await self._receive()
            if (
                msg.get("type") == "response_password"
                and msg.get("prompt_id") == pid
            ):
                # **NEVER log this value**
                return msg.get("value", "")
            await self._handle_incoming(msg)

    # ------------------------------------------------------------------ #
    # Internal
    # ------------------------------------------------------------------ #

    async def _handle_incoming(self, msg: Dict[str, Any]) -> None:
        """
        Process an incoming message that arrived while we were
        waiting for a specific response type.

        Override in subclasses to handle additional message types.
        """
        # Default: silently discard unknown message types.
        # In production, we may want to queue them or log a warning.
        pass
