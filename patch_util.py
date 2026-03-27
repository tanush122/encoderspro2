import re

file_path = r'e:\caiencoder\src\cai\util.py'
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

# Add imports and thread local
imports = """
import threading
from cai.core.io_provider import _has_io_provider, get_io_provider, sync_send_agent_response, sync_send_tool_stream, ToolStreamEvent, ToolStreamPhase, OutputStyle

_io_recursion = threading.local()

"""

if '_io_recursion' not in text:
    text = text.replace('import json', f'import json\n{imports}')

# Defs to patch
patches = {
    'def update_agent_streaming_content(context, text_delta, token_stats=None):': '''def update_agent_streaming_content(context, text_delta, token_stats=None):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        if text_delta:
            _io_recursion.active = True
            try:
                sync_send_agent_response(context.get('agent_name', 'Agent'), text_delta, streaming=True, metadata=token_stats)
            finally:
                _io_recursion.active = False
        return True
''',
    'def finish_agent_streaming(context, final_stats=None):': '''def finish_agent_streaming(context, final_stats=None):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        return True
''',
    'def start_tool_streaming(tool_name, tool_args=None, call_id=None, token_info=None):': '''def start_tool_streaming(tool_name, tool_args=None, call_id=None, token_info=None):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.START, tool_name, tool_args or {}, call_id or "", token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return call_id or ""
''',
    'def update_tool_streaming(tool_name, tool_args, output, call_id=None, token_info=None):': '''def update_tool_streaming(tool_name, tool_args, output, call_id=None, token_info=None):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.UPDATE, tool_name, tool_args or {}, call_id or "", output=output, token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return
''',
    'def finish_tool_streaming(tool_name, tool_args, output, call_id=None, execution_info=None, token_info=None):': '''def finish_tool_streaming(tool_name, tool_args, output, call_id=None, execution_info=None, token_info=None):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.FINISH, tool_name, tool_args or {}, call_id or "", output=output, execution_info=execution_info, token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return
''',
    'def cli_print_tool_output(': '''def cli_print_tool_output(
    tool_name="",
    args="",
    output="",
    call_id=None,
    execution_info=None,
    token_info=None,
    streaming=False,
):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            # Emulate standard tool output format
            is_error = execution_info and execution_info.get("status") in ("error", "timeout")
            style = OutputStyle.ERROR if is_error else OutputStyle.TOOL_OUTPUT
            from cai.core.io_provider import sync_send_output
            header = f"[Tool: {tool_name}]"
            sync_send_output(f"{header}\\n{output}", style)
        finally:
            _io_recursion.active = False
        return
'''
}

for old, new in patches.items():
    if old in text:
        text = text.replace(old, new)

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(text)

print("Patching util.py complete!")
