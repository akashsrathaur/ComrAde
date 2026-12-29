"""Text-to-speech backends for ComrAde."""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional

from comrade.core.registry import SpeechRegistry
from comrade.core.types import TTSResult

logger = logging.getLogger(__name__)


class TTSBackend(ABC):
    """Abstract TTS backend."""

    @property
    @abstractmethod
    def backend_id(self) -> str:
        pass

    @abstractmethod
    def synthesize(self, text: str, voice_id: str = "", speed: float = 1.0) -> TTSResult:
        pass

    @abstractmethod
    def health(self) -> bool:
        pass

    @abstractmethod
    def available_voices(self) -> List[str]:
        pass


@SpeechRegistry.register("kokoro")
class KokoroTTSBackend(TTSBackend):
    """Kokoro ONNX TTS - fast, local, high quality."""

    backend_id = "kokoro"

    def __init__(self, model_path: str = "", voices_path: str = "") -> None:
        self._model_path = model_path
        self._voices_path = voices_path
        self._pipeline = None
        self._last_error: Optional[str] = None

    def _ensure_pipeline(self):
        if self._pipeline is None:
            try:
                from kokoro import KPipeline
                lang_code = "a"  # American English
                self._pipeline = KPipeline(lang_code=lang_code)
            except ImportError:
                self._last_error = "kokoro-onnx not installed. Install with: pip install kokoro-onnx"
                raise
        self._last_error = None
        return self._pipeline

    def synthesize(self, text: str, voice_id: str = "af_heart", speed: float = 1.0) -> TTSResult:
        """Synthesize text to speech using Kokoro."""
        try:
            pipeline = self._ensure_pipeline()
            voice = voice_id or "af_heart"

            # Kokoro generator yields (audio_array, sample_rate)
            generator = pipeline(text, voice=voice, speed=speed)
            audio_chunks = []
            sample_rate = 24000
            for chunk in generator:
                if isinstance(chunk, tuple):
                    audio_array = chunk[-1]
                    audio_chunks.append(audio_array)
                else:
                    audio_chunks.append(chunk)

            import numpy as np
            audio = np.concatenate(audio_chunks) if audio_chunks else np.array([])
            duration = len(audio) / sample_rate if sample_rate > 0 else 0.0

            # Save to temp file
            tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
            try:
                import soundfile as sf
                sf.write(tmp.name, audio, sample_rate)
                return TTSResult(
                    audio_path=tmp.name,
                    duration_seconds=duration,
                    sample_rate=sample_rate,
                    backend=self.backend_id,
                )
            except Exception:
                os.unlink(tmp.name)
                raise

        except Exception as exc:
            self._last_error = str(exc)
            logger.error(f"Kokoro TTS failed: {exc}")
            raise

    def health(self) -> bool:
        try:
            self._ensure_pipeline()
            return True
        except Exception as exc:
            self._last_error = str(exc)
            return False

    def available_voices(self) -> List[str]:
        return [
            "af_heart", "af_bella", "af_nicole", "af_aoede", "af_kore", "af_sarah", "af_nova", "af_sky",
            "am_adam", "am_michael", "am_echo", "am_onyx", "am_fable", "am_fenrir", "am_puck",
            "bf_emma", "bf_isabella", "bf_alice", "bf_lily",
            "bm_george", "bm_lewis", "bm_daniel", "bm_fable",
        ]

    def last_error(self) -> Optional[str]:
        return self._last_error


