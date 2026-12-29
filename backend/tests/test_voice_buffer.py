import unittest
from unittest.mock import patch, Mock
import numpy as np
from comrade.speech.natural import NaturalVoice
from comrade.control import current, Turn, Cancelled

class BufferedVoice(unittest.TestCase):
    def setUp(self):
        self.voice = NaturalVoice.__new__(NaturalVoice)
        self.voice.engine = Mock()
        async def chunks(*args, **kwargs):
            for i in (1,2,3):
                yield np.full(2400, i, dtype='float32'), 24000
        self.voice.engine.create_stream = chunks

    @patch("sounddevice.OutputStream")
    def test_one_output_in_order(self, device):
        self.voice.speak("Hello there.")
        device.assert_called_once_with(samplerate=24000, channels=1, dtype="float32", latency="high")
        calls=device.return_value.__enter__.return_value.write.call_args_list
        self.assertEqual([c.args[0][0] for c in calls], [1,2,3])

    @patch("sounddevice.OutputStream")
    def test_cancel(self, device):
        turn=Turn()
        token=current.set(turn)
        self.addCleanup(current.reset,token)
        stream=device.return_value.__enter__.return_value
        stream.write.side_effect=lambda data:turn.cancel()
        with self.assertRaises(Cancelled):
            self.voice.speak("Stop here.")
        stream.abort.assert_called_once()
        stream.write.assert_called_once()

    @patch("sounddevice.OutputStream")
    def test_repeated_action_reuses_audio_and_reports_playback(self,device):
        async def chunks(*args,**kwargs):
            yield np.zeros(100,dtype='float32'),24000
        self.voice.engine.create_stream=Mock(side_effect=chunks)
        self.voice._acknowledgements={}
        started=Mock()
        for _ in range(3):
            self.voice.speak("Opening Calculator.",on_start=started)
        self.assertEqual(started.call_count,3)
        self.voice.engine.create_stream.assert_called_once()
        self.assertEqual(device.return_value.__enter__.return_value.write.call_count,3)
