import json
import queue
import threading
import unittest
from unittest.mock import patch
from comrade.core.config import ComradeConfig
from comrade.runtime import run_server
from test_runtime import FakeEngine


class Channel:
    def __init__(self):
        self.requests = queue.Queue()
        self.responses = queue.Queue()

    def __iter__(self):
        return iter(self.requests.get, None)

    def send(self, kind, **args):
        self.requests.put(json.dumps(dict(type=kind, **args)))

    def write(self, data):
        if data.strip():
            self.responses.put(json.loads(data))

    def flush(self):
        pass

    def expect(self, kind):
        result = self.responses.get(timeout=3)
        if result["type"] != kind:
            raise AssertionError(result)
        return result


class ControlTests(unittest.TestCase):
    def start(self, engine):
        io = Channel()
        cfg = ComradeConfig()
        cfg.memory.enabled = False
        thread = threading.Thread(target=run_server, args=(io, io),
                                  kwargs=dict(config=cfg, engine=engine), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 3)
        self.addCleanup(io.requests.put, None)
        io.expect("ready")
        return io

    def test_cancel_approval_and_discard_followup(self):
        engine = FakeEngine([{"tool_calls": [{"function": {"name": "file_write",
            "arguments": {"path": "sample", "content": "test"}}}]}, {"content": "new"}])
        io = self.start(engine)
        with patch("comrade.tools.file_ops.FileWriteTool.execute") as write:
            io.send("message", content="write")
            io.expect("state_changed")
            action = io.expect("confirmation")
            io.send("message", content="queued")
            io.send("confirmation_response", id="wrong", approved=True)
            io.send("cancel")
            io.send("confirmation_response", id=action["id"], approved=True)
            io.expect("approval_closed")
            self.assertEqual(action["turn_id"], io.expect("cancelled")["turn_id"])
            io.expect("state_changed")
            io.send("message", content="another")
            io.expect("state_changed")
            self.assertEqual(io.expect("new_message")["content"], "new")
            self.assertEqual(engine.messages[-1][-1].content, "another")
            write.assert_not_called()

    def test_interrupt_blocked_generation(self):
        from comrade.control import interruptible
        started, released = threading.Event(), threading.Event()
        class Slow:
            def generate(self, *args, **kwargs):
                with interruptible(released.set):
                    started.set()
                    released.wait(4)
                return {"content": "late"}
        io = self.start(Slow())
        io.send("message", content="slow")
        io.expect("state_changed")
        self.assertTrue(started.wait(2))
        io.send("cancel")
        self.assertTrue(released.wait(1))
        io.expect("cancelled")
        self.assertEqual(io.expect("state_changed")["state"], "SLEEPING")

    def test_cancel_playback(self):
        from comrade.control import Turn, current
        from comrade.speech.voice_io import play_audio_file
        from comrade.control import Cancelled
        turn = Turn()
        token = current.set(turn)
        self.addCleanup(current.reset, token)
        with patch("soundfile.read", return_value=([], 16000)), patch("sounddevice.play"), \
             patch("sounddevice.stop") as stop, patch("sounddevice.wait", side_effect=turn.cancel):
            with self.assertRaises(Cancelled):
                play_audio_file("sample.wav")
            stop.assert_called()

    def test_cancel_listening(self):
        from comrade.control import Turn, current, Cancelled
        from comrade.speech.voice_io import record_until_silence
        turn = Turn()
        token = current.set(turn)
        self.addCleanup(current.reset, token)
        with patch("sounddevice.RawInputStream") as mic:
            def read(size):
                turn.cancel()
                return bytes(size * 2), False
            stream = mic.return_value.__enter__.return_value
            stream.read_available = 1024
            stream.read.side_effect = read
            with self.assertRaises(Cancelled):
                record_until_silence()
            stream.read.assert_called_once()
