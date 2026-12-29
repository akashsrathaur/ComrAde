"""Orchestrator agent - multi-tool reasoning agent for ComrAde."""

from __future__ import annotations

from typing import Any, Optional

from comrade.agents.base import ToolUsingAgent
from comrade.core.registry import AgentRegistry
from comrade.core.types import AgentContext, AgentResult


ORCHESTRATOR_SYSTEM_PROMPT = """You are ComrAde, a highly capable AI assistant running locally on the user's device.

Use only the tools provided in this request. Network and online services are unavailable.
Use these tools to help the user accomplish their goals.

Key principles:
- Be proactive: if a task requires information you don't have, use tools to get it
- Be thorough: complete multi-step tasks fully
- Be concise in your spoken responses, but detailed in your reasoning
- Always confirm before taking destructive actions (deleting files, closing apps, etc.)
- Remember facts the user shares with you using the memory tools

When the user asks you to do something:
1. Understand the goal
2. Plan the steps
3. Execute using available tools
4. Report results clearly

You are running on macOS with Apple Silicon.
"""


@AgentRegistry.register("orchestrator")
class OrchestratorAgent(ToolUsingAgent):
    """Multi-tool reasoning agent that can use all available tools."""

    agent_id = "orchestrator"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        system_prompt = kwargs.pop("system_prompt", None) or ORCHESTRATOR_SYSTEM_PROMPT
        super().__init__(*args, system_prompt=system_prompt, **kwargs)


__all__ = ["OrchestratorAgent"]