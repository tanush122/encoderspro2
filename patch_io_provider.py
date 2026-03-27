import ast

file_path = r'e:\caiencoder\src\cai\core\io_provider.py'
with open(file_path, 'r', encoding='utf-8') as f:
    text = f.read()

sync_extras = """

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

"""

if 'def sync_send_agent_response' not in text:
    text += sync_extras
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(text)
    print("Added sync_send_agent_response and sync_send_tool_stream.")
else:
    print("sync bridges already present.")
