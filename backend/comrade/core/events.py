"""Event bus for decoupled communication between components."""

from __future__ import annotations

import logging
import threading
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional
from uuid import uuid4

logger = logging.getLogger(__name__)


class EventType:
    """Standard event types used across ComrAde."""
    
    # Chat/LLM events
    CHAT_EXCHANGE_COMPLETED = "chat.exchange_completed"
    CHAT_TURN_START = "chat.turn_start"
    CHAT_TURN_END = "chat.turn_end"
    
    # Channel events
    CHANNEL_MESSAGE_RECEIVED = "channel.message_received"
    CHANNEL_MESSAGE_SENT = "channel.message_sent"
    CHANNEL_CONNECTED = "channel.connected"
    CHANNEL_DISCONNECTED = "channel.disconnected"
    
    # Agent events
    AGENT_TURN_START = "agent.turn_start"
    AGENT_TURN_END = "agent.turn_end"
    AGENT_TOOL_CALL = "agent.tool_call"
    AGENT_TOOL_RESULT = "agent.tool_result"
    AGENT_SPAWNED = "agent.spawned"
    AGENT_STOPPED = "agent.stopped"
    
    # Memory events
    MEMORY_FACT_EXTRACTED = "memory.fact_extracted"
    MEMORY_FACT_STORED = "memory.fact_stored"
    
    # Voice events
    VOICE_WAKE_WORD = "voice.wake_word"
    VOICE_LISTENING_START = "voice.listening_start"
    VOICE_LISTENING_END = "voice.listening_end"
    VOICE_SPEAKING_START = "voice.speaking_start"
    VOICE_SPEAKING_END = "voice.speaking_end"
    
    # System events
    SYSTEM_STARTUP = "system.startup"
    SYSTEM_SHUTDOWN = "system.shutdown"
    SYSTEM_ERROR = "system.error"


@dataclass
class Event:
    """Event payload."""
    type: str
    data: Dict[str, Any] = field(default_factory=dict)
    source: str = ""
    event_id: str = field(default_factory=lambda: uuid4().hex[:12])
    timestamp: float = field(default_factory=lambda: __import__('time').time())


Handler = Callable[[Event], None]


class EventBus:
    """Thread-safe event bus for pub/sub communication."""
    
    def __init__(self, record_history: bool = False, max_history: int = 1000):
        self._handlers: Dict[str, List[Handler]] = defaultdict(list)
        self._lock = threading.RLock()
        self._record_history = record_history
        self._max_history = max_history
        self._history: List[Event] = []
    
    def subscribe(self, event_type: str, handler: Handler) -> None:
        """Subscribe a handler to an event type."""
        with self._lock:
            self._handlers[event_type].append(handler)
    
    def unsubscribe(self, event_type: str, handler: Handler) -> None:
        """Unsubscribe a handler from an event type."""
        with self._lock:
            if handler in self._handlers[event_type]:
                self._handlers[event_type].remove(handler)
    
    def publish(self, event_type: str, data: Dict[str, Any] = None, source: str = "") -> None:
        """Publish an event to all subscribers."""
        event = Event(type=event_type, data=data or {}, source=source)
        
        with self._lock:
            handlers = list(self._handlers.get(event_type, []))
            if self._record_history:
                self._history.append(event)
                if len(self._history) > self._max_history:
                    self._history = self._history[-self._max_history:]
        
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                logger.debug(f"Event handler error for {event_type}: {e}", exc_info=True)
    
    def get_history(self, event_type: str = None, limit: int = 100) -> List[Event]:
        """Get event history, optionally filtered by type."""
        with self._lock:
            if event_type:
                return [e for e in self._history if e.type == event_type][-limit:]
            return self._history[-limit:]
    
    def clear_history(self) -> None:
        """Clear event history."""
        with self._lock:
            self._history.clear()


# Global event bus instance
_global_bus: Optional[EventBus] = None


def get_event_bus() -> EventBus:
    """Get the global event bus instance."""
    global _global_bus
    if _global_bus is None:
        _global_bus = EventBus()
    return _global_bus


def set_event_bus(bus: EventBus) -> None:
    """Set the global event bus instance."""
    global _global_bus
    _global_bus = bus


__all__ = [
    "EventType",
    "Event",
    "EventBus",
    "get_event_bus",
    "set_event_bus",
]