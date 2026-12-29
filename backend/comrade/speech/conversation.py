"""Local-only voice controls. Background transcripts can only stop a turn."""
import re
from contextlib import contextmanager
from threading import Event, Thread

from comrade.control import current, check, Turn, interruptible
from comrade.speech.voice_io import record_until_silence


def is_stop(text, word):
    return bool(re.fullmatch(
        rf"(?:(?:hey\s+)?{re.escape(word)}[, ]+)?(?:stop|cancel|stop talking|stop listening)[.!?]*",
        text.strip(), re.I))


@contextmanager
def monitor_stop(session):
    parent = current.get()
    interrupted = Event()
    if parent is None:
        yield interrupted
        return
    turn = Turn()
    turn.id = parent.id
    turn.actions = parent.actions
    done = Event()

    def watch():
        try:
            while not done.is_set() and not turn.stopped.is_set():
                audio = record_until_silence(max_seconds=2.5, startup_silence_seconds=1,
                    silence_seconds=.25, skip_silence=True, finished=done,
                    wait_for_speech=True, detect_voice=True)
                if not audio or done.is_set():
                    continue
                text = session.voice.transcribe(audio)
                if not done.is_set() and is_stop(text, session.config.speech.wake_word):
                    interrupted.set()
                    turn.cancel()
                    return
        except Exception:
            if not done.is_set():
                session.emit("notice", message="Voice Stop unavailable. Use Shift-Command-period.")

    listener = Thread(target=watch, name="voice-stop", daemon=True)
    with interruptible(turn.cancel):
        token = current.set(turn)
        try:
            listener.start()
            try:
                yield interrupted
                check()
            except Exception:
                if not interrupted.is_set():
                    raise
        finally:
            done.set()
            current.reset(token)
            if listener.ident:
                # A late stop transcript is discarded by the done guard above.
                listener.join(timeout=.15)
    if interrupted.is_set():
        session.emit("voice_interrupted")
        if turn.actions:
            session.emit("notice", message="Stopped. Check actions already started: " + ", ".join(turn.actions))
