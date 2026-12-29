"""Microphone recording with silence detection and audio playback helpers."""

from __future__ import annotations

import io
import time
from contextlib import ExitStack
from comrade.control import check, interruptible
import wave
from pathlib import Path
from typing import Optional

_SAMPLE_RATE = 16000
_CHANNELS = 1
_CHUNK = 1024
_SILENCE_THRESHOLD = 500  # RMS below this = silence
_SILENCE_SECONDS = 1.5  # seconds of silence before auto-stop
_STARTUP_SILENCE_SECONDS = 5.0  # give up early if speech never begins
_MAX_RECORD_SECONDS = 30  # safety ceiling


def _rms(data: bytes) -> float:
    """Compute RMS amplitude of 16-bit PCM bytes."""
    import struct
    n = len(data) // 2
    if n == 0:
        return 0.0
    shorts = struct.unpack(f"{n}h", data[: n * 2])
    return (sum(s * s for s in shorts) / n) ** 0.5


def record_until_silence(
    *,
    sample_rate: int = _SAMPLE_RATE,
    silence_threshold: int = _SILENCE_THRESHOLD,
    silence_seconds: float = _SILENCE_SECONDS,
    startup_silence_seconds: float = _STARTUP_SILENCE_SECONDS,
    max_seconds: float = _MAX_RECORD_SECONDS,
    skip_silence: bool = False,
    finished=None,
    wait_for_speech: bool = False,
    detect_voice: bool = False,
) -> bytes:
    """Record from the default microphone until silence is detected.

    Returns raw WAV bytes (16-bit mono).
    Raises RuntimeError if sounddevice is not installed.
    """
    try:
        import sounddevice as sd
    except ImportError:
        raise RuntimeError(
            "sounddevice is required for voice input. Install with: pip install sounddevice"
        )

    chunks_per_second = sample_rate / _CHUNK
    silence_chunks = int(silence_seconds * chunks_per_second)
    startup_silence_chunks = max(1, int(startup_silence_seconds * chunks_per_second))
    max_chunks = int(max_seconds * chunks_per_second)

    if detect_voice:
        import numpy as np
        from faster_whisper.vad import get_vad_model
        vad = get_vad_model()

    frames: list[bytes] = []
    silence_count = 0
    has_speech = False

    def open_input():
        return sd.RawInputStream(samplerate=sample_rate, channels=_CHANNELS,
                                 dtype="int16", blocksize=_CHUNK)

    with ExitStack() as stack:
        stream = stack.enter_context(open_input())
        retries = 0
        # Keep one device stream open while idle. Retain only the onset of speech.
        while len(frames) < max_chunks:
            check()
            if finished is not None and finished.is_set():
                return b""
            # A blocking PortAudio read can wait forever after a route change.
            # Only read frames already in the ring buffer. Stay cancellable
            # even when the output device causes the mic to stop delivering.
            deadline = time.monotonic() + 1.25
            while stream.read_available < _CHUNK:
                check()
                if finished is not None and finished.is_set():
                    return b""
                if time.monotonic() >= deadline:
                    if finished is not None:
                        return b""
                    if retries:
                        raise RuntimeError("Microphone stalled. Check your audio input and enable voice wake again.")
                    stack.close()
                    stream = stack.enter_context(open_input())
                    retries += 1
                    deadline = time.monotonic() + 1.25
                time.sleep(.015)
            retries = 0
            raw, _ = stream.read(_CHUNK)
            data = bytes(raw)
            frames.append(data)

            amplitude = _rms(data)
            voiced = amplitude > silence_threshold
            if detect_voice and voiced:
                # Evaluate a short context, keeping raw audio only in memory.
                samples = np.frombuffer(b''.join(frames[-10:]), dtype='<i2').astype('float32') / 32768
                scores = vad(samples).reshape(-1)
                voiced = (scores[-6:] > (0.35 if has_speech else 0.60)).sum() >= 2
            if voiced:
                if not has_speech and skip_silence:
                    frames = frames[-10:]
                has_speech = True
                silence_count = 0
            elif not has_speech and wait_for_speech:
                frames = frames[-8:]
            elif not has_speech and len(frames) >= startup_silence_chunks:
                break
            elif has_speech:
                silence_count += 1
                if silence_count >= silence_chunks:
                    break

    check()
    if skip_silence and not has_speech:
        return b""
    return _frames_to_wav(frames, sample_rate)


