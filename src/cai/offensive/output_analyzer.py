from cai.core.io_provider import get_io_provider, OutputStyle
from typing import Tuple

class OutputAnalyzer:
    """
    AI analysis layer that translates raw tool output into a plain-English
    summary and suggests automatic next steps. Enables the auto-queue loop.
    """
    
    def __init__(self):
        self.io = get_io_provider()

    async def analyze_output(self, raw_output: str, failed: bool = False) -> Tuple[str, str]:
        """
        Analyzes output and returns a tuple of (summary, next_step).
        
        Args:
            raw_output: The raw text from the terminal or MCP tool.
            failed: Boolean indicating if the command threw a non-zero exit code.
        """
        await self.io.send_agent_response("OutputAnalyzer", "Analyzing execution results...", streaming=False)
        
        # Stub logic: In a full pipeline, this invokes the LLM with the context 
        # of the current plan and the raw output to dictate the follow-up action.
        if failed:
            if "command not found" in raw_output.lower():
                summary = "A necessary tool is missing from the environment."
                next_step = "Prompt user to install dependency via apt/pip."
            elif "permission denied" in raw_output.lower():
                summary = "Operation failed due to lack of privileges."
                next_step = "Request sudo capabilities from operator."
            elif "blocked" in raw_output.lower() or "403 forbidden" in raw_output.lower():
                summary = "Execution blocked, potentially by a WAF or Firewall."
                next_step = "Generate a sub-task for WAF bypass mapping."
            else:
                summary = "Command failed with an unknown error."
                next_step = "Abort current task branch and escalate to operator."
        else:
            summary = "Command executed successfully and returned expected data."
            next_step = "Proceed to the next task in the queue."
            
        await self.io.send_output(f"[Analysis] {summary}", OutputStyle.AGENT)
        await self.io.send_output(f"[Recommendation] {next_step}", OutputStyle.TOOL_OUTPUT)
        
        return summary, next_step
