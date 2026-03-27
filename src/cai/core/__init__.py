"""
CAI Core - Abstraction layer for transport-agnostic I/O.

This package decouples CAI's engine from terminal-specific I/O,
enabling both CLI and server (WebSocket/REST) transports.

Modules:
    io_provider     - Abstract IOProvider interface and global registry
    cli_provider    - Terminal implementation (prompt_toolkit + rich)
    server_provider - WebSocket server implementation
    session_service - Transport-agnostic session lifecycle management
"""

from cai.core.io_provider import (
    IOProvider,
    OutputStyle,
    ToolStreamEvent,
    ToolStreamPhase,
    get_io_provider,
    set_io_provider,
)
from cai.core.cli_provider import CLIProvider
from cai.core.server_provider import ServerProvider
from cai.core.session_service import SessionService, SessionState

__all__ = [
    "IOProvider",
    "OutputStyle",
    "ToolStreamEvent",
    "ToolStreamPhase",
    "get_io_provider",
    "set_io_provider",
    "CLIProvider",
    "ServerProvider",
    "SessionService",
    "SessionState",
]