def _frames_to_wav(frames: list[bytes], sample_rate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(_CHANNELS)
        wf.setsampwidth(2)  # 16-bit
        wf.setframerate(sample_rate)
        wf.writeframes(b"".join(frames))
    return buf.getvalue()


def play_audio_file(path: str | Path) -> None:
    """Decode and play an audio file using its own sample rate."""
    try:
        import sounddevice as sd
        import soundfile as sf
    except ImportError:
        raise RuntimeError(
            "sounddevice and soundfile are required for audio playback. "
            "Install with: pip install sounddevice soundfile"
        )

    data, sample_rate = sf.read(str(path), dtype="float32")
    try:
        check()
        sd.play(data, sample_rate)
        with interruptible(sd.stop):
            sd.wait()
    finally:
        sd.stop()


def play_wav(audio: bytes, sample_rate: int = 24000) -> None:
    """Play raw WAV bytes through the default output device."""
    try:
        import numpy as np
        import sounddevice as sd
        import soundfile as sf
    except ImportError:
        raise RuntimeError(
            "sounddevice, numpy, and soundfile are required for voice output. "
            "Install with: pip install sounddevice numpy soundfile"
        )

    buf = io.BytesIO(audio)
    try:
        data, sr = sf.read(buf, dtype="float32")
    except Exception:
        # Fall back: treat as raw PCM
        import struct
        n = len(audio) // 2
        data = (
            np.array(struct.unpack(f"{n}h", audio[: n * 2]), dtype="float32") / 32768.0
        )
        sr = sample_rate

    sd.play(data, sr)
    sd.wait()


def detect_wake_word_porcupine(
    access_key: str,
    keyword_paths: list[str] = None,
    sensitivities: list[float] = None,
) -> bool:
    """Detect wake word using Porcupine (Picovoice). Returns True when detected."""
    try:
        import pvporcupine
        import sounddevice as sd
        import struct
    except ImportError:
        raise RuntimeError(
            "pvporcupine and sounddevice required. Install with: pip install pvporcupine sounddevice"
        )

    if keyword_paths is None:
        # Use built-in "Hey Siri" or similar - user should provide custom keyword
        raise ValueError("keyword_paths required for Porcupine wake word detection")

    porcupine = pvporcupine.create(
        access_key=access_key,
        keyword_paths=keyword_paths,
        sensitivities=sensitivities or [0.5] * len(keyword_paths),
    )

    try:
        with sd.RawInputStream(
            samplerate=porcupine.sample_rate,
            channels=1,
            dtype="int16",
            blocksize=porcupine.frame_length,
        ) as stream:
            while True:
                raw, _ = stream.read(porcupine.frame_length)
                pcm = struct.unpack_from("h" * porcupine.frame_length, raw)
                result = porcupine.process(pcm)
                if result >= 0:
                    return True
    finally:
        porcupine.delete()

    return False


def detect_wake_word_whisper(
    stt_backend,
    wake_word: str = "comrade",
    sample_rate: int = 16000,
    timeout: float = 3.0,
) -> bool:
    """Detect wake word using Whisper STT (simpler, no extra deps)."""
    try:
        audio = record_until_silence(
            sample_rate=sample_rate,
            silence_seconds=1.0,
            startup_silence_seconds=timeout,
            max_seconds=timeout,
        )
        result = stt_backend.transcribe(audio, format="wav")
        return wake_word.lower() in result.text.lower()
    except Exception:
        return False


__all__ = [
    "record_until_silence",
    "play_audio_file",
    "play_wav",
    "detect_wake_word_porcupine",
    "detect_wake_word_whisper",
]