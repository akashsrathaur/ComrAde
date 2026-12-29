"""Simple chat agent for ComrAde."""

from __future__ import annotations

from typing import Any, Optional

from comrade.agents.base import SimpleAgent
from comrade.core.registry import AgentRegistry
from comrade.core.types import AgentContext, AgentResult


@AgentRegistry.register("simple")
class ComradeSimpleAgent(SimpleAgent):
    """Simple chat agent - direct LLM conversation without tools."""

    agent_id = "simple"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        system_prompt = kwargs.pop("system_prompt", None) or (
            "You are ComrAde, a helpful AI assistant running locally on the user's device. "
            "You are not a cloud service. Be concise, friendly, and helpful."
        )
        super().__init__(*args, system_prompt=system_prompt, **kwargs)


__all__ = ["ComradeSimpleAgent"]