"""Voice chat session management for ComrAde CLI."""

from __future__ import annotations

import logging
import sys
from dataclasses import dataclass, field
from threading import Lock, Thread
from pathlib import Path
from typing import Any, Optional

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from rich.console import Console

logger = logging.getLogger(__name__)

VOICE_EXIT = object()


@dataclass
class VoiceSession:
    """Manages speech models and state for a voice chat session."""

    config: Any
    _stt_backend: Any = None
    _tts_backend: Any = None

    _loading: Any = field(default_factory=Lock, init=False, repr=False)
    _preloaded: bool = False

    def preload(self):
        if not self._preloaded:
            self._preloaded = True
            Thread(target=self.warm_up, name="voice-preload", daemon=True).start()

    def warm_up(self) -> None:
        """Pre-load speech models in background."""
        try:
            with self._loading:
                self._get_stt().health()
                self._get_tts()
        except Exception as e:
            logger.debug(f"Voice warm-up failed: {e}")

    def _get_stt(self):
        if self._stt_backend is None:
            from comrade.speech import FasterWhisperBackend
            speech_cfg = getattr(self.config, "speech", None)
            self._stt_backend = FasterWhisperBackend(
                model_size=getattr(speech_cfg, "model", "base.en"),
                device=getattr(speech_cfg, "device", "auto"),
                compute_type=getattr(speech_cfg, "compute_type", "float16"),
            )
        return self._stt_backend

    def _get_tts(self):
        if self._tts_backend is None:
            from comrade.speech import get_tts_backend
            speech_cfg = getattr(self.config, "speech", None)
            backend_id = getattr(speech_cfg, "tts_backend", "kokoro")
            if speech_cfg.voice_id.startswith("af_"):
                from comrade.speech.natural import NaturalVoice
                self._tts_backend = NaturalVoice()
            else:
                self._tts_backend = get_tts_backend(backend_id)
        return self._tts_backend

    def transcribe(self, audio: bytes) -> str:
        with self._loading:
            stt = self._get_stt()
        return stt.transcribe(audio, language="en").text

    def speak_natural(self, text: str, on_start=None) -> None:
        speech = self.config.speech
        with self._loading:
            tts = self._get_tts()
        tts.speak(text, voice_id=speech.voice_id, speed=speech.tts_speed, on_start=on_start)

    def synthesize(self, text: str) -> str:
        """Synthesize text to audio file. Returns path to audio file."""
        tts = self._get_tts()
        speech_cfg = getattr(self.config, "speech", None)
        voice_id = getattr(speech_cfg, "voice_id", "")
        speed = getattr(speech_cfg, "tts_speed", 1.0)
        result = tts.synthesize(text, voice_id=voice_id, speed=speed)
        return result.audio_path


def read_voice_input(console: Console, session: VoiceSession) -> Optional[str]:
    """Record voice input and transcribe."""
    try:
        from comrade.speech import record_until_silence
    except ImportError:
        console.print("[red]sounddevice not installed. Install with: pip install sounddevice[/red]")
        return None

    console.print("[dim]🎤 Listening... (speak now)[/dim]")
    try:
        audio = record_until_silence()
    except Exception as e:
        console.print(f"[red]Recording failed: {e}[/red]")
        return None

    console.print("[dim]🔄 Transcribing...[/dim]")
    try:
        text = session.transcribe(audio)
    except Exception as e:
        console.print(f"[red]Transcription failed: {e}[/red]")
        return None

    if not text or not text.strip():
        console.print("[dim]Nothing heard.[/dim]")
        return None

    console.print(f"[green]You:[/green] {text}")
    return text.strip()


def speak(text: str, console: Console, session: VoiceSession) -> None:
    """Synthesize and play speech."""
    if not text or not text.strip():
        return

    console.print("[dim]🔊 Speaking...[/dim]")
    try:
        audio_path = session.synthesize(text)
        from comrade.speech import play_audio_file
        play_audio_file(audio_path)
        # Clean up temp file
        try:
            Path(audio_path).unlink()
        except Exception:
            pass
    except Exception as e:
        console.print(f"[red]TTS failed: {e}[/red]")


__all__ = ["VoiceSession", "read_voice_input", "speak", "VOICE_EXIT"]