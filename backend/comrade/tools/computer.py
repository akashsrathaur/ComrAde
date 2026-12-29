"""Computer control tools for ComrAde (macOS/Windows/Linux)."""

from __future__ import annotations

import platform
import subprocess
import time
from pathlib import Path
from typing import Any

try:
    import pyautogui
except ImportError:
    pyautogui = None

from comrade.tools.base import BaseTool, ToolResult, ToolSpec, ToolRegistry


def _run_applescript(script: str) -> str:
    """Execute AppleScript and return output."""
    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode != 0:
        raise RuntimeError(f"AppleScript failed: {result.stderr}")
    return result.stdout.strip()


@ToolRegistry.register("open_app")
class OpenAppTool(BaseTool):
    """Open an application."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="open_app",
            description="Open an application by name.",
            parameters={
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "Name of the application to open"},
                },
                "required": ["app_name"],
            },
            category="computer",
        )

    def execute(self, app_name: str, **_) -> ToolResult:
        try:
            system = platform.system()
            if system == "Darwin":
                subprocess.run(["open", "-a", app_name], check=True, timeout=10)
            elif system == "Windows":
                pyautogui.press("win")
                time.sleep(0.3)
                pyautogui.write(app_name)
                time.sleep(0.3)
                pyautogui.press("enter")
            elif system == "Linux":
                subprocess.run([app_name], check=False, start_new_session=True)
            else:
                return ToolResult(tool_name="open_app", content="", success=False, error=f"Unsupported OS: {system}")
            return ToolResult(tool_name="open_app", content=f"Opened {app_name}", success=True)
        except Exception as e:
            return ToolResult(tool_name="open_app", content="", success=False, error=str(e))


@ToolRegistry.register("close_app")
class CloseAppTool(BaseTool):
    """Close an application."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="close_app",
            description="Close an application by name.",
            parameters={
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "Name of the application to close"},
                },
                "required": ["app_name"],
            },
            category="computer",
        )

    def execute(self, app_name: str, **_) -> ToolResult:
        try:
            system = platform.system()
            if system == "Darwin":
                subprocess.run(["osascript", "-e", "on run argv", "-e", "tell application (item 1 of argv) to quit", "-e", "end run", app_name], check=True, timeout=10)
            elif system == "Windows":
                subprocess.run(["taskkill", "/IM", f"{app_name}.exe", "/F"], check=False)
            elif system == "Linux":
                subprocess.run(["pkill", "-f", app_name], check=False)
            else:
                return ToolResult(tool_name="close_app", content="", success=False, error=f"Unsupported OS: {system}")
            return ToolResult(tool_name="close_app", content=f"Closed {app_name}", success=True)
        except Exception as e:
            return ToolResult(tool_name="close_app", content="", success=False, error=str(e))


@ToolRegistry.register("type_text")
class TypeTextTool(BaseTool):
    """Type text at the current cursor position."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="type_text",
            description="Type text at the current cursor position.",
            parameters={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text to type"},
                    "interval": {"type": "number", "description": "Delay between keystrokes (seconds)", "default": 0.01},
                },
                "required": ["text"],
            },
            category="computer",
        )

    def execute(self, text: str, interval: float = 0.01, **_) -> ToolResult:
        try:
            pyautogui.write(text, interval=interval)
            return ToolResult(tool_name="type_text", content=f"Typed: {text[:50]}{'...' if len(text) > 50 else ''}", success=True)
        except Exception as e:
            return ToolResult(tool_name="type_text", content="", success=False, error=str(e))


@ToolRegistry.register("press_key")
class PressKeyTool(BaseTool):
    """Press a keyboard key or key combination."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="press_key",
            description="Press a keyboard key (e.g., 'enter', 'space', 'esc', 'cmd+c').",
            parameters={
                "type": "object",
                "properties": {
                    "key": {"type": "string", "description": "Key to press (e.g., 'enter', 'tab', 'cmd+c')"},
                },
                "required": ["key"],
            },
            category="computer",
        )

    def execute(self, key: str, **_) -> ToolResult:
        try:
            # Handle key combinations like "cmd+c"
            if "+" in key:
                keys = key.split("+")
                pyautogui.hotkey(*keys)
            else:
                pyautogui.press(key)
            return ToolResult(tool_name="press_key", content=f"Pressed {key}", success=True)
        except Exception as e:
            return ToolResult(tool_name="press_key", content="", success=False, error=str(e))


