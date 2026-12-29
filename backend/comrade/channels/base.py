"""Base classes for ComrAde channels."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

from comrade.core.events import EventBus, EventType
from comrade.core.registry import ChannelRegistry
from comrade.core.types import ChannelMessage, ChannelStatus


ChannelHandler = Callable[[ChannelMessage], None]


class BaseChannel(ABC):
    """Abstract base class for communication channels."""

    channel_id: str = ""

    def __init__(
        self,
        *,
        bus: Optional[EventBus] = None,
    ) -> None:
        self._bus = bus
        self._handlers: List[ChannelHandler] = []
        self._status = ChannelStatus.DISCONNECTED

    @abstractmethod
    def connect(self) -> None:
        """Establish connection to the channel."""

    @abstractmethod
    def disconnect(self) -> None:
        """Close connection to the channel."""

    @abstractmethod
    def send(
        self,
        channel: str,
        content: str,
        *,
        conversation_id: str = "",
        metadata: Dict[str, Any] | None = None,
    ) -> bool:
        """Send a message through the channel."""

    def status(self) -> ChannelStatus:
        return self._status

    @abstractmethod
    def list_channels(self) -> List[str]:
        """List available channel identifiers."""

    def on_message(self, handler: ChannelHandler) -> None:
        """Register a callback for incoming messages."""
        self._handlers.append(handler)

    def _emit_message(self, message: ChannelMessage) -> None:
        """Emit a received message to all handlers and event bus."""
        for handler in self._handlers:
            try:
                handler(message)
            except Exception:
                pass  # Log but don't break other handlers

        if self._bus is not None:
            self._bus.publish(
                EventType.CHANNEL_MESSAGE_RECEIVED,
                {
                    "channel": message.channel,
                    "sender": message.sender,
                    "content": message.content,
                    "message_id": message.message_id,
                    "conversation_id": message.conversation_id,
                },
            )

    def _emit_status(self, status: ChannelStatus) -> None:
        self._status = status
        if self._bus is not None:
            self._bus.publish(
                EventType.CHANNEL_CONNECTED if status == ChannelStatus.CONNECTED else EventType.CHANNEL_DISCONNECTED,
                {"channel_id": self.channel_id},
            )


__all__ = ["BaseChannel", "ChannelHandler", "ChannelMessage", "ChannelStatus"]