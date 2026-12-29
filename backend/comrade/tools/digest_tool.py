"""Digest collection tool for ComrAde morning briefing."""

from __future__ import annotations

import json
from typing import Any, List

from comrade.channels import create_channels_from_config
from comrade.tools.base import BaseTool, ToolResult, ToolSpec, ToolRegistry


@ToolRegistry.register("digest_collect")
class DigestCollectTool(BaseTool):
    """Collect data from configured sources for morning digest."""

    def __init__(self, config=None, bus=None):
        self._config = config
        self._bus = bus
        self._channels = {}
        if config:
            self._channels = create_channels_from_config(config, bus)

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="digest_collect",
            description="Collect data from connected services (Gmail, Calendar, etc.) for daily briefing.",
            parameters={
                "type": "object",
                "properties": {
                    "sources": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of source names to query (gmail, calendar, web_search)",
                    },
                    "hours_back": {"type": "integer", "description": "Hours of history to fetch", "default": 24},
                },
                "required": ["sources"],
            },
            category="digest",
        )

    def execute(self, sources: List[str], hours_back: int = 24, **_) -> ToolResult:
        try:
            collected = {}

            # Connect only after the user approves the collection tool.
            for name in ("gmail", "calendar"):
                if name not in sources or name not in self._channels:
                    continue
                channel = self._channels[name]
                try:
                    if channel.status().value != "connected":
                        channel.connect(poll=False)
                    if channel.status().value != "connected":
                        collected[name] = {"error": "Not connected"}
                    elif name == "gmail":
                        collected[name] = channel.unread_messages()
                    else:
                        collected[name] = channel.get_upcoming_events(hours_back=hours_back)
                except Exception as exc:
                    collected[name] = {"error": str(exc)}
                finally:
                    channel.disconnect()

            # Web search for news/weather
            if "web_search" in sources:
                try:
                    from comrade.tools.web_search import WebSearchTool
                    ws = WebSearchTool()
                    news_result = ws.execute(query="top news today", max_results=3)
                    weather_result = ws.execute(query="weather today", max_results=1)
                    collected["web_search"] = f"News:\n{news_result.content}\n\nWeather:\n{weather_result.content}"
                except Exception:
                    collected["web_search"] = "Web search unavailable"

            if not collected:
                return ToolResult(
                    tool_name="digest_collect",
                    content="No data sources available or connected",
                    success=True,
                )

            return ToolResult(
                tool_name="digest_collect",
                content=json.dumps(collected, indent=2),
                success=True,
                metadata={"sources": list(collected.keys())},
            )
        except Exception as e:
            return ToolResult(tool_name="digest_collect", content="", success=False, error=str(e))


__all__ = ["DigestCollectTool"]