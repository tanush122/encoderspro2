#!/usr/bin/env python3
"""Quick test of LLM connectivity."""
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

print(f"GROQ_API_KEY set: {bool(os.getenv('GROQ_API_KEY'))}")
print(f"CAI_MODEL: {os.getenv('CAI_MODEL')}")

# Add src to path
import sys
sys.path.insert(0, "src")

from cai.agents import get_agent_by_name
from cai.sdk.agents.run import Runner

agent = get_agent_by_name('redteam_agent')
print(f"Agent: {agent.name}")
print(f"Model: {getattr(agent, 'model', 'unknown')}")

# Quick test
print("\nSending test prompt...")
try:
    result = asyncio.run(Runner.run(agent, [{"role": "user", "content": "Say hi in 3 words"}], max_turns=1))
    output = result.final_output if result.final_output else "None"
    print(f"Result: {output[:200] if output else 'Empty'}")
except Exception as e:
    print(f"Error: {e}")
