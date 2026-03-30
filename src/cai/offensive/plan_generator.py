import typing
from cai.core.io_provider import get_io_provider, OutputStyle
from .discovery_context import DiscoveryContext

class PlanGenerator:
    """
    Translates a DiscoveryContext into a strategic plan of attack.
    Produces a Markdown document documenting the attack path.
    """
    
    SYSTEM_PROMPT = """
    You are a strategic red-team planning agent.
    Given the structured recon data provided, output a 'plan_of_attack.md'.
    No exploits should be run during this phase. Outline the steps rationally.
    """

    def __init__(self, model_name: str = "gpt-4o"):
        self.model_name = model_name
        self.io = get_io_provider()

    async def generate_plan(self, context: DiscoveryContext) -> str:
        """
        Generates the plan of attack based on findings.
        Returns the markdown string representation of the plan.
        """
        await self.io.send_output("[*] Generating attack plan based on recon data...", OutputStyle.TOOL_OUTPUT)
        
        summary = context.summary()
        # Stub out the LLM API call since this is the decoupled abstraction layer
        plan_content = f"# Plan of Attack: {context.target_scope}\n\n"
        plan_content += "## 1. Initial Access\n"
        plan_content += "- Inspect discovered web applications for known CVEs.\n"
        plan_content += "## 2. Privilege Escalation\n"
        plan_content += "- Enumerate local system for misconfigurations.\n"
        
        await self.io.send_output("[+] plan_of_attack.md generated.", OutputStyle.SUCCESS)
        return plan_content
