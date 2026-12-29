"""File operation tools for ComrAde."""

from __future__ import annotations

import os
import glob
import fnmatch
from pathlib import Path
from typing import Any, List

from comrade.tools.base import BaseTool, ToolResult, ToolSpec, ToolRegistry


def _safe_path(path: str, base_dir: Path = None) -> Path:
    """Resolve path safely, preventing directory traversal."""
    if base_dir is None:
        base_dir = Path(os.environ.get("COMRADE_WORKSPACE", str(Path.cwd()))).expanduser()
    target = (base_dir / path).expanduser().resolve()
    base_resolved = base_dir.resolve()
    try:
        target.relative_to(base_resolved)
    except ValueError:
        raise ValueError(f"Path '{path}' escapes base directory")
    return target


def _local_pattern(pattern: str) -> str:
    if Path(pattern).is_absolute() or ".." in Path(pattern).parts:
        raise ValueError("Patterns must stay within the workspace")
    return pattern


@ToolRegistry.register("file_read")
class FileReadTool(BaseTool):
    """Read the contents of a file."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="file_read",
            description="Read the contents of a file. Returns the file content as text.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file to read"},
                    "offset": {"type": "integer", "description": "Line number to start reading from (0-indexed)", "default": 0},
                    "limit": {"type": "integer", "description": "Maximum number of lines to read", "default": 2000},
                },
                "required": ["path"],
            },
            category="file",
        )

    def execute(self, path: str, offset: int = 0, limit: int = 2000, **_) -> ToolResult:
        try:
            target = _safe_path(path)
            if not target.exists():
                return ToolResult(tool_name="file_read", content="", success=False, error=f"File not found: {path}")
            if not target.is_file():
                return ToolResult(tool_name="file_read", content="", success=False, error=f"Not a file: {path}")

            content = target.read_text(encoding="utf-8", errors="replace")
            lines = content.splitlines()
            selected = lines[offset:offset + limit]
            result = "\n".join(selected)
            if offset > 0 or len(lines) > offset + limit:
                result += f"\n... (showing lines {offset+1}-{offset+len(selected)} of {len(lines)})"
            return ToolResult(tool_name="file_read", content=result, success=True)
        except Exception as e:
            return ToolResult(tool_name="file_read", content="", success=False, error=str(e))


@ToolRegistry.register("file_write")
class FileWriteTool(BaseTool):
    """Write content to a file (creates or overwrites)."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="file_write",
            description="Write content to a file. Creates parent directories if needed.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file to write"},
                    "content": {"type": "string", "description": "Content to write"},
                    "mode": {"type": "string", "enum": ["w", "a"], "description": "Write mode: 'w' for overwrite, 'a' for append", "default": "w"},
                },
                "required": ["path", "content"],
            },
            category="file",
            requires_confirmation=True,
        )

    def execute(self, path: str, content: str, mode: str = "w", **_) -> ToolResult:
        try:
            target = _safe_path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return ToolResult(tool_name="file_write", content=f"Written {len(content)} chars to {path}", success=True)
        except Exception as e:
            return ToolResult(tool_name="file_write", content="", success=False, error=str(e))


@ToolRegistry.register("file_list")
class FileListTool(BaseTool):
    """List files and directories in a path."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="file_list",
            description="List files and directories in a given path.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Directory path to list", "default": "."},
                    "pattern": {"type": "string", "description": "Glob pattern to filter (e.g., '*.py')", "default": "*"},
                    "recursive": {"type": "boolean", "description": "List recursively", "default": False},
                },
            },
            category="file",
        )

    def execute(self, path: str = ".", pattern: str = "*", recursive: bool = False, **_) -> ToolResult:
        try:
            target = _safe_path(path)
            if not target.exists():
                return ToolResult(tool_name="file_list", content="", success=False, error=f"Path not found: {path}")
            if not target.is_dir():
                return ToolResult(tool_name="file_list", content="", success=False, error=f"Not a directory: {path}")

            if recursive:
                matches = []
                for root, dirs, files in os.walk(target):
                    for name in files + dirs:
                        if fnmatch.fnmatch(name, pattern):
                            rel = Path(root).relative_to(target) / name
                            matches.append(str(rel))
            else:
                matches = [p.name for p in target.glob(_local_pattern(pattern))]

            result = "\n".join(sorted(matches)) if matches else "(empty)"
            return ToolResult(tool_name="file_list", content=result, success=True)
        except Exception as e:
            return ToolResult(tool_name="file_list", content="", success=False, error=str(e))


@ToolRegistry.register("file_glob")
class FileGlobTool(BaseTool):
    """Find files matching a glob pattern."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="file_glob",
            description="Find files matching a glob pattern recursively.",
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Glob pattern (e.g., '**/*.py')"},
                    "root": {"type": "string", "description": "Root directory to search from", "default": "."},
                },
                "required": ["pattern"],
            },
            category="file",
        )

    def execute(self, pattern: str, root: str = ".", **_) -> ToolResult:
        try:
            target = _safe_path(root)
            matches = list(target.rglob(_local_pattern(pattern)))
            rel_paths = [str(p.relative_to(target)) for p in matches]
            result = "\n".join(sorted(rel_paths)) if rel_paths else "(no matches)"
            return ToolResult(tool_name="file_glob", content=result, success=True)
        except Exception as e:
            return ToolResult(tool_name="file_glob", content="", success=False, error=str(e))


