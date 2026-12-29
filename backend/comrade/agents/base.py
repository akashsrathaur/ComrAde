"""Base agent classes for ComrAde."""

from __future__ import annotations

import json
import logging
import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from comrade.control import Cancelled, check, current
from comrade.core.events import EventBus, EventType
from comrade.core.registry import AgentRegistry
from comrade.core.types import (
    AgentContext,
    AgentResult,
    Message,
    Role,
    ToolCall,
    ToolResult,
    ToolSpec,
)
from comrade.tools.base import BaseTool, ToolRegistry

logger = logging.getLogger(__name__)


class BaseAgent(ABC):
    """Abstract base class for all agents."""

    agent_id: str = ""
    accepts_tools: bool = False

    def __init__(
        self,
        engine: Any,
        model: str,
        **kwargs: Any,
    ) -> None:
        self._engine = engine
        self._model = model
        self._bus = kwargs.get("bus")
        self._max_turns = kwargs.get("max_turns", 10)
        self._tools: List[BaseTool] = kwargs.get("tools", [])
        self._confirm_callback = kwargs.get("confirm_callback")
        self._interactive = kwargs.get("interactive", False)
        self._engine_options = kwargs.get("_engine_options", {})

    @abstractmethod
    def run(
        self,
        input: str,
        context: Optional[AgentContext] = None,
        **kwargs: Any,
    ) -> AgentResult:
        """Run the agent on input."""
        pass

    def _emit_turn_start(self, input: str) -> None:
        if self._bus:
            self._bus.publish(EventType.AGENT_TURN_START, {"agent_id": self.agent_id, "input": input})

    def _emit_turn_end(self, turns: int) -> None:
        if self._bus:
            self._bus.publish(EventType.AGENT_TURN_END, {"agent_id": self.agent_id, "turns": turns})

    def _execute_tool(self, tool_call: ToolCall) -> ToolResult:
        """Execute a tool call."""
        check()
        tool_name = tool_call.name
        args = tool_call.arguments_parsed

        # Find tool
        tool = None
        for t in self._tools:
            if t.spec.name == tool_name:
                tool = t
                break

        if tool is None:
            return ToolResult(
                tool_name=tool_name,
                content="",
                success=False,
                error=f"Tool '{tool_name}' not found",
            )

        from comrade.offline import LOCAL_TOOLS
        if tool_name not in LOCAL_TOOLS:
            return ToolResult(tool_name, "", success=False, error="Disabled by offline policy")

        from comrade.control import claim_tool
        claim_tool()
        # Confirm if required
        if (tool.spec.requires_confirmation or tool.spec.category in {"computer", "web", "vision", "digest", "speech"}
                or (tool_name == "skill_manage" and args.get("action") not in {"list", "load"})
                or tool_name == "remember_fact"):
            if not self._confirm_callback or not self._confirm_callback(f"Execute {tool_name} with args: {args}"):
                return ToolResult(
                    tool_name=tool_name,
                    content="",
                    success=False,
                    error="User denied confirmation",
                )

        try:
            self._emit_tool_call(tool_name, args)
            check()
            if current.get() and tool.spec.requires_confirmation:
                current.get().actions.append(tool_name)
            result = tool.execute(**args)
            self._emit_tool_result(result)
            return result
        except Exception as e:
            logger.error(f"Tool {tool_name} failed: {e}")
            return ToolResult(
                tool_name=tool_name,
                content="",
                success=False,
                error=str(e),
            )

    def _emit_tool_call(self, tool_name: str, args: Dict[str, Any]) -> None:
        if self._bus:
            self._bus.publish(EventType.AGENT_TOOL_CALL, {"agent_id": self.agent_id, "tool": tool_name, "args": args})

    def _emit_tool_result(self, result: ToolResult) -> None:
        if self._bus:
            self._bus.publish(EventType.AGENT_TOOL_RESULT, {"agent_id": self.agent_id, "result": result})


