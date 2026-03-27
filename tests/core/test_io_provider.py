"""
Unit tests for cai.core.io_provider and provider implementations.

Tests the IOProvider abstraction, CLIProvider, ServerProvider,
and the global provider registry.
"""

from __future__ import annotations

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from typing import Any, Dict, List, Optional

from cai.core.io_provider import (
    IOProvider,
    OutputStyle,
    ToolStreamEvent,
    ToolStreamPhase,
    get_io_provider,
    set_io_provider,
    sync_send_output,
    _has_io_provider,
)
from cai.core.cli_provider import CLIProvider
from cai.core.server_provider import ServerProvider


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

class MockProvider(IOProvider):
    """In-memory IOProvider for testing — records all calls."""

    def __init__(self):
        self.outputs: List[Dict[str, Any]] = []
        self.agent_responses: List[Dict[str, Any]] = []
        self.tool_events: List[ToolStreamEvent] = []
        self.errors: List[str] = []
        self._input_queue: List[str] = []
        self._yn_queue: List[bool] = []
        self._password_queue: List[str] = []

    async def send_output(self, message, style=OutputStyle.INFO, *, metadata=None):
        self.outputs.append({"message": message, "style": style, "metadata": metadata})

    async def send_agent_response(self, agent_name, message, *, streaming=False, metadata=None):
        self.agent_responses.append({
            "agent": agent_name, "message": message,
            "streaming": streaming, "metadata": metadata,
        })

    async def send_tool_stream(self, event):
        self.tool_events.append(event)

    async def send_error(self, message, *, metadata=None):
        self.errors.append(message)

    async def get_input(self, prompt=""):
        if self._input_queue:
            return self._input_queue.pop(0)
        return ""

    async def prompt_yn(self, message, *, prompt_id=None):
        if self._yn_queue:
            return self._yn_queue.pop(0)
        return False

    async def prompt_password(self, message, *, prompt_id=None):
        if self._password_queue:
            return self._password_queue.pop(0)
        return ""


@pytest.fixture
def mock_provider():
    return MockProvider()


@pytest.fixture(autouse=True)
def reset_global_provider():
    """Reset the global provider between tests."""
    import cai.core.io_provider as mod
    original = mod._current_provider
    yield
    mod._current_provider = original


# ---------------------------------------------------------------------------
# IOProvider abstract interface tests
# ---------------------------------------------------------------------------

class TestIOProviderContract:
    """Verify that the abstract interface is correctly enforced."""

    def test_cannot_instantiate_abstract(self):
        with pytest.raises(TypeError):
            IOProvider()

    def test_mock_provider_implements_interface(self, mock_provider):
        assert isinstance(mock_provider, IOProvider)


# ---------------------------------------------------------------------------
# OutputStyle enum tests
# ---------------------------------------------------------------------------

class TestOutputStyle:
    def test_all_styles_have_string_values(self):
        for style in OutputStyle:
            assert isinstance(style.value, str)

    def test_key_styles_exist(self):
        expected = {"info", "error", "warning", "agent", "tool_call", "tool_output", "raw"}
        actual = {s.value for s in OutputStyle}
        assert expected.issubset(actual)


# ---------------------------------------------------------------------------
# ToolStreamEvent tests
# ---------------------------------------------------------------------------

class TestToolStreamEvent:
    def test_creation_with_defaults(self):
        event = ToolStreamEvent(
            phase=ToolStreamPhase.START,
            tool_name="nmap_scan",
        )
        assert event.phase == ToolStreamPhase.START
        assert event.tool_name == "nmap_scan"
        assert event.call_id == ""
        assert event.output == ""
        assert event.execution_info is None

    def test_creation_with_all_fields(self):
        event = ToolStreamEvent(
            phase=ToolStreamPhase.FINISH,
            tool_name="nmap_scan",
            tool_args={"target": "10.0.0.1"},
            call_id="abc123",
            output="Scan complete",
            execution_info={"status": "completed", "return_code": 0},
            token_info={"agent_name": "RedTeam"},
        )
        assert event.execution_info["return_code"] == 0
        assert event.token_info["agent_name"] == "RedTeam"


