"""Offline neural voice for spoken replies."""
import re
import tempfile
from pathlib import Path
from comrade.control import check, interruptible
from comrade.offline import ASSETS
from comrade.core.types import TTSResult


def spoken_text(text):
    text = re.sub(r"```.*?```", "The code is in the chat.", text, flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\(https?://[^)]+\)", r"\1", text)
    text = re.sub(r"https?://\S+", "the link in chat", text)
    text = re.sub(r"(?m)^\s*(?:#{1,6}|[-*•])\s+", "", text)
    text = text.replace("**", "").replace("`", "").replace("ComrAde", "Comrade")
    return re.sub(r"\n+", " ", text).strip()


class NaturalVoice:
    def __init__(self):
        from kokoro_onnx import Kokoro
        folder = ASSETS / "voices"
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        session = ort.InferenceSession(str(folder / "kokoro.onnx"), sess_options=opts,
                                       providers=["CPUExecutionProvider"])
        self._acknowledgements = {}
        self.engine = Kokoro.from_session(session, str(folder / "voices.bin"))

    def synthesize(self, text, voice_id="af_heart", speed=1.0):
        import soundfile as sf
        check()
        text = spoken_text(text)
        samples, rate = self.engine.create(text, voice=voice_id, lang="en-us",
            speed=speed * .98, sentence_pause=.23, clause_pause=.09)
        check()
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as out:
            path = Path(out.name)
        try:
            sf.write(path, samples, rate)
            return TTSResult(str(path), len(samples)/rate, rate, "kokoro-onnx")
        except Exception:
            path.unlink(missing_ok=True)
            raise


    def speak(self, text, voice_id="af_heart", speed=1.0, on_start=None):
        """Render ahead of one buffered output stream, keeping audio off disk."""
        import asyncio
        import sounddevice as sd
        from contextlib import ExitStack, aclosing

        async def play():
            phrase = spoken_text(text)
            key = (phrase, voice_id, speed)
            cache = getattr(self, "_acknowledgements", {})
            async def render():
                if key in cache:
                    yield cache[key]
                    return
                audio = self.engine.create_stream(phrase, voice=voice_id,
                    lang="en-us", speed=speed * .98, sentence_pause=.23,
                    clause_pause=.09, max_phoneme_length=140)
                count = 0
                async with aclosing(audio):
                    async for chunk in audio:
                        count += 1
                        yield chunk
                if count == 1 and len(phrase) < 64 and phrase.startswith("Opening "):
                    if len(cache) >= 12:
                        cache.pop(next(iter(cache)))
                    cache[key] = chunk
            chunks = render()
            with ExitStack() as stack:
                output = None
                async with aclosing(chunks):
                    async for samples, rate in chunks:
                        check()
                        if output is None:
                            output = stack.enter_context(sd.OutputStream(samplerate=rate,
                                channels=1, dtype="float32", latency="high"))
                            stack.enter_context(interruptible(output.abort))
                            if on_start:
                                on_start()
                        # Leave the event loop free to prepare the next sentence.
                        try:
                            await asyncio.wait_for(
                                asyncio.to_thread(output.write, samples.astype("float32", copy=False)),
                                timeout=len(samples)/rate + 2.0)
                        except asyncio.TimeoutError:
                            output.abort()
                            raise TimeoutError("Audio output stalled. Check the selected speaker.")
                        check()

        check()
        asyncio.run(play())
