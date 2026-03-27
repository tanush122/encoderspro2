"""
Unit tests for cai.core.session_service.

Tests session CRUD, mode/agent switching, and turn execution
with mocked dependencies.
"""

from __future__ import annotations

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Any, Dict, List, Optional

from cai.core.io_provider import IOProvider, OutputStyle
from cai.core.session_service import (
    SessionService,
    SessionMode,
    SessionState,
    Session,
)


# ---------------------------------------------------------------------------
# Mock IOProvider for tests
# ---------------------------------------------------------------------------

class TestIOProvider(IOProvider):
    """Minimal IOProvider implementation for session tests."""

    def __init__(self):
        self.messages: List[Dict[str, Any]] = []
        self.errors: List[str] = []

    async def send_output(self, message, style=OutputStyle.INFO, *, metadata=None):
        self.messages.append({"message": message, "style": style})

    async def send_agent_response(self, agent_name, message, *, streaming=False, metadata=None):
        self.messages.append({"agent": agent_name, "message": message})

    async def send_tool_stream(self, event):
        pass

    async def send_error(self, message, *, metadata=None):
        self.errors.append(message)

    async def get_input(self, prompt=""):
        return ""

    async def prompt_yn(self, message, *, prompt_id=None):
        return True

    async def prompt_password(self, message, *, prompt_id=None):
        return ""


@pytest.fixture
def io():
    return TestIOProvider()


@pytest.fixture
def svc():
    return SessionService(max_concurrent=5)


# ---------------------------------------------------------------------------
# Session CRUD tests
# ---------------------------------------------------------------------------

class TestSessionCRUD:
    def test_create_session(self, svc, io):
        session = svc.create_session(io, agent_name="ctf_agent")
        assert session.agent_name == "ctf_agent"
        assert session.state == SessionState.CREATED
        assert session.mode == SessionMode.AGENTIC
        assert session.io is io

    def test_create_session_with_custom_id(self, svc, io):
        session = svc.create_session(io, session_id="custom-123")
        assert session.session_id == "custom-123"

    def test_create_session_with_model(self, svc, io):
        session = svc.create_session(io, model="gpt-4o")
        assert session.model == "gpt-4o"

    def test_create_session_offensive_mode(self, svc, io):
        session = svc.create_session(io, mode=SessionMode.OFFENSIVE)
        assert session.mode == SessionMode.OFFENSIVE

    def test_get_session(self, svc, io):
        session = svc.create_session(io, session_id="test-1")
        retrieved = svc.get_session("test-1")
        assert retrieved is session

    def test_get_session_not_found(self, svc):
        assert svc.get_session("nonexistent") is None

    def test_list_sessions(self, svc, io):
        svc.create_session(io, agent_name="agent1", session_id="s1")
        svc.create_session(io, agent_name="agent2", session_id="s2")
        listing = svc.list_sessions()
        assert len(listing) == 2
        ids = {s["session_id"] for s in listing}
        assert ids == {"s1", "s2"}

    def test_remove_session(self, svc, io):
        svc.create_session(io, session_id="to-remove")
        assert svc.remove_session("to-remove") is True
        assert svc.get_session("to-remove") is None

    def test_remove_nonexistent(self, svc):
        assert svc.remove_session("nope") is False

    def test_max_concurrent_limit(self, svc, io):
        for i in range(5):
            svc.create_session(io, session_id=f"s{i}")
        with pytest.raises(RuntimeError, match="Maximum concurrent"):
            svc.create_session(io, session_id="s5")


# ---------------------------------------------------------------------------
# Session model tests
# ---------------------------------------------------------------------------

class TestSessionModel:
    def test_to_dict(self, io):
        session = Session(
            session_id="test-dict",
            io=io,
            agent_name="redteam_agent",
            mode=SessionMode.OFFENSIVE,
            state=SessionState.RUNNING,
            model="gpt-4o",
        )
        d = session.to_dict()
        assert d["session_id"] == "test-dict"
        assert d["agent_name"] == "redteam_agent"
        assert d["mode"] == "offensive"
        assert d["state"] == "running"
        assert d["model"] == "gpt-4o"
        assert d["history_length"] == 0

    def test_history_tracking(self, io):
        session = Session(io=io)
        session.history.append({"user": "hello", "assistant": "hi"})
        assert session.to_dict()["history_length"] == 1


# ---------------------------------------------------------------------------
# Mode switching tests
# ---------------------------------------------------------------------------

class TestModeSwitching:
    @pytest.mark.asyncio
    async def test_switch_mode(self, svc, io):
        session = svc.create_session(io, session_id="mode-test")
        result = await svc.switch_mode("mode-test", SessionMode.OFFENSIVE)
        assert result["old_mode"] == "agentic"
        assert result["new_mode"] == "offensive"
        assert svc.get_session("mode-test").mode == SessionMode.OFFENSIVE

    @pytest.mark.asyncio
    async def test_switch_mode_notifies_io(self, svc, io):
        svc.create_session(io, session_id="notify-test")
        await svc.switch_mode("notify-test", SessionMode.OFFENSIVE)
        # Check that a system message was sent
        system_msgs = [m for m in io.messages if m.get("style") == OutputStyle.SYSTEM]
        assert len(system_msgs) == 1
        assert "offensive" in system_msgs[0]["message"].lower()

    @pytest.mark.asyncio
    async def test_switch_mode_unknown_session(self, svc):
        with pytest.raises(KeyError, match="Session not found"):
            await svc.switch_mode("nonexistent", SessionMode.OFFENSIVE)


# ---------------------------------------------------------------------------
# Agent switching tests
# ---------------------------------------------------------------------------

class TestAgentSwitching:
    @pytest.mark.asyncio
    async def test_switch_agent(self, svc, io):
        session = svc.create_session(io, session_id="agent-test")
        result = await svc.switch_agent("agent-test", "ctf_agent")
        assert result["old_agent"] == "redteam_agent"
        assert result["new_agent"] == "ctf_agent"
        assert svc.get_session("agent-test").agent_name == "ctf_agent"
        # Agent instance should be cleared for re-init
        assert svc.get_session("agent-test")._agent is None

    @pytest.mark.asyncio
    async def test_switch_agent_with_model(self, svc, io):
        svc.create_session(io, session_id="model-switch")
        await svc.switch_agent("model-switch", "bug_bounter", model="claude-3")
        session = svc.get_session("model-switch")
        assert session.model == "claude-3"

    @pytest.mark.asyncio
    async def test_switch_agent_unknown_session(self, svc):
        with pytest.raises(KeyError):
            await svc.switch_agent("nope", "ctf_agent")


# ---------------------------------------------------------------------------
# Session state enum tests
# ---------------------------------------------------------------------------

class TestEnums:
    def test_session_mode_values(self):
        assert SessionMode.AGENTIC.value == "agentic"
        assert SessionMode.OFFENSIVE.value == "offensive"

    def test_session_state_values(self):
        expected = {"created", "running", "paused", "completed", "error"}
        actual = {s.value for s in SessionState}
        assert actual == expected
