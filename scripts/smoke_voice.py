"""Exercise actual local speech synthesis and recognition without a microphone."""
from pathlib import Path
from comrade.offline import restrict_network
restrict_network()
from comrade.cli.voice_chat import VoiceSession
from comrade.core.config import ComradeConfig

voice = VoiceSession(ComradeConfig())
path = Path(voice.synthesize("The blue notebook is on the table."))
try:
    text = voice.transcribe(path.read_bytes())
    print(text)
    if "blue" not in text.lower() or "table" not in text.lower():
        raise RuntimeError("Speech round trip failed")
finally:
    path.unlink(missing_ok=True)