class ToolUsingAgent(BaseAgent):
    """Agent that can use tools via function calling."""

    accepts_tools = True

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._system_prompt = kwargs.get("system_prompt", "")
        self._prompt_builder = kwargs.get("prompt_builder")

    def _build_messages(
        self,
        input: str,
        context: Optional[AgentContext] = None,
    ) -> List[Message]:
        """Build message list for LLM."""
        messages = []

        # System prompt
        if self._prompt_builder:
            system_prompt = self._prompt_builder.build()
        else:
            system_prompt = self._system_prompt

        if system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=system_prompt))

        # Context from memory
        if context:
            for msg in context.conversation:
                messages.append(msg)

        # User input
        messages.append(Message(role=Role.USER, content=input))

        return messages

    def _get_tool_specs(self) -> List[Dict[str, Any]]:
        """Get OpenAI-compatible tool specs."""
        specs = []
        for tool in self._tools:
            specs.append({
                "type": "function",
                "function": {
                    "name": tool.spec.name,
                    "description": tool.spec.description,
                    "parameters": tool.spec.parameters,
                },
            })
        return specs

    def run(
        self,
        input: str,
        context: Optional[AgentContext] = None,
        **kwargs: Any,
    ) -> AgentResult:
        self._emit_turn_start(input)

        messages = self._build_messages(input, context)
        tool_specs = self._get_tool_specs()

        tool_results = []
        turns = 0

        for turn in range(self._max_turns):
            turns += 1

            check()
            # Generate response
            try:
                result = self._engine.generate(
                    messages,
                    model=self._model,
                    tools=tool_specs if tool_specs else None,
                    tool_choice="auto" if tool_specs else None,
                    **self._engine_options,
                )
            except Exception as e:
                check()
                logger.error(f"Generation failed: {e}")
                return AgentResult(
                    content=f"Error: {e}",
                    tool_results=tool_results,
                    turns=turns,
                    success=False,
                    error=str(e),
                )

            check()
            content = result.get("content", "") if isinstance(result, dict) else str(result)
            tool_calls = result.get("tool_calls", []) if isinstance(result, dict) else []

            # Add assistant message
            messages.append(Message(
                role=Role.ASSISTANT,
                content=content,
                tool_calls=tool_calls,
            ))

            # Execute tool calls
            if tool_calls:
                for tc in tool_calls:
                    tool_call = ToolCall(
                        id=tc.get("id", f"call_{uuid.uuid4().hex[:8]}"),
                        name=tc.get("function", {}).get("name", ""),
                        arguments=tc.get("function", {}).get("arguments", "{}"),
                    )
                    tool_result = self._execute_tool(tool_call)
                    tool_results.append(tool_result)

                    # Add tool result message
                    messages.append(Message(
                        role=Role.TOOL,
                        content=tool_result.content if tool_result.success else f"Tool failed: {tool_result.error or tool_result.content}",
                        tool_call_id=tool_call.id,
                        name=tool_call.name,
                    ))

                # Continue loop for next turn
                continue

            # No tool calls - we're done
            self._emit_turn_end(turns)
            return AgentResult(
                content=content,
                tool_results=tool_results,
                turns=turns,
                success=True,
            )

        # Max turns reached
        self._emit_turn_end(turns)
        return AgentResult(
            content="Task stopped at the tool-turn limit; it may be incomplete.",
            tool_results=tool_results,
            turns=turns,
            success=False,
        )


class SimpleAgent(BaseAgent):
    """Simple chat agent without tools."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._system_prompt = kwargs.get("system_prompt", "You are a helpful AI assistant.")

    def run(
        self,
        input: str,
        context: Optional[AgentContext] = None,
        **kwargs: Any,
    ) -> AgentResult:
        self._emit_turn_start(input)

        messages = []
        if self._system_prompt:
            messages.append(Message(role=Role.SYSTEM, content=self._system_prompt))

        if context:
            for msg in context.conversation:
                messages.append(msg)

        messages.append(Message(role=Role.USER, content=input))

        try:
            result = self._engine.generate(
                messages,
                model=self._model,
                **self._engine_options,
            )
        except Exception as e:
            logger.error(f"Generation failed: {e}")
            return AgentResult(
                content=f"Error: {e}",
                turns=1,
                success=False,
                error=str(e),
            )

        content = result.get("content", "") if isinstance(result, dict) else str(result)
        self._emit_turn_end(1)
        return AgentResult(content=content, turns=1, success=True)


__all__ = ["BaseAgent", "ToolUsingAgent", "SimpleAgent"]