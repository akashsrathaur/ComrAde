import unittest
from unittest.mock import Mock, patch
from comrade.runtime import Session
from comrade.core.config import ComradeConfig

class WakeTests(unittest.TestCase):
    def test_wake(self):
        session = Mock(config=ComradeConfig())
        session.voice.transcribe.side_effect = ["a comrade", "Hey Comrade, hello."]
        with patch("comrade.speech.record_until_silence", side_effect=[b"",b"a",b"b"]):
            Session.listen(session, True)
        self.assertEqual([c.args[0] for c in session.emit.call_args_list], ["wake_armed", "wake_detected"])
        session.turn.assert_called_once_with("hello",voice=True)

    def test_name_then_command(self):
        session = Mock(config=ComradeConfig())
        session.voice.transcribe.side_effect = ["Comrade!", "Good morning"]
        with patch("comrade.speech.record_until_silence",return_value=b"sample"):
            Session.listen(session, True)
        session.turn.assert_called_once_with("Good morning",voice=True)

    def test_long_quiet_period_keeps_one_stream(self):
        from comrade.speech.voice_io import record_until_silence
        import sounddevice, wave, io
        quiet = (bytes(2048), False)
        speech = (b'\x00\x08'*1024, False)
        with patch.object(sounddevice, 'RawInputStream') as device:
            stream = device.return_value.__enter__.return_value
            stream.read_available = 1024
            stream.read.side_effect = [quiet]*200 + [speech] + [quiet]*10
            data = record_until_silence(wait_for_speech=True, silence_seconds=.4,
                                       startup_silence_seconds=1, max_seconds=6)
            device.assert_called_once()
            with wave.open(io.BytesIO(data)) as audio:
                self.assertLess(audio.getnframes(),16000)

    def test_manual_listens_once(self):
        session=Mock(config=ComradeConfig(),history=[])
        session.voice.transcribe.return_value='Good morning'
        session.turn.return_value=True
        with patch('comrade.speech.record_until_silence',return_value=b'sample') as record:
            Session.listen(session, single=True)
            record.assert_called_once()
        session.turn.assert_called_once_with('Good morning',voice=True)
        session.emit.assert_not_called()

    def test_unanswered_wake_returns_after_five_seconds(self):
        session = Mock(config=ComradeConfig())
        session.voice.transcribe.return_value='Comrade.'
        with patch('comrade.speech.record_until_silence',side_effect=[b'wake',b'']) as record:
            Session.listen(session, True)
        self.assertEqual(record.call_args.kwargs['startup_silence_seconds'],5)
        session.turn.assert_not_called()

    def test_five_seconds_background_noise_is_not_a_followup(self):
        from comrade.speech.voice_io import record_until_silence
        import sounddevice, numpy as np
        rng=np.random.default_rng(1)
        with patch.object(sounddevice,'RawInputStream') as device:
            stream=device.return_value.__enter__.return_value
            stream.read_available = 1024
            stream.read.side_effect=lambda n:(rng.normal(0,700,n).astype('<i2').tobytes(),False)
            audio=record_until_silence(skip_silence=True,detect_voice=True,
                startup_silence_seconds=5,silence_threshold=160)
            self.assertEqual(audio,b'')
            self.assertEqual(stream.read.call_count,78)