@SpeechRegistry.register("macos-say")
class MacOSTTSBackend(TTSBackend):
    """macOS built-in `say` command - instant, no dependencies."""

    backend_id = "macos-say"

    def __init__(self) -> None:
        self._last_error: Optional[str] = None

    def synthesize(self, text: str, voice_id: str = "", speed: float = 1.0) -> TTSResult:
        """Synthesize using macOS say command."""
        try:
            # Clean text for shell
            clean_text = text.replace('"', '\\"').replace("'", "\\'").replace("`", "\\`")
            voice = voice_id or "Samantha"  # Default high-quality voice

            # Generate to AIFF then convert to WAV
            tmp_aiff = tempfile.NamedTemporaryFile(suffix=".aiff", delete=False)
            tmp_wav = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)

            try:
                # say -v <voice> -r <rate> -o <output> "<text>"
                rate = int(200 * speed)  # words per minute
                subprocess.run(
                    ["say", "-v", voice, "-r", str(rate), "-o", tmp_aiff.name, "--", text],
                    check=True,
                    capture_output=True,
                )

                # Convert AIFF to WAV
                subprocess.run(
                    ["afconvert", "-f", "WAVE", "-d", "LEI16@22050", tmp_aiff.name, tmp_wav.name],
                    check=True,
                    capture_output=True,
                )

                # Get duration
                import soundfile as sf
                info = sf.info(tmp_wav.name)
                duration = info.duration

                os.unlink(tmp_aiff.name)
                return TTSResult(
                    audio_path=tmp_wav.name,
                    duration_seconds=duration,
                    sample_rate=info.samplerate,
                    backend=self.backend_id,
                )
            except Exception:
                for f in [tmp_aiff.name, tmp_wav.name]:
                    try:
                        os.unlink(f)
                    except OSError:
                        pass
                raise

        except Exception as exc:
            self._last_error = str(exc)
            logger.error(f"macOS say TTS failed: {exc}")
            raise

    def health(self) -> bool:
        return shutil.which("say") is not None

    def available_voices(self) -> List[str]:
        try:
            result = subprocess.run(["say", "-v", "?"], capture_output=True, text=True)
            voices = []
            for line in result.stdout.splitlines():
                parts = line.split()
                if parts:
                    voices.append(parts[0])
            return voices
        except Exception:
            return ["Samantha", "Alex", "Victoria", "Fred", "Susan"]

    def last_error(self) -> Optional[str]:
        return self._last_error


@SpeechRegistry.register("edge-tts")
class EdgeTTSBackend(TTSBackend):
    """Microsoft Edge Neural TTS - cloud-based, high quality."""

    backend_id = "edge-tts"

    def __init__(self) -> None:
        self._last_error: Optional[str] = None

    def synthesize(self, text: str, voice_id: str = "en-US-AriaNeural", speed: float = 1.0) -> TTSResult:
        """Synthesize using edge-tts."""
        try:
            import edge_tts
            import asyncio

            voice = voice_id or "en-US-AriaNeural"
            rate = f"+{int((speed - 1) * 100)}%" if speed != 1.0 else "+0%"

            tmp = tempfile.NamedTemporaryFile(suffix=".mp3", delete=False)
            try:
                async def _synthesize():
                    communicate = edge_tts.Communicate(text, voice, rate=rate)
                    await communicate.save(tmp.name)

                asyncio.run(_synthesize())

                import soundfile as sf
                info = sf.info(tmp.name)
                return TTSResult(
                    audio_path=tmp.name,
                    duration_seconds=info.duration,
                    sample_rate=info.samplerate,
                    backend=self.backend_id,
                )
            except Exception:
                try:
                    os.unlink(tmp.name)
                except OSError:
                    pass
                raise

        except Exception as exc:
            self._last_error = str(exc)
            logger.error(f"Edge TTS failed: {exc}")
            raise

    def health(self) -> bool:
        try:
            import edge_tts
            return True
        except ImportError:
            return False

    def available_voices(self) -> List[str]:
        return [
            "en-US-AriaNeural", "en-US-GuyNeural", "en-US-JennyNeural",
            "en-GB-SoniaNeural", "en-GB-RyanNeural", "en-AU-NatashaNeural",
            "en-CA-ClaraNeural", "en-IN-NeerjaNeural",
        ]

    def last_error(self) -> Optional[str]:
        return self._last_error


def get_tts_backend(backend_id: str) -> TTSBackend:
    """Get a TTS backend instance by ID."""
    if backend_id != "macos-say":
        raise ValueError("Offline speech requires macos-say")
    if SpeechRegistry.contains(backend_id):
        cls = SpeechRegistry.get(backend_id)
        return cls()
    # Fallback to macOS say
    return MacOSTTSBackend()


__all__ = [
    "TTSBackend",
    "KokoroTTSBackend",
    "MacOSTTSBackend",
    "EdgeTTSBackend",
    "get_tts_backend",
]