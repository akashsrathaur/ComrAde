"""Local speech loop test. No microphone, speaker playback or user memory."""
from pathlib import Path
from unittest.mock import patch
from threading import Event
from comrade.offline import restrict_network
restrict_network()
from comrade.core.config import load_config
from comrade.runtime import Session
from comrade.control import Turn, current, interruptible
from comrade.speech.conversation import monitor_stop

cfg = load_config()
cfg.memory.enabled = False
cfg.agent.tools = "none"
session = Session(cfg, lambda kind, **kw: print(kw["content"]) if kind == "new_message" else None, lambda _: False)
def audio(text):
    p = Path(session.voice.synthesize(text))
    try:
        return p.read_bytes()
    finally:
        p.unlink(missing_ok=True)

clips = [audio("Hey Comrade, what is seventeen plus twenty five?"), audio("Add ten to that answer."), b""]
stop = audio("Stop.")
with patch("comrade.speech.record_until_silence",side_effect=clips), patch("comrade.speech.play_audio_file"):
    session.listen(wake=True)
assert len(session.history) == 4 and "52" in session.history[-1].content, session.history
started, released = Event(), Event()
def stop_clip(**kw):
    started.wait(2)
    return stop
token = current.set(Turn())
try:
    with patch("comrade.speech.conversation.record_until_silence",stop_clip):
        with monitor_stop(session) as stopped:
            with interruptible(released.set):
                started.set()
                assert released.wait(5)
        assert stopped.is_set()
        print("Local spoken Stop passed")
finally:
    current.reset(token)
    session.close()
