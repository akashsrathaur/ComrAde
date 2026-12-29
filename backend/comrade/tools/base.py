"""Base classes for ComrAde tools."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class ToolSpec:
    """Tool specification for LLM function calling."""
    name: str
    description: str
    parameters: Dict[str, Any]
    category: str = "general"
    required_capabilities: List[str] = field(default_factory=list)
    requires_confirmation: bool = False


@dataclass
class ToolResult:
    """Tool execution result."""
    tool_name: str
    content: str
    success: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: str = ""


class BaseTool(ABC):
    """Abstract base class for all tools."""

    @property
    @abstractmethod
    def spec(self) -> ToolSpec:
        """Return the tool specification."""
        pass

    @abstractmethod
    def execute(self, **params: Any) -> ToolResult:
        """Execute the tool with given parameters."""
        pass


class ToolRegistry:
    """Registry for tool classes."""

    _registry: Dict[str, type] = {}

    @classmethod
    def register(cls, name: str = None):
        """Decorator to register a tool class."""
        def decorator(tool_cls: type):
            key = name or tool_cls.__name__.lower().replace("tool", "")
            if key in cls._registry:
                raise ValueError(f"Tool '{key}' already registered")
            cls._registry[key] = tool_cls
            return tool_cls
        return decorator

    @classmethod
    def get(cls, name: str) -> type:
        """Get a registered tool class."""
        if name not in cls._registry:
            raise KeyError(f"Tool '{name}' not found. Available: {list(cls._registry.keys())}")
        return cls._registry[name]

    @classmethod
    def contains(cls, name: str) -> bool:
        return name in cls._registry

    @classmethod
    def keys(cls) -> List[str]:
        return list(cls._registry.keys())

    @classmethod
    def create(cls, name: str, **kwargs) -> BaseTool:
        """Create an instance of a registered tool."""
        tool_cls = cls.get(name)
        return tool_cls(**kwargs)


__all__ = ["ToolSpec", "ToolResult", "BaseTool", "ToolRegistry"]