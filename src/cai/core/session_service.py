"""
Session Service — transport-agnostic session lifecycle management.

Extracts session logic from cli.py into a reusable service that
works identically over CLI, WebSocket, or any future transport.

A *session* encapsulates:
    - An IOProvider (how to talk to the user)
    - The active agent and its configuration
    - Conversation history
    - Operating mode (agentic / offensive)
    - Task iterator state (offensive mode only)

The service does NOT import FastAPI, prompt_toolkit, or any
transport-specific dependency.  It depends only on the CAI SDK
and the core.io_provider abstraction.

Security Notes (HITL):
    - session.run_turn() calls the SDK Runner which may invoke
      tools. Tool execution is subject to CAI's existing guardrails.
    - No autonomous package installation or shell execution is
      initiated by this module.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from cai.core.io_provider import IOProvider, OutputStyle

if TYPE_CHECKING:
    from cai.sdk.agents import Agent
    from cai.sdk.agents.items import TResponseInputItem
    from cai.sdk.agents.result import RunResult, RunResultStreaming

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class SessionMode(Enum):
    """Operating mode of a session."""
    AGENTIC = "agentic"
    OFFENSIVE = "offensive"


class SessionState(Enum):
    """Lifecycle state of a session."""
    CREATED = "created"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    ERROR = "error"


# ---------------------------------------------------------------------------
# Session data class
# ---------------------------------------------------------------------------

@dataclass
class Session:
    """
    Holds all state for a single user session.

    Attributes:
        session_id:    Unique identifier (exposed via API).
        io:            The IOProvider used for this session's I/O.
        agent_name:    Name of the active agent/persona.
        mode:          Current operating mode.
        state:         Lifecycle state.
        model:         LLM model identifier.
        history:       Conversation turn history.
        created_at:    Unix timestamp of session creation.
        last_active:   Unix timestamp of last activity.
        metadata:      Arbitrary extension metadata.
    """
    session_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    io: Optional[IOProvider] = None
    agent_name: str = "redteam_agent"
    mode: SessionMode = SessionMode.AGENTIC
    state: SessionState = SessionState.CREATED
    model: str = field(default_factory=lambda: os.environ.get("CAI_MODEL", "alias1"))
    history: List[Dict[str, Any]] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    last_active: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # Internal — the live Agent instance (not serialized)
    _agent: Optional[Any] = field(default=None, repr=False)
    # Per-session lock to prevent concurrent turns on the same session
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)

    def to_dict(self) -> Dict[str, Any]:
        """Serializable representation (for API responses / persistence)."""
        return {
            "session_id": self.session_id,
            "agent_name": self.agent_name,
            "mode": self.mode.value,
            "state": self.state.value,
            "model": self.model,
            "created_at": self.created_at,
            "last_active": self.last_active,
            "history_length": len(self.history),
            "metadata": self.metadata,
        }


# ---------------------------------------------------------------------------
# Session Service
# ---------------------------------------------------------------------------

class SessionService:
    """
    Manages the lifecycle of agent sessions.

    Usage (CLI entrypoint):
        svc = SessionService()
        session = svc.create_session(io=cli_provider, agent_name="redteam_agent")
        result = await svc.run_turn(session.session_id, "scan 10.0.0.1")

    Usage (Server endpoint):
        svc = SessionService()
        session = svc.create_session(io=ws_provider, agent_name="ctf_agent",
                                     model="gpt-4o")
        result = await svc.run_turn(session.session_id, user_prompt)
    """

    def __init__(self, *, max_concurrent: int = 10) -> None:
        self._sessions: Dict[str, Session] = {}
        self._max_concurrent = max_concurrent
        self._registry_lock = asyncio.Lock()

    # ------------------------------------------------------------------ #
    # Session CRUD
    # ------------------------------------------------------------------ #

    def create_session(
        self,
        io: IOProvider,
        *,
        agent_name: str = "redteam_agent",
        mode: SessionMode = SessionMode.AGENTIC,
        model: Optional[str] = None,
        session_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Session:
        """
        Create and register a new session.

        Raises:
            RuntimeError: If the concurrent session limit is reached.
        """
        if len(self._sessions) >= self._max_concurrent:
            raise RuntimeError(
                f"Maximum concurrent sessions ({self._max_concurrent}) reached."
            )

        session = Session(
            session_id=session_id or str(uuid.uuid4()),
            io=io,
            agent_name=agent_name,
            mode=mode,
            model=model or os.environ.get("CAI_MODEL", "alias1"),
            metadata=metadata or {},
        )
        self._sessions[session.session_id] = session
        logger.info(
            "Session created: id=%s agent=%s mode=%s model=%s",
            session.session_id, agent_name, mode.value, session.model,
        )
        return session

    def get_session(self, session_id: str) -> Optional[Session]:
        """Retrieve a session by ID, or None if not found."""
        return self._sessions.get(session_id)

    def list_sessions(self) -> List[Dict[str, Any]]:
        """Return serializable info for all active sessions."""
        return [s.to_dict() for s in self._sessions.values()]

    def remove_session(self, session_id: str) -> bool:
        """Remove a session.  Returns True if it existed."""
        return self._sessions.pop(session_id, None) is not None

    # ------------------------------------------------------------------ #
    # Agent lifecycle
    # ------------------------------------------------------------------ #

    async def _ensure_agent(self, session: Session) -> Any:
        """
        Lazily initialise the Agent instance for a session.

        Uses CAI's agent factory to create a fresh, cloned agent
        with the session's model configuration.
        """
        if session._agent is not None:
            return session._agent

        from cai.agents import get_agent_by_name  # lazy import

        session._agent = get_agent_by_name(
            session.agent_name,
            model_override=session.model,
        )
        logger.info(
            "Agent initialised for session %s: %s",
            session.session_id, session.agent_name,
        )
        return session._agent

    # ------------------------------------------------------------------ #
    # Turn execution
    # ------------------------------------------------------------------ #

    async def run_turn(
        self,
        session_id: str,
        user_input: str,
        *,
        max_turns: int = 25,
        stream: bool = False,
    ) -> Dict[str, Any]:
        """
        Execute a single conversational turn.

        Args:
            session_id: The session to run in.
            user_input: The user's prompt text.
            max_turns:  Max agent loop iterations for this turn.
            stream:     If True, use Runner.run_streamed().

        Returns:
            Dict with keys: response, items, usage, agent_name.

        Raises:
            KeyError: If session_id is not found.
        """
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"Session not found: {session_id}")

        async with session._lock:
            session.state = SessionState.RUNNING
            session.last_active = time.time()

            try:
                agent = await self._ensure_agent(session)

                # Build input from history + new message
                input_items: list = []
                for turn in session.history:
                    input_items.append({"role": "user", "content": turn["user"]})
                    if turn.get("assistant"):
                        input_items.append({
                            "role": "assistant",
                            "content": turn["assistant"],
                        })
                input_items.append({"role": "user", "content": user_input})

                # Import Runner lazily
                from cai.sdk.agents.run import Runner, RunConfig

                run_config = RunConfig(
                    workflow_name=f"session-{session.session_id}",
                )

                # Inform the client that the agent is thinking
                if session.io:
                    await session.io.send_output("Agent is thinking...", OutputStyle.INFO)

                response_text = ""
                
                if stream:
                    result = Runner.run_streamed(
                        agent, input_items, max_turns=max_turns,
                        run_config=run_config,
                    )
                    from cai.sdk.agents.items import ItemHelpers, MessageOutputItem
                    event_count = 0
                    
                    async for event in result.stream_events():
                        event_count += 1
                        logger.info("stream event #%d type=%s name=%s", event_count, event.type, getattr(event, 'name', 'N/A'))
                        if event.type == "raw_response_event":
                            # Extract text delta from the LLM stream (e.g. ResponseTextDeltaEvent)
                            delta = getattr(event.data, "delta", None)
                            if delta and isinstance(delta, str):
                                logger.info("Sending streaming delta: %s", delta[:50])
                                if session.io:
                                    await session.io.send_agent_response(
                                        agent.name,
                                        delta,
                                        streaming=True,
                                    )
                                response_text += delta
                        elif event.type == "run_item_stream_event" and event.name == "message_output_created":
                            # Fully assembled message item — use as authoritative text
                            if isinstance(event.item, MessageOutputItem):
                                assembled = ItemHelpers.text_message_output(event.item)
                                if assembled:
                                    response_text = assembled
                                    logger.info("Got assembled response: %s", assembled[:50])
                    logger.info("stream_events loop done, %d events processed", event_count)
                else:
                    result = await Runner.run(
                        agent, input_items, max_turns=max_turns,
                        run_config=run_config,
                    )
                    
                    # In non-streaming mode, process new_items to send tool outputs
                    # Tool execution happens automatically in Runner.run(), we just need
                    # to send the outputs to the client via the IOProvider
                    from cai.sdk.agents.items import ToolCallOutputItem
                    if hasattr(result, 'new_items'):
                        for item in result.new_items:
                            if isinstance(item, ToolCallOutputItem):
                                # Send tool output to client
                                output_text = str(item.raw_item.get("output", ""))
                                tool_name = item.raw_item.get("tool_name", "tool")
                                if session.io and output_text:
                                    await session.io.send_output(
                                        f"[{tool_name}] {output_text}",
                                        OutputStyle.TOOL_OUTPUT
                                    )

                # Resolve final output: SDK field > streamed text
                raw_final = getattr(result, "final_output", None)
                if raw_final is not None:
                    final_output = str(raw_final)
                else:
                    final_output = response_text

                logger.info(
                    "Turn complete for session %s | final_output=%r | response_text=%r",
                    session.session_id, final_output[:80] if final_output else None,
                    response_text[:80] if response_text else None,
                )

                # Always send a final non-streaming frame so the client knows the
                # turn is complete (streaming=False acts as the "turn done" signal).
                # In stream mode the incremental deltas already arrived; the final
                # frame carries the full assembled text for clients that need it.
                if session.io and final_output:
                    await session.io.send_agent_response(
                        agent.name,
                        final_output,
                        streaming=False,
                    )
                else:
                    logger.warning(
                        "No final output to send for session %s (io=%s, final_output=%r)",
                        session.session_id, session.io, final_output,
                    )

                # Record in history
                session.history.append({
                    "user": user_input,
                    "assistant": final_output,
                    "timestamp": time.time(),
                })

                session.state = SessionState.PAUSED
                session.last_active = time.time()

                return {
                    "response": final_output,
                    "agent_name": agent.name,
                    "session_id": session.session_id,
                    "turn_count": len(session.history),
                }

            except Exception as exc:
                session.state = SessionState.ERROR
                logger.exception(
                    "Error in session %s turn: %s", session_id, exc
                )
                if session.io:
                    await session.io.send_error(str(exc))
                raise

    # ------------------------------------------------------------------ #
    # Mode switching
    # ------------------------------------------------------------------ #

    async def switch_mode(
        self,
        session_id: str,
        new_mode: SessionMode,
    ) -> Dict[str, Any]:
        """Switch a session between agentic and offensive mode."""
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"Session not found: {session_id}")

        old_mode = session.mode
        session.mode = new_mode
        session.last_active = time.time()

        if session.io:
            await session.io.send_output(
                f"Mode switched: {old_mode.value} → {new_mode.value}",
                OutputStyle.SYSTEM,
            )

        return {
            "session_id": session_id,
            "old_mode": old_mode.value,
            "new_mode": new_mode.value,
        }

    # ------------------------------------------------------------------ #
    # Agent switching
    # ------------------------------------------------------------------ #

    async def switch_agent(
        self,
        session_id: str,
        agent_name: str,
        *,
        model: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Change the active agent/persona for a session."""
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError(f"Session not found: {session_id}")

        old_agent = session.agent_name
        session.agent_name = agent_name
        session._agent = None  # Force re-initialisation

        if model:
            session.model = model

        session.last_active = time.time()

        if session.io:
            await session.io.send_output(
                f"Agent switched: {old_agent} → {agent_name}",
                OutputStyle.SYSTEM,
            )

        return {
            "session_id": session_id,
            "old_agent": old_agent,
            "new_agent": agent_name,
        }
