"""
CLI I/O Provider — terminal implementation.

Wraps prompt_toolkit and wasabi/ANSI for terminal rendering.
This provider preserves the exact visual experience of CAI's
original CLI while routing through the IOProvider abstraction.

Security Notes:
    - prompt_password() uses prompt_toolkit's password input
      (masked with '*'). The value is NEVER logged or persisted.
"""

from __future__ import annotations

import asyncio
import sys
from typing import Any, Dict, Optional

from cai.core.io_provider import (
    IOProvider,
    OutputStyle,
    ToolStreamEvent,
    ToolStreamPhase,
)

# Lazy imports to keep the module importable even when
# prompt_toolkit / wasabi are not installed.
_wasabi_color = None
_prompt_toolkit = None


def _ensure_wasabi():
    global _wasabi_color
    if _wasabi_color is None:
        from wasabi import color  # pylint: disable=import-error
        _wasabi_color = color
    return _wasabi_color


def _ensure_prompt_toolkit():
    global _prompt_toolkit
    if _prompt_toolkit is None:
        import prompt_toolkit  # pylint: disable=import-error
        _prompt_toolkit = prompt_toolkit
    return _prompt_toolkit


# ANSI colour map for OutputStyle → (fg, bold)
_STYLE_MAP: Dict[OutputStyle, Dict[str, Any]] = {
    OutputStyle.INFO:        {"fg": None,    "bold": False},
    OutputStyle.WARNING:     {"fg": "yellow", "bold": True},
    OutputStyle.ERROR:       {"fg": "red",    "bold": True},
    OutputStyle.SUCCESS:     {"fg": "green",  "bold": False},
    OutputStyle.DEBUG:       {"fg": 8,        "bold": False},  # grey
    OutputStyle.AGENT:       {"fg": "cyan",   "bold": False},
    OutputStyle.TOOL_CALL:   {"fg": "blue",   "bold": True},
    OutputStyle.TOOL_OUTPUT: {"fg": "green",  "bold": False},
    OutputStyle.SYSTEM:      {"fg": "magenta","bold": False},
    OutputStyle.PROMPT:      {"fg": None,     "bold": True},
    OutputStyle.RAW:         {"fg": None,     "bold": False},
}


class CLIProvider(IOProvider):
    """
    Terminal-based IOProvider using stdout / stdin.

    Designed to be a drop-in replacement for the direct print()
    calls scattered throughout CAI's codebase.
    """

    def __init__(self, *, use_color: bool = True) -> None:
        self._use_color = use_color and sys.stdout.isatty()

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
        if self._use_color and style != OutputStyle.RAW:
            color = _ensure_wasabi()
            fmt = _STYLE_MAP.get(style, _STYLE_MAP[OutputStyle.INFO])
            formatted = color(message, fg=fmt["fg"], bold=fmt["bold"])
            print(formatted, flush=True)
        else:
            print(message, flush=True)

    async def send_agent_response(
        self,
        agent_name: str,
        message: str,
        *,
        streaming: bool = False,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        if streaming:
            # For streamed chunks, write without newline
            sys.stdout.write(message)
            sys.stdout.flush()
        else:
            # Complete response — optionally prefix with agent name
            if self._use_color:
                color = _ensure_wasabi()
                header = color(f"[{agent_name}]", fg="cyan", bold=True)
                print(f"{header} {message}", flush=True)
            else:
                print(f"[{agent_name}] {message}", flush=True)

    async def send_tool_stream(self, event: ToolStreamEvent) -> None:
        """
        Delegate tool streaming to util.py's existing infrastructure.

        During the migration period, this calls the original
        start_tool_streaming / update_tool_streaming /
        finish_tool_streaming functions so that the Rich panels
        continue to render exactly as before.
        """
        from cai.util import (
            start_tool_streaming,
            update_tool_streaming,
            finish_tool_streaming,
        )

        if event.phase == ToolStreamPhase.START:
            start_tool_streaming(
                event.tool_name,
                event.tool_args,
                event.call_id,
                event.token_info,
            )
        elif event.phase == ToolStreamPhase.UPDATE:
            update_tool_streaming(
                event.tool_name,
                event.tool_args,
                event.output,
                event.call_id,
                event.token_info,
            )
        elif event.phase == ToolStreamPhase.FINISH:
            finish_tool_streaming(
                event.tool_name,
                event.tool_args,
                event.output,
                event.call_id,
                event.execution_info,
                event.token_info,
            )

    async def send_error(
        self,
        message: str,
        *,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        await self.send_output(message, OutputStyle.ERROR, metadata=metadata)

    # ------------------------------------------------------------------ #
    # Input
    # ------------------------------------------------------------------ #

    async def get_input(self, prompt: str = "") -> str:
        """Read input from the terminal.  Falls back to raw input()."""
        try:
            pt = _ensure_prompt_toolkit()
            session = pt.PromptSession()
            return await session.prompt_async(prompt)
        except (ImportError, Exception):
            # Graceful fallback for environments without prompt_toolkit
            return await asyncio.get_event_loop().run_in_executor(
                None, lambda: input(prompt)
            )

    async def prompt_yn(
        self,
        message: str,
        *,
        prompt_id: Optional[str] = None,
    ) -> bool:
        """Display a Y/N prompt and return the boolean result."""
        while True:
            response = await self.get_input(f"{message} [Y/n]: ")
            response = response.strip().lower()
            if response in ("y", "yes", ""):
                return True
            if response in ("n", "no"):
                return False
            await self.send_output(
                "Please enter 'y' or 'n'.", OutputStyle.WARNING
            )

    async def prompt_password(
        self,
        message: str,
        *,
        prompt_id: Optional[str] = None,
    ) -> str:
        """
        Securely read a password (masked with '*').

        **SECURITY**: The returned value is NEVER logged, stored, or
        transmitted in plaintext.  Callers MUST discard it after use.
        """
        try:
            pt = _ensure_prompt_toolkit()
            session = pt.PromptSession()
            return await session.prompt_async(message, is_password=True)
        except (ImportError, Exception):
            import getpass
            return await asyncio.get_event_loop().run_in_executor(
                None, lambda: getpass.getpass(message)
            )
