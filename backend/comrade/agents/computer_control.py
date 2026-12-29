"""Computer control agent for ComrAde."""

from __future__ import annotations

from typing import Any, Optional

from comrade.agents.base import ToolUsingAgent
from comrade.core.registry import AgentRegistry
from comrade.core.types import AgentContext, AgentResult


COMPUTER_CONTROL_SYSTEM_PROMPT = """You are ComrAde's computer control specialist. You have direct access to the user's computer.

You can:
- Open and close applications
- Type text, press keys, click, move mouse
- Take screenshots
- Change system volume
- Press keyboard shortcuts

Use these capabilities to help the user control their computer hands-free.
Be precise with coordinates and key combinations.
Always confirm before taking actions that could disrupt the user's work.
"""


@AgentRegistry.register("computer_control")
class ComputerControlAgent(ToolUsingAgent):
    """Agent specialized for desktop automation and computer control."""

    agent_id = "computer_control"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        system_prompt = kwargs.pop("system_prompt", None) or COMPUTER_CONTROL_SYSTEM_PROMPT
        super().__init__(*args, system_prompt=system_prompt, **kwargs)


__all__ = ["ComputerControlAgent"]