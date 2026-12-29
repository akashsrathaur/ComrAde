"""Agents package for ComrAde."""

from __future__ import annotations

from comrade.agents.base import BaseAgent, ToolUsingAgent, SimpleAgent
from comrade.agents.simple import ComradeSimpleAgent
from comrade.agents.orchestrator import OrchestratorAgent
from comrade.agents.computer_control import ComputerControlAgent
from comrade.agents.morning_digest import MorningDigestAgent
from comrade.core.registry import AgentRegistry

__all__ = [
    "BaseAgent",
    "ToolUsingAgent",
    "SimpleAgent",
    "ComradeSimpleAgent",
    "OrchestratorAgent",
    "ComputerControlAgent",
    "MorningDigestAgent",
    "AgentRegistry",
]


def get_agent_class(name: str):
    """Get agent class by name."""
    if AgentRegistry.contains(name):
        return AgentRegistry.get(name)
    raise KeyError(f"Agent '{name}' not found. Available: {AgentRegistry.keys()}")


def create_agent(name: str, engine, model, **kwargs):
    """Create an agent instance by name."""
    cls = get_agent_class(name)
    return cls(engine, model, **kwargs)