@ToolRegistry.register("file_grep")
class FileGrepTool(BaseTool):
    """Search for a pattern in files."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="file_grep",
            description="Search for a regex pattern in files under a directory.",
            parameters={
                "type": "object",
                "properties": {
                    "pattern": {"type": "string", "description": "Regex pattern to search for"},
                    "path": {"type": "string", "description": "Directory to search in", "default": "."},
                    "include": {"type": "string", "description": "File pattern to include (e.g., '*.py')", "default": "*"},
                    "ignore_case": {"type": "boolean", "default": False},
                    "context": {"type": "integer", "description": "Lines of context around matches", "default": 2},
                },
                "required": ["pattern"],
            },
            category="file",
        )

    def execute(self, pattern: str, path: str = ".", include: str = "*", ignore_case: bool = False, context: int = 2, **_) -> ToolResult:
        try:
            import re
            target = _safe_path(path)
            flags = re.IGNORECASE if ignore_case else 0
            regex = re.compile(pattern, flags)

            matches = []
            for file_path in target.rglob(_local_pattern(include)):
                if not file_path.resolve().is_relative_to(target) or not file_path.is_file():
                    continue
                try:
                    content = file_path.read_text(encoding="utf-8", errors="replace")
                except Exception:
                    continue
                lines = content.splitlines()
                for i, line in enumerate(lines):
                    if regex.search(line):
                        start = max(0, i - context)
                        end = min(len(lines), i + context + 1)
                        context_lines = lines[start:end]
                        rel = file_path.relative_to(target)
                        matches.append(f"{rel}:{i+1}: " + "\n".join(f"  {start+j+1}: {l}" for j, l in enumerate(context_lines)))

            result = "\n\n".join(matches) if matches else "(no matches)"
            return ToolResult(tool_name="file_grep", content=result, success=True)
        except Exception as e:
            return ToolResult(tool_name="file_grep", content="", success=False, error=str(e))


@ToolRegistry.register("file_edit")
class FileEditTool(BaseTool):
    """Edit a file by replacing a specific string."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="file_edit",
            description="Replace a specific string in a file with a new string.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Path to the file to edit"},
                    "old_string": {"type": "string", "description": "Exact string to replace"},
                    "new_string": {"type": "string", "description": "String to replace with"},
                    "replace_all": {"type": "boolean", "description": "Replace all occurrences", "default": False},
                },
                "required": ["path", "old_string", "new_string"],
            },
            category="file",
            requires_confirmation=True,
        )

    def execute(self, path: str, old_string: str, new_string: str, replace_all: bool = False, **_) -> ToolResult:
        try:
            target = _safe_path(path)
            if not target.exists():
                return ToolResult(tool_name="file_edit", content="", success=False, error=f"File not found: {path}")

            content = target.read_text(encoding="utf-8")
            if old_string not in content:
                return ToolResult(tool_name="file_edit", content="", success=False, error="Old string not found in file")

            if replace_all:
                new_content = content.replace(old_string, new_string)
                count = content.count(old_string)
            else:
                if content.count(old_string) > 1:
                    return ToolResult(tool_name="file_edit", content="", success=False, error="Multiple matches found; use replace_all=true")
                new_content = content.replace(old_string, new_string, 1)
                count = 1

            target.write_text(new_content, encoding="utf-8")
            return ToolResult(tool_name="file_edit", content=f"Replaced {count} occurrence(s) in {path}", success=True)
        except Exception as e:
            return ToolResult(tool_name="file_edit", content="", success=False, error=str(e))


__all__ = [
    "FileReadTool",
    "FileWriteTool",
    "FileListTool",
    "FileGlobTool",
    "FileGrepTool",
    "FileEditTool",
]