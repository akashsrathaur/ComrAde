"""Memory management tools for ComrAde."""

from __future__ import annotations

from typing import Any, List

from comrade.memory.store import Fact, create_fact_store, load_configured_facts
from comrade.tools.base import BaseTool, ToolResult, ToolSpec, ToolRegistry


# Global fact store instance (initialized lazily)
_fact_store = None


def _get_fact_store(config=None) -> "LocalFactStore":
    global _fact_store
    if _fact_store is None:
        if config:
            _fact_store = create_fact_store(
                getattr(config.memory, "backend", "local"),
                path=getattr(config.memory, "facts_path", None),
                max_facts=getattr(config.memory, "max_facts", 1000),
            )
        else:
            _fact_store = create_fact_store()
    return _fact_store


@ToolRegistry.register("remember_fact")
class RememberFactTool(BaseTool):
    """Store a fact in long-term memory."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="remember_fact",
            description="Store a fact in long-term memory for future recall.",
            parameters={
                "type": "object",
                "properties": {
                    "fact": {"type": "string", "description": "The fact to remember"},
                    "source": {"type": "string", "description": "Source of the fact (e.g., 'user', 'conversation')", "default": "user"},
                },
                "required": ["fact"],
            },
            category="memory",
        )

    def execute(self, fact: str, source: str = "user", **_) -> ToolResult:
        try:
            store = _get_fact_store()
            added = store.add(fact, source=source, trust="trusted")
            if added:
                return ToolResult(tool_name="remember_fact", content=f"Remembered: {fact}", success=True)
            else:
                return ToolResult(tool_name="remember_fact", content=f"Fact already exists: {fact}", success=True)
        except Exception as e:
            return ToolResult(tool_name="remember_fact", content="", success=False, error=str(e))


@ToolRegistry.register("recall_facts")
class RecallFactsTool(BaseTool):
    """Recall facts from long-term memory."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="recall_facts",
            description="Recall facts from long-term memory, optionally filtered by query.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Optional query to filter facts"},
                    "limit": {"type": "integer", "description": "Maximum number of facts to return", "default": 20},
                },
            },
            category="memory",
        )

    def execute(self, query: str = "", limit: int = 20, **_) -> ToolResult:
        try:
            store = _get_fact_store()
            from comrade.memory.indexed import ranked
            facts = ranked(store.list(), query, min(50,limit))

            if not facts:
                return ToolResult(tool_name="recall_facts", content="No facts found.", success=True)

            lines = []
            for i, fact in enumerate(facts):
                trust_marker = "✓" if fact.trusted_for_recall else "⚠"
                lines.append(f"{i+1}. [{trust_marker}] {fact.text} (source: {fact.source})")

            return ToolResult(
                tool_name="recall_facts",
                content="\n".join(lines),
                success=True,
                metadata={"count": len(facts)},
            )
        except Exception as e:
            return ToolResult(tool_name="recall_facts", content="", success=False, error=str(e))


@ToolRegistry.register("forget_fact")
class ForgetFactTool(BaseTool):
    """Remove a fact from long-term memory."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="forget_fact",
            description="Remove a fact from long-term memory by exact text.",
            parameters={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Exact text of fact to remove"},
                },
            },
            category="memory",
            requires_confirmation=True,
        )

    def execute(self, index: int = -1, text: str = "", **_) -> ToolResult:
        try:
            store = _get_fact_store()

            if text:
                for key, value, *_ in store.rows():
                    if value == text and store.revise(key, text):
                        return ToolResult("forget_fact", "Memory deleted.")
            return ToolResult("forget_fact", "", False, error="Provide the exact stored fact text.")
        except Exception as e:
            return ToolResult(tool_name="forget_fact", content="", success=False, error=str(e))


@ToolRegistry.register("clear_all_facts")
class ClearAllFactsTool(BaseTool):
    """Clear all facts from long-term memory."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="clear_all_facts",
            description="Clear ALL facts from long-term memory. Use with caution!",
            parameters={
                "type": "object",
                "properties": {
                    "confirm": {"type": "boolean", "description": "Confirm you want to delete all facts", "default": False},
                },
                "required": ["confirm"],
            },
            category="memory",
            requires_confirmation=True,
        )

    def execute(self, confirm: bool = False, **_) -> ToolResult:
        if not confirm:
            return ToolResult(
                tool_name="clear_all_facts",
                content="",
                success=False,
                error="Must confirm=true to clear all facts",
            )
        try:
            store = _get_fact_store()
            count = store.clear()
            return ToolResult(
                tool_name="clear_all_facts",
                content=f"Cleared {count} facts from memory",
                success=True,
            )
        except Exception as e:
            return ToolResult(tool_name="clear_all_facts", content="", success=False, error=str(e))


@ToolRegistry.register("memory_stats")
class MemoryStatsTool(BaseTool):
    """Get memory statistics."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="memory_stats",
            description="Get statistics about long-term memory.",
            parameters={},
            category="memory",
        )

    def execute(self, **_) -> ToolResult:
        try:
            store = _get_fact_store()
            facts = store.list()
            total = len(facts)
            trusted = sum(1 for f in facts if f.trusted_for_recall)
            auto = sum(1 for f in facts if f.trust == "auto")
            trusted_count = sum(1 for f in facts if f.trust == "trusted")
            untrusted = sum(1 for f in facts if f.trust == "untrusted")

            content = (
                f"Memory Statistics:\n"
                f"  Total facts: {total}\n"
                f"  Trusted for recall: {trusted}\n"
                f"  Auto-extracted: {auto}\n"
                f"  User-trusted: {trusted_count}\n"
                f"  Quarantined: {untrusted}\n"
                f"  Store path: {store.path}"
            )
            return ToolResult(tool_name="memory_stats", content=content, success=True)
        except Exception as e:
            return ToolResult(tool_name="memory_stats", content="", success=False, error=str(e))


__all__ = [
    "RememberFactTool",
    "RecallFactsTool",
    "ForgetFactTool",
    "ClearAllFactsTool",
    "MemoryStatsTool",
]