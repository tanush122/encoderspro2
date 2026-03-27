import logging
from typing import Literal

logger = logging.logging.getLogger(__name__) if hasattr(logging, "logging") else logging.getLogger(__name__)

ActionMode = Literal["agentic", "offensive"]

class IntentAnalyzer:
    """
    Classifies user input to route the session into the correct mode.
    Agentic: General Q&A, framework interaction, safe tasks.
    Offensive: Active reconnaissance, exploitation, or structured pipeline execution.
    """
    
    OFFENSIVE_KEYWORDS = {
        "scan", "nmap", "exploit", "hack", "recon", "pentest", "enumerate",
        "attack", "vulnerability", "shell", "reverse shell", "pwn", "fuzz",
        "brute force", "dirb", "gobuster", "sqlmap"
    }
    
    @classmethod
    def analyze(cls, user_input: str) -> ActionMode:
        """
        Determines the intended mode based on the user's prompt.
        Uses a lightweight keyword heuristic for speed and safety.
        
        Args:
            user_input: The raw prompt from the operator.
            
        Returns:
            ActionMode representing the target execution path.
        """
        if not user_input or not isinstance(user_input, str):
            return "agentic"
            
        normalized = user_input.lower()
        
        # Simple heuristic: if any offensive keyword is strictly in the prompt
        # We can upgrade this to a lightweight LLM call later if needed, but 
        # regex/keywords are structurally safer and faster.
        for keyword in cls.OFFENSIVE_KEYWORDS:
            if keyword in normalized:
                logger.info(f"IntentAnalyzer classified input as offensive due to keyword: {keyword}")
                return "offensive"
                
        return "agentic"