# ---------------------------------------------------------------------------
# Global registry tests
# ---------------------------------------------------------------------------

class TestProviderRegistry:
    def test_set_and_get(self, mock_provider):
        set_io_provider(mock_provider)
        assert get_io_provider() is mock_provider

    def test_get_without_set_raises(self):
        import cai.core.io_provider as mod
        mod._current_provider = None
        with pytest.raises(RuntimeError, match="No IOProvider"):
            get_io_provider()

    def test_has_provider(self, mock_provider):
        import cai.core.io_provider as mod
        mod._current_provider = None
        assert not _has_io_provider()
        set_io_provider(mock_provider)
        assert _has_io_provider()


# ---------------------------------------------------------------------------
# MockProvider functional tests
# ---------------------------------------------------------------------------

class TestMockProvider:
    @pytest.mark.asyncio
    async def test_send_output_records(self, mock_provider):
        await mock_provider.send_output("hello", OutputStyle.INFO)
        assert len(mock_provider.outputs) == 1
        assert mock_provider.outputs[0]["message"] == "hello"
        assert mock_provider.outputs[0]["style"] == OutputStyle.INFO

    @pytest.mark.asyncio
    async def test_send_agent_response_records(self, mock_provider):
        await mock_provider.send_agent_response("RedTeam", "found open port", streaming=True)
        assert len(mock_provider.agent_responses) == 1
        assert mock_provider.agent_responses[0]["agent"] == "RedTeam"
        assert mock_provider.agent_responses[0]["streaming"] is True

    @pytest.mark.asyncio
    async def test_send_tool_stream_records(self, mock_provider):
        event = ToolStreamEvent(phase=ToolStreamPhase.START, tool_name="nmap")
        await mock_provider.send_tool_stream(event)
        assert len(mock_provider.tool_events) == 1
        assert mock_provider.tool_events[0].tool_name == "nmap"

    @pytest.mark.asyncio
    async def test_send_error_records(self, mock_provider):
        await mock_provider.send_error("something broke")
        assert "something broke" in mock_provider.errors

    @pytest.mark.asyncio
    async def test_get_input_returns_queued(self, mock_provider):
        mock_provider._input_queue.append("user input")
        result = await mock_provider.get_input("prompt> ")
        assert result == "user input"

    @pytest.mark.asyncio
    async def test_prompt_yn_returns_queued(self, mock_provider):
        mock_provider._yn_queue.append(True)
        result = await mock_provider.prompt_yn("Install nmap?")
        assert result is True

    @pytest.mark.asyncio
    async def test_prompt_password_returns_queued(self, mock_provider):
        mock_provider._password_queue.append("s3cret")
        result = await mock_provider.prompt_password("[sudo] password: ")
        assert result == "s3cret"


# ---------------------------------------------------------------------------
# CLIProvider tests (basic instantiation — full I/O tested manually)
# ---------------------------------------------------------------------------

class TestCLIProvider:
    def test_instantiation(self):
        provider = CLIProvider(use_color=False)
        assert isinstance(provider, IOProvider)

    @pytest.mark.asyncio
    async def test_send_output_no_crash(self, capsys):
        provider = CLIProvider(use_color=False)
        await provider.send_output("test message", OutputStyle.INFO)
        captured = capsys.readouterr()
        assert "test message" in captured.out

    @pytest.mark.asyncio
    async def test_send_error_uses_error_style(self, capsys):
        provider = CLIProvider(use_color=False)
        await provider.send_error("fail!")
        captured = capsys.readouterr()
        assert "fail!" in captured.out

    @pytest.mark.asyncio
    async def test_send_agent_response_shows_name(self, capsys):
        provider = CLIProvider(use_color=False)
        await provider.send_agent_response("TestAgent", "hello")
        captured = capsys.readouterr()
        assert "TestAgent" in captured.out
        assert "hello" in captured.out


# ---------------------------------------------------------------------------
# ServerProvider tests
# ---------------------------------------------------------------------------