@ToolRegistry.register("click")
class ClickTool(BaseTool):
    """Click at a screen position."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="click",
            description="Click at screen coordinates (x, y).",
            parameters={
                "type": "object",
                "properties": {
                    "x": {"type": "integer", "description": "X coordinate"},
                    "y": {"type": "integer", "description": "Y coordinate"},
                    "button": {"type": "string", "enum": ["left", "right", "middle"], "default": "left"},
                    "clicks": {"type": "integer", "default": 1},
                },
                "required": ["x", "y"],
            },
            category="computer",
        )

    def execute(self, x: int, y: int, button: str = "left", clicks: int = 1, **_) -> ToolResult:
        try:
            pyautogui.click(x, y, button=button, clicks=clicks)
            return ToolResult(tool_name="click", content=f"Clicked at ({x}, {y})", success=True)
        except Exception as e:
            return ToolResult(tool_name="click", content="", success=False, error=str(e))


@ToolRegistry.register("move_mouse")
class MoveMouseTool(BaseTool):
    """Move mouse to a screen position."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="move_mouse",
            description="Move mouse to screen coordinates (x, y).",
            parameters={
                "type": "object",
                "properties": {
                    "x": {"type": "integer", "description": "X coordinate"},
                    "y": {"type": "integer", "description": "Y coordinate"},
                    "duration": {"type": "number", "description": "Move duration in seconds", "default": 0.25},
                },
                "required": ["x", "y"],
            },
            category="computer",
        )

    def execute(self, x: int, y: int, duration: float = 0.25, **_) -> ToolResult:
        try:
            pyautogui.moveTo(x, y, duration=duration)
            return ToolResult(tool_name="move_mouse", content=f"Moved mouse to ({x}, {y})", success=True)
        except Exception as e:
            return ToolResult(tool_name="move_mouse", content="", success=False, error=str(e))


@ToolRegistry.register("take_screenshot")
class TakeScreenshotTool(BaseTool):
    """Take a screenshot of the screen."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="take_screenshot",
            description="Take a screenshot and save it to a file.",
            parameters={
                "type": "object",
                "properties": {
                    "filename": {"type": "string", "description": "Output filename (optional, auto-generated if empty)"},
                    "region": {"type": "array", "items": {"type": "integer"}, "description": "Region [x, y, width, height] (optional)"},
                },
            },
            category="computer",
        )

    def execute(self, filename: str = "", region: list = None, **_) -> ToolResult:
        try:
            from comrade.core.paths import get_data_dir
            screenshots_dir = get_data_dir() / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)

            if not filename:
                from datetime import datetime
                filename = f"screenshot_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"

            if Path(filename).name != filename or filename in {".", ".."}:
                raise ValueError("Filename must be a simple basename")
            filepath = screenshots_dir / filename

            if region and len(region) == 4:
                screenshot = pyautogui.screenshot(region=tuple(region))
            else:
                screenshot = pyautogui.screenshot()

            screenshot.save(str(filepath))
            return ToolResult(
                tool_name="take_screenshot",
                content=f"Screenshot saved to {filepath}",
                success=True,
                metadata={"path": str(filepath)},
            )
        except Exception as e:
            return ToolResult(tool_name="take_screenshot", content="", success=False, error=str(e))


@ToolRegistry.register("change_volume")
class ChangeVolumeTool(BaseTool):
    """Change system volume."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="change_volume",
            description="Change system volume (0-100).",
            parameters={
                "type": "object",
                "properties": {
                    "level": {"type": "integer", "description": "Volume level (0-100)", "minimum": 0, "maximum": 100},
                },
                "required": ["level"],
            },
            category="computer",
        )

    def execute(self, level: int, **_) -> ToolResult:
        try:
            level = max(0, min(100, int(level)))
            system = platform.system()
            if system == "Darwin":
                _run_applescript(f"set volume output volume {level}")
            elif system == "Windows":
                # Windows volume steps by 2
                for _ in range(50):
                    pyautogui.press("volumedown")
                for _ in range(level // 2):
                    pyautogui.press("volumeup")
            elif system == "Linux":
                subprocess.run(["pactl", "set-sink-volume", "@DEFAULT_SINK@", f"{level}%"], check=False)
            else:
                return ToolResult(tool_name="change_volume", content="", success=False, error=f"Unsupported OS: {system}")
            return ToolResult(tool_name="change_volume", content=f"Volume set to {level}%", success=True)
        except Exception as e:
            return ToolResult(tool_name="change_volume", content="", success=False, error=str(e))


@ToolRegistry.register("press_hotkey")
class PressHotkeyTool(BaseTool):
    """Press a keyboard hotkey combination."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="press_hotkey",
            description="Press a keyboard hotkey combination (e.g., 'cmd+shift+4').",
            parameters={
                "type": "object",
                "properties": {
                    "keys": {"type": "string", "description": "Keys separated by + (e.g., 'cmd+shift+4')"},
                },
                "required": ["keys"],
            },
            category="computer",
        )

    def execute(self, keys: str, **_) -> ToolResult:
        try:
            key_list = keys.split("+")
            pyautogui.hotkey(*key_list)
            return ToolResult(tool_name="press_hotkey", content=f"Pressed hotkey: {keys}", success=True)
        except Exception as e:
            return ToolResult(tool_name="press_hotkey", content="", success=False, error=str(e))


__all__ = [
    "OpenAppTool",
    "CloseAppTool",
    "TypeTextTool",
    "PressKeyTool",
    "ClickTool",
    "MoveMouseTool",
    "TakeScreenshotTool",
    "ChangeVolumeTool",
    "PressHotkeyTool",
]