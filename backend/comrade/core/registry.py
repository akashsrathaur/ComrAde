"""Plugin registry system for ComrAde agents, tools, skills, and speech backends."""

from __future__ import annotations

from typing import Any, Dict, Generic, List, Optional, Type, TypeVar

T = TypeVar("T")


class Registry(Generic[T]):
    """Generic registry for plugin discovery and instantiation."""
    
    def __init__(self, name: str):
        self.name = name
        self._registry: Dict[str, Type[T]] = {}
        self._instances: Dict[str, T] = {}
    
    def register(self, key: str) -> callable:
        """Decorator to register a class."""
        def decorator(cls: Type[T]) -> Type[T]:
            if key in self._registry:
                raise ValueError(f"{self.name} '{key}' already registered")
            self._registry[key] = cls
            return cls
        return decorator
    
    def register_value(self, key: str, value: Type[T]) -> None:
        """Register a class directly."""
        if key in self._registry:
            raise ValueError(f"{self.name} '{key}' already registered")
        self._registry[key] = value
    
    def get(self, key: str) -> Type[T]:
        """Get a registered class by key."""
        if key not in self._registry:
            raise KeyError(f"{self.name} '{key}' not found. Available: {list(self._registry.keys())}")
        return self._registry[key]
    
    def contains(self, key: str) -> bool:
        """Check if a key is registered."""
        return key in self._registry
    
    def keys(self) -> List[str]:
        """Get all registered keys."""
        return list(self._registry.keys())
    
    def create(self, key: str, *args: Any, **kwargs: Any) -> T:
        """Create an instance of a registered class."""
        cls = self.get(key)
        return cls(*args, **kwargs)
    
    def get_instance(self, key: str, *args: Any, **kwargs: Any) -> T:
        """Get or create a singleton instance."""
        if key not in self._instances:
            self._instances[key] = self.create(key, *args, **kwargs)
        return self._instances[key]
    
    def clear_instances(self) -> None:
        """Clear all singleton instances."""
        self._instances.clear()


# Global registries
AgentRegistry = Registry["BaseAgent"]("agent")
ToolRegistry = Registry["BaseTool"]("tool")
SpeechRegistry = Registry["SpeechBackend"]("speech")
ChannelRegistry = Registry["BaseChannel"]("channel")
FactStoreRegistry = Registry["FactStore"]("fact_store")

__all__ = [
    "Registry",
    "AgentRegistry",
    "ToolRegistry", 
    "SpeechRegistry",
    "ChannelRegistry",
    "FactStoreRegistry",
]