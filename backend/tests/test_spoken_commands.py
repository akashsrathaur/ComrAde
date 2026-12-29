import unittest
from unittest.mock import patch
from comrade.speech.commands import after_wake, launch, target

class Commands(unittest.TestCase):
    def test_wake(self):
        for phrase in ["Hey, Comrade.", "Com-rade", "Hi Comrad", "Comrade"]:
            self.assertEqual(after_wake(phrase, "comrade"), "")
        for phrase in ["a comrade", "comradeship", "open notes", "no comrade"]:
            self.assertIsNone(after_wake(phrase, "comrade"))
        self.assertIsNone(after_wake("Comrade","jarvis"))
        self.assertEqual(after_wake("Hey Jarvis, hello!", "jarvis"), "hello")

    def test_open(self):
        for phrase in ["Comrade, launch Calculator", "Comrade, start Calculator",
                       "Comrade, please open calculator", "Hey Comrade, open Calculator."]:
            self.assertEqual(target(after_wake(phrase,'comrade')).lower(), 'calculator')
        self.assertEqual(target("Open Safari"),"safari")
        self.assertEqual(target("Can you open WhatsApp please?"),"whatsapp")
        self.assertIsNone(target("don't open Notes"))

    @patch('subprocess.run')
    def test_only_apps(self, run):
        for phrase in ["open https://example.com", "open ../../Notes", "open Notes; say yes"]:
            self.assertIsNone(launch(target(phrase)))
        run.assert_not_called()

    def test_english_voice(self):
        from comrade.cli.voice_chat import VoiceSession
        from comrade.core.config import ComradeConfig
        voice = VoiceSession(ComradeConfig())
        with patch.object(voice, '_get_stt') as backend:
            voice.transcribe(b'audio')
            backend.return_value.transcribe.assert_called_once_with(b'audio',language='en')
