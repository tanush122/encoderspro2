"""
Offensive Pipeline for CAI Framework.

Provides specialized agents, stateful execution loops, and structured context models
for client-server pentesting operations.
"""

from .discovery_context import DiscoveryContext
from .intent_analyzer import IntentAnalyzer

__all__ = [
    "DiscoveryContext",
    "IntentAnalyzer"
]
