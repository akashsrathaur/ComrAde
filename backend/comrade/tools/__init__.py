"""Tools package for ComrAde."""

from __future__ import annotations

# Import all tools to trigger registration
from comrade.tools.file_ops import (
    FileReadTool,
    FileWriteTool,
    FileListTool,
    FileGlobTool,
    FileGrepTool,
    FileEditTool,
)
from comrade.tools.memory_tools import (
    RememberFactTool,
    RecallFactsTool,
    ForgetFactTool,
    ClearAllFactsTool,
    MemoryStatsTool,
)
from comrade.tools.skill_tools import SkillManageTool
from comrade.tools.tts_tool import TextToSpeechTool
from comrade.tools.base import BaseTool, ToolSpec, ToolResult, ToolRegistry

__all__ = [
    # Base
    "BaseTool",
    "ToolSpec",
    "ToolResult",
    "ToolRegistry",
    # File ops
    "FileReadTool",
    "FileWriteTool",
    "FileListTool",
    "FileGlobTool",
    "FileGrepTool",
    "FileEditTool",
    # Memory
    "RememberFactTool",
    "RecallFactsTool",
    "ForgetFactTool",
    "ClearAllFactsTool",
    "MemoryStatsTool",
    # Skills
    "SkillManageTool",
    # Speech
    "TextToSpeechTool",
]


def get_all_tool_instances(config=None) -> list:
    from comrade.core.config import ComradeConfig
    return create_tools_from_config(config or ComradeConfig())


def get_tool_names_from_config(config) -> list:
    from comrade.offline import LOCAL_TOOLS
    configured = config.agent.tools or ",".join(sorted(LOCAL_TOOLS))
    names = []
    for token in configured.split(","):
        token = token.strip()
        if token == "memory_manage":
            names.extend(["remember_fact", "recall_facts", "forget_fact", "clear_all_facts", "memory_stats"])
        elif token in LOCAL_TOOLS:
            names.append(token)
    return list(dict.fromkeys(names))


def create_tools_from_config(config) -> list:
    """Create tool instances based on config."""
    tool_names = get_tool_names_from_config(config)
    from comrade.tools import memory_tools
    from comrade.memory import create_fact_store
    if config.memory.enabled:
        memory_tools._fact_store = create_fact_store(config.memory.backend, path=config.memory.facts_path, max_facts=config.memory.max_facts)
    else:
        tool_names = [name for name in tool_names if name not in {"remember_fact", "recall_facts", "forget_fact", "clear_all_facts", "memory_stats"}]
    instances = []
    for name in tool_names:
        if ToolRegistry.contains(name):
            try:
                instances.append(ToolRegistry.create(name))
            except Exception as e:
                print(f"Warning: Failed to create tool '{name}': {e}")
    return instances
