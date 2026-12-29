import threading
import unittest
from unittest.mock import patch, Mock
from comrade.control import Turn, current, interruptible
from comrade.speech.conversation import is_stop, monitor_stop
from comrade.runtime import Session
from comrade.core.config import ComradeConfig
from comrade.core.types import Message, Role


class ConversationTests(unittest.TestCase):
    def test_controls(self):
        self.assertTrue(is_stop("Hey Comrade, stop!", "comrade"))
        for phrase in ["Don't stop", "Stop and delete everything", "Approve", "Please explain stop"]:
            self.assertFalse(is_stop(phrase, "comrade"))

    def test_interrupt_then_listen(self):
        session = Mock(config=ComradeConfig())
        session.voice.transcribe.return_value = "Stop."
        parent = Turn()
        token = current.set(parent)
        self.addCleanup(current.reset, token)
        ready, released = threading.Event(), threading.Event()
        def audio(**kw):
            ready.wait(2)
            return b"sample"
        with patch("comrade.speech.conversation.record_until_silence", audio):
            with monitor_stop(session) as stopped:
                with interruptible(released.set):
                    ready.set()
                    self.assertTrue(released.wait(2))
            self.assertTrue(stopped.is_set())
            self.assertFalse(parent.stopped.is_set())
            session.emit.assert_called_once_with("voice_interrupted")

    def test_followup_and_echo(self):
        session = Mock(config=ComradeConfig())
        session.turn.return_value = True
        session.history = [Message(Role.ASSISTANT, "The answer is forty two.")]
        session.voice.transcribe.side_effect = ["First", "And tomorrow?", "The answer is forty two!"]
        with patch("comrade.speech.record_until_silence",return_value=b"audio"):
            Session.listen(session)
        self.assertEqual([c.args[0] for c in session.turn.call_args_list], ["First","And tomorrow?"])

    def test_idle(self):
        session = Mock(config=ComradeConfig())
        with patch("comrade.speech.record_until_silence", return_value=b""):
            Session.listen(session)
        session.turn.assert_not_called()

    def test_stalled_stop_monitor_does_not_hold_next_turn(self):
        from time import monotonic
        session = Mock(config=ComradeConfig())
        token=current.set(Turn())
        self.addCleanup(current.reset,token)
        started,release=threading.Event(),threading.Event()
        def stall(**kwargs):
            started.set()
            release.wait(2)
            return b'late'
        try:
            with patch("comrade.speech.conversation.record_until_silence", stall):
                with monitor_stop(session):
                    self.assertTrue(started.wait(1))
                    end=monotonic()
                self.assertLess(monotonic()-end,.6)
        finally:
            release.set()
        session.voice.transcribe.assert_not_called()

    def test_stop_during_mic_stall(self):
        from comrade.speech.voice_io import record_until_silence
        done=threading.Event()
        with patch('sounddevice.RawInputStream') as mic, patch('time.sleep',side_effect=lambda _:done.set()):
            stream=mic.return_value.__enter__.return_value
            stream.read_available=0
            self.assertEqual(record_until_silence(finished=done), b'')
            stream.read.assert_not_called()

    def test_mic_reconnects_once(self):
        from comrade.speech.voice_io import record_until_silence
        with patch('sounddevice.RawInputStream',side_effect=[MockStream(),MockStream()]) as mic, \
             patch('time.monotonic',side_effect=[0,2,2,4]),patch('time.sleep'):
            with self.assertRaisesRegex(RuntimeError,'Microphone stalled'):
                record_until_silence()
            self.assertEqual(mic.call_count,2)


class MockStream:
    read_available=0
    def __enter__(self):
        return self
    def __exit__(self,*args):
        pass
