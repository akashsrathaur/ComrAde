"""Speech package for ComrAde - STT, TTS, and voice I/O."""

from __future__ import annotations

from comrade.speech.stt import FasterWhisperBackend
from comrade.speech.tts import (
    TTSBackend,
    KokoroTTSBackend,
    MacOSTTSBackend,
    EdgeTTSBackend,
    get_tts_backend,
)
from comrade.speech.voice_io import (
    record_until_silence,
    play_audio_file,
    play_wav,
    detect_wake_word_porcupine,
    detect_wake_word_whisper,
)

__all__ = [
    # STT
    "FasterWhisperBackend",
    # TTS
    "TTSBackend",
    "KokoroTTSBackend",
    "MacOSTTSBackend",
    "EdgeTTSBackend",
    "get_tts_backend",
    # Voice I/O
    "record_until_silence",
    "play_audio_file",
    "play_wav",
    "detect_wake_word_porcupine",
    "detect_wake_word_whisper",
]