import ast
import threading
from textwrap import dedent

file_path = r'e:\caiencoder\src\cai\util.py'
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

imports = """import json

import threading
from cai.core.io_provider import _has_io_provider, get_io_provider, sync_send_agent_response, sync_send_tool_stream, sync_send_output, ToolStreamEvent, ToolStreamPhase, OutputStyle
_io_recursion = threading.local()
"""
if '_io_recursion' not in text:
    text = text.replace('import json', imports)

# We'll do exact string replacements.
hooks = [
    (
        'def update_agent_streaming_content(context, text_delta, token_stats=None):\n',
        '''def update_agent_streaming_content(context, text_delta, token_stats=None):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        if text_delta:
            _io_recursion.active = True
            try:
                sync_send_agent_response(context.get('agent_name', 'Agent') if context else 'Agent', text_delta, streaming=True, metadata=token_stats)
            finally:
                _io_recursion.active = False
        return True
'''
    ),
    (
        'def finish_agent_streaming(context, final_stats=None):\n',
        '''def finish_agent_streaming(context, final_stats=None):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        return True
'''
    ),
    (
        'def start_tool_streaming(tool_name, args, call_id=None, token_info=None):\n',
        '''def start_tool_streaming(tool_name, args, call_id=None, token_info=None):
    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.START, tool_name, args or {}, call_id or "", token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return call_id or ""
'''
    ),
]

for old, new in hooks:
    text = text.replace(old, new)


update_sig = '''def update_tool_streaming(
    tool_name, args, output, call_id=None, execution_info=None, token_info=None
):
'''
update_new = update_sig + '''    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.UPDATE, tool_name, args or {}, call_id or "", output=output, token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return call_id or ""
'''
text = text.replace(update_sig, update_new)

finish_sig = '''def finish_tool_streaming(
    tool_name, args, output, call_id=None, execution_info=None, token_info=None
):
'''
finish_new = finish_sig + '''    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            event = ToolStreamEvent(ToolStreamPhase.FINISH, tool_name, args or {}, call_id or "", output=output, execution_info=execution_info, token_info=token_info)
            sync_send_tool_stream(event)
        finally:
            _io_recursion.active = False
        return
'''
text = text.replace(finish_sig, finish_new)

cli_sig = '''def cli_print_tool_output(
    tool_name="",
    args="",
    output="",
    call_id=None,
    execution_info=None,
    token_info=None,
    streaming=False,
):
'''
cli_new = cli_sig + '''    if _has_io_provider() and not getattr(_io_recursion, 'active', False):
        _io_recursion.active = True
        try:
            is_err = execution_info and execution_info.get("status") in ("error", "timeout")
            style = OutputStyle.ERROR if is_err else OutputStyle.TOOL_OUTPUT
            sync_send_output(f"[Tool: {tool_name}]\\n{output}", style)
        finally:
            _io_recursion.active = False
        return
'''
text = text.replace(cli_sig, cli_new)

# Verify AST matches!
try:
    ast.parse(text)
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(text)
    print("SUCCESS")
except Exception as e:
    print("FAILED AST:", e)
