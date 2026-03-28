import sys

async def handle_command(repl, command_text: str):
    """
    Parses and executes client-side slash commands.
    """
    parts = command_text.split()
    cmd = parts[0].lower()
    
    if cmd == "/exit" or cmd == "/quit":
        repl.running = False
        
    elif cmd == "/agents":
        repl.print_system("Fetching available agents...")
        try:
            agents = repl.api.list_agents()
            for agent in agents:
                repl.print_output(f"- {agent['id']}: {agent['description']}", "normal")
        except Exception as e:
            repl.print_output(f"API Error: {e}", "error")
            
    elif cmd == "/clear":
        print("\033c", end="", flush=True)
        
    elif cmd == "/help":
        help_text = (
            "Available Local Commands:\n"
            "  /agents  - List available agent personas\n"
            "  /clear   - Clear terminal\n"
            "  /exit    - Quit the application\n"
            "  /help    - Show this message"
        )
        repl.print_output(help_text, "markdown")
        
    else:
        repl.print_output(f"Unknown command: {cmd}", "error")
