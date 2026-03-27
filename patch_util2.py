import re

file_path = r'e:\caiencoder\src\cai\util.py'
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

imports = """import json

import threading
from cai.core.io_provider import _has_io_provider, get_io_provider, sync_send_agent_response, sync_send_tool_stream, ToolStreamEvent, ToolStreamPhase, OutputStyle
_io_recursion = threading.local()
"""

# 1. Imports
if '_io_recursion' not in text:
    text = text.replace('import json', imports)

# 2. Hooks
hooks = [
    (
        '''def update_agent_streaming_content(context, text_delta, token_stats=None):
    """
    Update the streaming content with new text.

    Args:
        context: The streaming context created by create_agent_streaming_context
        text_delta: The new text to add
        token_stats: Optional token statistics to show with each update
    """
    if not context:''',
        '''def update_agent_streaming_content(context, text_delta, token_stats=None):
    """
    Update the streaming content with new text.

    Args:
        context: The streaming context created by create_agent_streaming_context
        text_delta: The new text to add
        token_stats: Optional token statistics to show with each update
    """
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        if text_delta:
            _io_recursion.active = True
            try:
                sync_send_agent_response(context.get('agent_name', 'Agent') if context else 'Agent', text_delta, streaming=True, metadata=token_stats)
            finally:
                _io_recursion.active = False
        return True

    if not context:'''
    ),
    (
        '''def finish_agent_streaming(context, final_stats=None):
    """
    Finish the streaming session and display final stats if available.

    Args:
        context: The streaming context to finish
        final_stats: Optional dictionary with token statistics and costs
    """
    if not context:''',
        '''def finish_agent_streaming(context, final_stats=None):
    """
    Finish the streaming session and display final stats if available.

    Args:
        context: The streaming context to finish
        final_stats: Optional dictionary with token statistics and costs
    """
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        return True

    if not context:'''
    ),
    (
        '''def start_tool_streaming(tool_name, args, call_id=None, token_info=None):
    """
    Start a streaming tool execution session.
    This allows for progressive updates during tool execution.

    Args:
        tool_name: Name of the tool being executed
        args: Arguments to the tool (dictionary or string)
        call_id: Optional call ID for this execution. If not provided, one will be generated.

    Returns:
        call_id: The call ID for this streaming session (can be used for updates)
    """
    import time''',
        '''def start_tool_streaming(tool_name, args, call_id=None, token_info=None):
    """
    Start a streaming tool execution session.
    This allows for progressive updates during tool execution.

    Args:
        tool_name: Name of the tool being executed
        args: Arguments to the tool (dictionary or string)
        call_id: Optional call ID for this execution. If not provided, one will be generated.

    Returns:
        call_id: The call ID for this streaming session (can be used for updates)
    """
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.START, tool_name, args or {}, call_id or "", token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return call_id or ""

    import time'''
    ),
]

for old, new in hooks:
    if old in text:
        text = text.replace(old, new)
        print("Patched a stream hook.")
    else:
        print("WARNING: Could not find hook block to patch.")

# Regex replacements for the complicated ones
def patch_update_tool_streaming(match):
    original = match.group(0)
    hook = """
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.UPDATE, tool_name, args or {}, call_id or "", output=output, token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return
"""
    return original + hook

text = re.sub(
    r'def update_tool_streaming\(tool_name, args, output, call_id, execution_info\=None, token_info\=None\):\n(?:    """.*?"""\n)?    import time',
    patch_update_tool_streaming,
    text,
    flags=re.DOTALL
)

def patch_finish_tool_streaming(match):
    original = match.group(0)
    hook = """
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.FINISH, tool_name, args or {}, call_id or "", output=output, execution_info=execution_info, token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return
"""
    return original + hook

text = re.sub(
    r'def finish_tool_streaming\(tool_name, args, output, call_id, execution_info\=None, token_info\=None\):\n(?:    """.*?"""\n)?    import time',
    patch_finish_tool_streaming,
    text,
    flags=re.DOTALL
)

def patch_cli_print_tool_output(match):
    original = match.group(0)
    hook = """
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            is_err = execution_info and execution_info.get("status") in ("error", "timeout")
            style = OutputStyle.ERROR if is_err else OutputStyle.TOOL_OUTPUT
            sync_send_output(f"[Tool: {tool_name}]\\n{output}", style)
        finally:
            _io_recursion.active = False
        return
"""
    return original + hook

text = re.sub(
    r'def cli_print_tool_output\(.*?\):\n(?:    """.*?"""\n)?    import time',
    patch_cli_print_tool_output,
    text,
    flags=re.DOTALL
)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Patching util.py complete!")