class TestServerProvider:
    def _make_provider(self, sent_messages: list, receive_queue: list):
        """Create a ServerProvider with mock send/receive."""
        async def send_fn(msg):
            sent_messages.append(msg)

        async def receive_fn():
            while not receive_queue:
                await asyncio.sleep(0.01)
            return receive_queue.pop(0)

        return ServerProvider(send_fn=send_fn, receive_fn=receive_fn)

    @pytest.mark.asyncio
    async def test_send_output_json(self):
        sent = []
        provider = self._make_provider(sent, [])
        await provider.send_output("hello", OutputStyle.WARNING)

        assert len(sent) == 1
        assert sent[0]["type"] == "output"
        assert sent[0]["style"] == "warning"
        assert sent[0]["message"] == "hello"

    @pytest.mark.asyncio
    async def test_send_agent_response_json(self):
        sent = []
        provider = self._make_provider(sent, [])
        await provider.send_agent_response("Agent1", "result", streaming=True)

        assert sent[0]["type"] == "agent_response"
        assert sent[0]["agent"] == "Agent1"
        assert sent[0]["streaming"] is True

    @pytest.mark.asyncio
    async def test_send_tool_stream_json(self):
        sent = []
        provider = self._make_provider(sent, [])
        event = ToolStreamEvent(
            phase=ToolStreamPhase.FINISH,
            tool_name="nmap",
            call_id="c1",
            output="done",
            execution_info={"status": "completed"},
        )
        await provider.send_tool_stream(event)

        assert sent[0]["type"] == "tool_stream"
        assert sent[0]["event"] == "finish"
        assert sent[0]["execution_info"]["status"] == "completed"

    @pytest.mark.asyncio
    async def test_send_error_json(self):
        sent = []
        provider = self._make_provider(sent, [])
        await provider.send_error("oops")

        assert sent[0]["type"] == "error"
        assert sent[0]["message"] == "oops"

    @pytest.mark.asyncio
    async def test_get_input(self):
        sent = []
        recv_q = [{"type": "input", "message": "user says hi"}]
        provider = self._make_provider(sent, recv_q)

        result = await provider.get_input("Enter: ")
        assert result == "user says hi"

    @pytest.mark.asyncio
    async def test_prompt_yn(self):
        sent = []
        provider = self._make_provider(sent, [])

        # We need to respond after the prompt is sent
        async def delayed_response():
            await asyncio.sleep(0.05)
            # Get the prompt_id from the sent message
            pid = sent[0]["prompt_id"]
            return {"type": "response_yn", "prompt_id": pid, "value": True}

        # Override receive to use delayed response
        async def receive_fn():
            return await delayed_response()

        provider._receive = receive_fn
        result = await provider.prompt_yn("Install?")
        assert result is True
        assert sent[0]["type"] == "prompt_yn"

    @pytest.mark.asyncio
    async def test_prompt_password(self):
        sent = []
        provider = self._make_provider(sent, [])

        async def delayed_response():
            await asyncio.sleep(0.05)
            pid = sent[0]["prompt_id"]
            return {"type": "response_password", "prompt_id": pid, "value": "pass123"}

        provider._receive = delayed_response
        result = await provider.prompt_password("[sudo] password: ")
        assert result == "pass123"
        assert sent[0]["type"] == "prompt_password"

    def test_isinstance_check(self):
        sent = []
        provider = self._make_provider(sent, [])
        assert isinstance(provider, IOProvider)


# ---------------------------------------------------------------------------
# sync_send_output bridge tests
# ---------------------------------------------------------------------------

class TestSyncBridge:
    def test_fallback_to_print_when_no_provider(self, capsys):
        import cai.core.io_provider as mod
        mod._current_provider = None
        sync_send_output("fallback msg")
        captured = capsys.readouterr()
        assert "fallback msg" in captured.out

    def test_sends_via_provider_when_set(self):
        mock = MockProvider()
        set_io_provider(mock)
        # sync_send_output in a non-async context
        sync_send_output("via provider", OutputStyle.SUCCESS)
        # The mock provider should have recorded it
        assert len(mock.outputs) == 1
        assert mock.outputs[0]["style"] == OutputStyle.SUCCESS
