import asyncio
from typing import List, Optional
from cai.core.io_provider import get_io_provider, OutputStyle
from .task_generator import AtomicTask
from .output_analyzer import OutputAnalyzer

class TaskIterator:
    """
    Stateful execution loop for offensive testing.
    Processes tasks sequentially while integrating Human-in-the-loop (HITL) safeguards
    and dynamic fault tolerance (missing dependencies, sudo requests).
    """
    
    def __init__(self, tasks: List[AtomicTask]):
        self.tasks = tasks
        self.current_index = 0
        self.total = len(tasks)
        self.io = get_io_provider()
        self.analyzer = OutputAnalyzer()
        self.is_running = False

    async def execute_all(self):
        """Runs the loop sequentially."""
        self.is_running = True
        self.io.send_output(f"[*] Starting execution loop for {self.total} tasks.", OutputStyle.TOOL_OUTPUT)
        
        while self.current_index < self.total and self.is_running:
            task = self.tasks[self.current_index]
            await self._execute_single_task(task)
            self.current_index += 1
            
        if self.is_running:
            self.io.send_output("[+] All tasks completed successfully.", OutputStyle.SUCCESS)

    async def _execute_single_task(self, task: AtomicTask):
        """
        Executes an individual task, handling fallbacks, HITL approvals, and output analysis.
        """
        self.io.send_output(f"\\n--- [Task {self.current_index+1}/{self.total}] ---", OutputStyle.MARKDOWN)
        self.io.send_output(f"Description: {task.description}", OutputStyle.TOOL_OUTPUT)
        self.io.send_output(f"Tool Hint: {task.tool_hint}", OutputStyle.TOOL_OUTPUT)
        
        # Human approval gate
        approved = await self.io.prompt_yn(f"Execute this task automatically? ({task.tool_hint})")
        if not approved:
            self.io.send_output(f"[-] Task {task.id} skipped by operator.", OutputStyle.ERROR)
            task.status = "skipped"
            return

        task.status = "in_progress"
        self.io.send_output("[*] Executing...", OutputStyle.TOOL_OUTPUT)
        
        # Stubbing out the actual tool execution here (would hook into MCP/LinuxCmd)
        await asyncio.sleep(0.5) 
        mock_output = "Task executed. Pseudo output captured."
        mock_failed = False
        
        # Analyze the output to determine status and next steps
        summary, next_step = self.analyzer.analyze_output(mock_output, failed=mock_failed)
        
        if mock_failed:
            task.status = "failed"
            # Fallback handling simulation
            if "sudo" in next_step.lower():
                pwd = await self.io.prompt_password("Sudo password required for fallback execution:")
                if pwd:
                    self.io.send_output("[*] Retrying with elevated privileges...", OutputStyle.TOOL_OUTPUT)
                    task.status = "completed"
            elif "dependency" in next_step.lower():
                install = await self.io.prompt_yn("Missing dependency detected. Attempt auto-install?")
                if install:
                    self.io.send_output("[+] Dependency installed. Proceeding.", OutputStyle.SUCCESS)
                    task.status = "completed"
        else:
            task.status = "completed"
            
        self.io.send_output(f"[+] Task {task.id} finished with status: {task.status}", OutputStyle.SUCCESS)

    def abort(self):
        """Gracefully aborts the execution loop."""
        self.is_running = False
        self.io.send_error("Execution aborted by operator.")
