"""
Abstract I/O Provider for CAI.

Defines the contract between CAI's engine and any I/O transport
(terminal, WebSocket, REST, etc.). All output from the engine
flows through an IOProvider implementation; all input is obtained
from it.

This module is intentionally dependency-free (no prompt_toolkit,
no rich, no FastAPI) — concrete providers import their own deps.

Security Notes (HITL):
    - prompt_password() implementations MUST NEVER log or persist
      the password value. Implementations must document this.
    - Passwords are held in memory only for the duration of the
      sudo/tool call and then discarded.
"""

from __future__ import annotations

import asyncio
import threading
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, Optional


# ---------------------------------------------------------------------------
# Enums & data classes
# ---------------------------------------------------------------------------

class OutputStyle(Enum):
    """Semantic output categories understood by all providers."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    SUCCESS = "success"
    DEBUG = "debug"
    AGENT = "agent"           # Agent reasoning / response text
    TOOL_CALL = "tool_call"   # Tool invocation header
    TOOL_OUTPUT = "tool_output"  # Tool execution result
    SYSTEM = "system"         # System-level messages (startup, config)
    PROMPT = "prompt"         # User-facing prompt text
    RAW = "raw"               # Unformatted pass-through


class ToolStreamPhase(Enum):
    """Lifecycle phases of a streaming tool execution."""
    START = "start"
    UPDATE = "update"
    FINISH = "finish"


@dataclass
class ToolStreamEvent:
    """
    A single event in a tool's streaming lifecycle.

    Attributes:
        phase:          START / UPDATE / FINISH
        tool_name:      Name of the tool being executed
        tool_args:      Arguments passed to the tool
        call_id:        Unique identifier for this tool invocation
        output:         Incremental or final output text
        execution_info: Metadata attached on FINISH (status, return_code, etc.)
        token_info:     Agent token/cost info at time of event
    """
    phase: ToolStreamPhase
    tool_name: str
    tool_args: Dict[str, Any] = field(default_factory=dict)
    call_id: str = ""
    output: str = ""
    execution_info: Optional[Dict[str, Any]] = None
    token_info: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Abstract base
# ---------------------------------------------------------------------------

class IOProvider(ABC):
    """
    Abstract interface that every I/O transport must implement.

    The engine calls these methods instead of print() / input() so
    that the same logic works over a terminal, a WebSocket, or any
    future transport.
    """

    # --- Output methods (engine → user) ---

    @abstractmethod
    async def send_output(
        self,
        message: str,
        style: OutputStyle = OutputStyle.INFO,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Send a styled text message to the user.

        Args:
            message:  The text to display / transmit.
            style:    Semantic category (controls formatting in CLI,
                      or message type in WebSocket JSON).
            metadata: Optional extra data (agent name, timestamps, …).
        """

    @abstractmethod
    async def send_agent_response(
        self,
        agent_name: str,
        message: str,
        *,
        streaming: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Send an agent's response text to the user.

        Args:
            agent_name: Name of the responding agent.
            message:    The response content.
            streaming:  True if this is a partial chunk in a stream.
            metadata:   Optional extra data (model, token counts, …).
        """

    @abstractmethod
    async def send_tool_stream(self, event: ToolStreamEvent) -> None:
        """
        Emit a tool-execution lifecycle event.

        Implementations decide how to render START / UPDATE / FINISH
        events (e.g., a live-updating panel in CLI, or JSON messages
        over WebSocket).
        """

    @abstractmethod
    async def send_error(
        self,
        message: str,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Send an error message.  Convenience wrapper around send_output."""

    # --- Input methods (user → engine) ---

    @abstractmethod
    async def get_input(self, prompt: str = "") -> str:
        """
        Obtain free-form text input from the user.

        Args:
            prompt: Display text shown before the input cursor.

        Returns:
            The user's text input.
        """

    @abstractmethod
    async def prompt_yn(
        self,
        message: str,
        *,
        prompt_id: Optional[str] = None,
    ) -> bool:
        """
        Ask the user a Yes / No question.

        Args:
            message:   The question text.
            prompt_id: Unique ID so the server can correlate the
                       response with the correct pending request.

        Returns:
            True for Yes, False for No.
        """

    @abstractmethod
    async def prompt_password(
        self,
        message: str,
        *,
        prompt_id: Optional[str] = None,
    ) -> str:
        """
        Securely obtain a password from the user.

        **SECURITY CONTRACT**:
            - Implementations MUST NOT log the returned value.
            - Implementations MUST NOT persist the returned value.
            - The value MUST be discarded after immediate use.
            - Over-the-wire transport MUST use TLS.

        Args:
            message:   The prompt text (e.g., "[sudo] password: ").
            prompt_id: Correlation ID for async transports.

        Returns:
            The password string.  Caller is responsible for
            zeroing/discarding after use.
        """


# ---------------------------------------------------------------------------
# Global provider registry (thread-safe)
# ---------------------------------------------------------------------------

_provider_lock = threading.Lock()
_current_provider: Optional[IOProvider] = None


def set_io_provider(provider: IOProvider) -> None:
    """
    Register the active IOProvider for the current process.

    Typically called once at startup (CLI entrypoint or server
    session factory).
    """
    global _current_provider
    with _provider_lock:
        _current_provider = provider


def get_io_provider() -> IOProvider:
    """
    Retrieve the currently active IOProvider.

    Raises:
        RuntimeError: If no provider has been registered yet.
    """
    with _provider_lock:
        if _current_provider is None:
            raise RuntimeError(
                "No IOProvider has been registered. "
                "Call set_io_provider() before running the engine."
            )
        return _current_provider


def _has_io_provider() -> bool:
    """Check whether an IOProvider is currently registered (internal use)."""
    with _provider_lock:
        return _current_provider is not None


# ---------------------------------------------------------------------------
# Sync helper – allows non-async code to send output
# ---------------------------------------------------------------------------

def sync_send_output(
    message: str,
    style: OutputStyle = OutputStyle.INFO,
    *,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    """
    Fire-and-forget output from synchronous code.

    Uses the running event loop if available, otherwise creates a
    new one.  This bridges legacy print()-based code paths during
    the migration period.
    """
    if not _has_io_provider():
        # Graceful fallback: if no provider is set, fall through to
        # print so that the code doesn't crash during bootstrap.
        print(message)
        return

    provider = get_io_provider()
    coro = provider.send_output(message, style, metadata=metadata)

    try:
        loop = asyncio.get_running_loop()
        # We're inside an async context — schedule the coroutine
        loop.create_task(coro)
    except RuntimeError:
        # No running loop — run synchronously
        asyncio.run(coro)


def sync_send_agent_response(
    agent_name: str,
    message: str,
    *,
    streaming: bool = False,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    if not _has_io_provider():
        if streaming:
            import sys
            sys.stdout.write(message)
            sys.stdout.flush()
        else:
            print(f"[{agent_name}] {message}")
        return
        
    provider = get_io_provider()
    coro = provider.send_agent_response(agent_name, message, streaming=streaming, metadata=metadata)
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(coro)
    except RuntimeError:
        asyncio.run(coro)


def sync_send_tool_stream(event: ToolStreamEvent) -> None:
    if not _has_io_provider():
        # Fallback silent or minimal print
        return
        
    provider = get_io_provider()
    coro = provider.send_tool_stream(event)
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(coro)
    except RuntimeError:
        asyncio.run(coro)

