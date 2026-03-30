import asyncio
import sys
import os
import re
from prompt_toolkit import PromptSession
from prompt_toolkit.patch_stdout import patch_stdout
from rich.console import Console
from .ws import ContentRenderer

# Force ANSI color support on Windows
if sys.platform == "win32":
    os.system("")  # Enable ANSI escape sequence support on Windows 10+

console = Console(force_terminal=True)

# ANSI escape code pattern for stripping
ANSI_ESCAPE = re.compile(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])|[\x00-\x1F]')

class PentelliaRepl(ContentRenderer):
    """
    Manages the terminal interface using prompt_toolkit for input 
    and rich for styled output. Implements ContentRenderer to handle
    incoming WebSocket stream events.
    """
    
    def __init__(self, api_client, ws_client):
        self.api = api_client
        self.ws = ws_client
        self.session = PromptSession()
        self.running = True
        
        # Attach ourselves to the websocket client for callbacks
        self.ws.renderer = self
        self.ws.ask_yn_hook = self.prompt_yn
        self.ws.ask_password_hook = self.prompt_password

    def print_output(self, message: str, style: str):
        """Renders standard tool output with rich."""
        # Strip ANSI codes
        clean_message = ANSI_ESCAPE.sub('', message)
        
        if style == "error" or "error" in style.lower():
            console.print(f"[bold red]{clean_message}[/bold red]")
        elif style == "success":
            console.print(f"[bold green]{clean_message}[/bold green]")
        elif style == "markdown":
            console.print(f"[bold cyan]{clean_message}[/bold cyan]")
        elif style == "subtle":
            console.print(f"[dim]{clean_message}[/dim]")
        else:
            console.print(clean_message)

    def print_agent_update(self, agent: str, message: str, streaming: bool):
        """Renders an agent's speech/thought."""
        # Strip ANSI codes since LLM sometimes returns them
        clean_message = ANSI_ESCAPE.sub('', message)
        
        # Use Rich console for all output to handle formatting properly
        if streaming:
            # For streaming, print without newline but still use Rich
            console.print(clean_message, end="")
        else:
            console.print(f"[bold magenta]{agent}:[/bold magenta] {clean_message}")

    def print_system(self, message: str):
        """Renders system-level messages."""
        # Strip ANSI codes
        clean_message = ANSI_ESCAPE.sub('', message)
        console.print(f"[bold yellow]- System -[/bold yellow] [yellow]{clean_message}[/yellow]")

    async def prompt_yn(self, message: str) -> bool:
        """Asynchronously prompts for user approval."""
        with patch_stdout():
            result = await self.session.prompt_async(f"{message} [y/N]: ")
        return result.lower().startswith("y")

    async def prompt_password(self, message: str) -> str:
        """Asynchronously prompts for a password, masking input."""
        with patch_stdout():
            pwd = await self.session.prompt_async(f"{message} ", is_password=True)
        return pwd

    async def run_loop(self):
        """Main REPL event loop."""
        from .commands import handle_command
        
        self.print_system("Starting Pentellia Terminal...")
        
        while self.running:
            try:
                with patch_stdout():
                    text = await self.session.prompt_async("pentester@agentic> ")
                
                if text.strip() == "":
                    continue
                    
                # Intercept local slash commands
                if text.startswith("/"):
                    await handle_command(self, text)
                    continue
                
                # Otherwise, send to the server via WebSocket
                await self.ws.send_input(text)
                
            except (EOFError, KeyboardInterrupt):
                self.running = False
            except Exception as e:
                self.print_system(f"REPL Error: {e}")
                
        self.print_system("Exiting Pentellia.")
