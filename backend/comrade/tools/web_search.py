"""Web search tool for ComrAde."""

from __future__ import annotations

from typing import Any

from comrade.tools.base import BaseTool, ToolResult, ToolSpec, ToolRegistry


@ToolRegistry.register("web_search")
class WebSearchTool(BaseTool):
    """Search the web using DuckDuckGo (DDGS)."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="web_search",
            description="Search the web for current information using DuckDuckGo.",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "max_results": {"type": "integer", "description": "Maximum number of results", "default": 5},
                    "region": {"type": "string", "description": "Search region (e.g., 'us-en', 'uk-en')", "default": "us-en"},
                },
                "required": ["query"],
            },
            category="web",
        )

    def execute(self, query: str, max_results: int = 5, region: str = "us-en", **_) -> ToolResult:
        try:
            from ddgs import DDGS
        except ImportError:
            return ToolResult(
                tool_name="web_search",
                content="",
                success=False,
                error="ddgs not installed. Install with: pip install ddgs",
            )

        try:
            results = DDGS().text(query, max_results=max_results, region=region)
            if not results:
                return ToolResult(
                    tool_name="web_search",
                    content="No results found.",
                    success=True,
                )

            snippets = []
            for i, r in enumerate(results, 1):
                title = r.get("title", "")
                body = r.get("body", "")
                href = r.get("href", "")
                snippets.append(f"{i}. {title}\n   {body}\n   Source: {href}")

            content = "\n\n".join(snippets)
            return ToolResult(
                tool_name="web_search",
                content=content,
                success=True,
                metadata={"query": query, "results_count": len(results)},
            )
        except Exception as e:
            return ToolResult(
                tool_name="web_search",
                content="",
                success=False,
                error=f"Search failed: {e}",
            )


__all__ = ["WebSearchTool"]