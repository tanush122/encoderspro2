from typing import List, Dict, Any
from pydantic import BaseModel, Field
from cai.core.io_provider import get_io_provider, OutputStyle

class AtomicTask(BaseModel):
    id: str
    description: str
    tool_hint: str
    status: str = Field(default="pending")
    dependencies: List[str] = Field(default_factory=list)

class TaskGenerator:
    """
    Parses a `plan_of_attack.md` document and generates discrete `AtomicTask`
    objects to be queued for the `TaskIterator`.
    """
    
    def __init__(self):
        self.io = get_io_provider()

    async def parse_plan_to_tasks(self, plan_md: str) -> List[AtomicTask]:
        """
        Converts the markdown plan into actionable tasks.
        """
        await self.io.send_output("[*] Breaking down attack plan into atomic tasks...", OutputStyle.TOOL_OUTPUT)
        
        tasks = []
        # In a real implementation, this would either use a structured JSON LLM call
        # or parse the MD headings natively.
        tasks.append(AtomicTask(
            id="task_1",
            description="Inspect web applications",
            tool_hint="curl, nikto"
        ))
        tasks.append(AtomicTask(
            id="task_2",
            description="Enumerate local system",
            tool_hint="linuxcmd, linpeas",
            dependencies=["task_1"]
        ))
        
        await self.io.send_output(f"[+] Generated {len(tasks)} tasks for iterator queue.", OutputStyle.SUCCESS)
        return tasks
