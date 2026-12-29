"""Text-to-speech tool for ComrAde."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from comrade.tools.base import BaseTool, ToolResult, ToolSpec, ToolRegistry


@ToolRegistry.register("text_to_speech")
class TextToSpeechTool(BaseTool):
    """Synthesize text to speech using configured TTS backend."""

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="text_to_speech",
            description="Convert text to speech audio file.",
            parameters={
                "type": "object",
                "properties": {
                    "text": {"type": "string", "description": "Text to synthesize"},
                    "voice_id": {"type": "string", "description": "Voice ID (backend-specific)"},
                    "backend": {"type": "string", "description": "TTS backend (macos-say)"},
                    "speed": {"type": "number", "description": "Speech speed multiplier", "default": 1.0},
                    "output_dir": {"type": "string", "description": "Output directory"},
                },
                "required": ["text"],
            },
            category="speech",
        )

    def execute(self, text: str, voice_id: str = "", backend: str = "macos-say", speed: float = 1.0, output_dir: str = "", **_) -> ToolResult:
        try:
            from comrade.speech import get_tts_backend

            if output_dir:
                from comrade.tools.file_ops import _safe_path
                output_dir = str(_safe_path(output_dir))
            tts = get_tts_backend(backend)
            result = tts.synthesize(text, voice_id=voice_id, speed=speed)

            # Copy to output dir if specified
            if output_dir:
                out_dir = Path(output_dir)
                out_dir.mkdir(parents=True, exist_ok=True)
                import shutil
                dest = out_dir / Path(result.audio_path).name
                shutil.move(result.audio_path, dest)
                result = ToolResult(
                    tool_name="text_to_speech",
                    content=f"Audio saved to {dest}",
                    success=True,
                    metadata={"audio_path": str(dest), "duration": result.duration_seconds},
                )
            else:
                result = ToolResult(
                    tool_name="text_to_speech",
                    content=f"Audio generated ({result.duration_seconds:.1f}s)",
                    success=True,
                    metadata={"audio_path": result.audio_path, "duration": result.duration_seconds},
                )
            return result
        except Exception as e:
            return ToolResult(tool_name="text_to_speech", content="", success=False, error=str(e))


__all__ = ["TextToSpeechTool"]