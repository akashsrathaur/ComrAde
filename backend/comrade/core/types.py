"""Shared type definitions for ComrAde."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Union
from uuid import uuid4


class Role(str, Enum):
    """Message roles in conversation."""
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass(slots=True)
class Message:
    """Conversation message."""
    role: Role
    content: str
    name: str = ""
    tool_call_id: str = ""
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ToolCall:
    """Tool invocation request."""
    id: str = field(default_factory=lambda: f"call_{uuid4().hex[:8]}")
    name: str = ""
    arguments: str = "{}"
    arguments_parsed: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if self.arguments and not self.arguments_parsed:
            try:
                import json
                parsed = self.arguments if isinstance(self.arguments, dict) else json.loads(self.arguments)
                self.arguments_parsed = parsed if isinstance(parsed, dict) else {}
            except Exception:
                self.arguments_parsed = {}


@dataclass(slots=True)
class ToolResult:
    """Tool execution result."""
    tool_name: str
    content: str
    success: bool = True
    metadata: Dict[str, Any] = field(default_factory=dict)
    error: str = ""


@dataclass(slots=True)
class ToolSpec:
    """Tool specification for LLM function calling."""
    name: str
    description: str
    parameters: Dict[str, Any]
    category: str = "general"
    required_capabilities: List[str] = field(default_factory=list)
    requires_confirmation: bool = False


@dataclass(slots=True)
class AgentContext:
    """Context passed to agents during execution."""
    conversation: List[Message] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    available_tools: List[str] = field(default_factory=list)
    max_turns: int = 10
    current_turn: int = 0


@dataclass(slots=True)
class AgentResult:
    """Result from agent execution."""
    content: str
    tool_results: List[ToolResult] = field(default_factory=list)
    turns: int = 1
    metadata: Dict[str, Any] = field(default_factory=dict)
    success: bool = True
    error: str = ""


@dataclass(slots=True)
class TranscriptionResult:
    """Speech-to-text result."""
    text: str
    language: Optional[str] = None
    confidence: Optional[float] = None
    duration_seconds: float = 0.0
    segments: List["Segment"] = field(default_factory=list)


@dataclass(slots=True)
class Segment:
    """Transcription segment with timing."""
    text: str
    start: float
    end: float
    confidence: Optional[float] = None


@dataclass(slots=True)
class TTSResult:
    """Text-to-speech result."""
    audio_path: str
    duration_seconds: float = 0.0
    sample_rate: int = 24000
    backend: str = ""


@dataclass(slots=True)
class ChannelMessage:
    """Incoming channel message."""
    channel: str
    sender: str
    content: str
    message_id: str = ""
    conversation_id: str = ""
    metadata: Dict[str, Any] = field(default_factory=dict)


class ChannelStatus(str, Enum):
    """Channel connection status."""
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    ERROR = "error"


@dataclass(slots=True)
class HardwareInfo:
    """Detected hardware information."""
    platform: str = ""
    cpu_brand: str = ""
    cpu_count: int = 0
    ram_gb: float = 0.0
    gpu_vendor: str = ""
    gpu_name: str = ""
    gpu_vram_gb: float = 0.0
    gpu_count: int = 0
    is_apple_silicon: bool = False
    apple_chip: str = ""


__all__ = [
    "Role",
    "Message",
    "ToolCall",
    "ToolResult",
    "ToolSpec",
    "AgentContext",
    "AgentResult",
    "TranscriptionResult",
    "Segment",
    "TTSResult",
    "ChannelMessage",
    "ChannelStatus",
    "HardwareInfo",
]