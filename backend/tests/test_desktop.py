import unittest
from comrade.desktop import intent

class DesktopTests(unittest.TestCase):
    def test_dictation(self):
        for phrase in ['Write Hello there in the opened ChatGPT text box',
                       'Type Hello there','Comrade, please write in this text box: Hello there',
                       'Type in the WhatsApp message box Hello there']:
            self.assertEqual(intent(phrase),('type','Hello there'))
    def test_click(self):
        self.assertEqual(intent('Click this button on screen.'),('click',''))
        self.assertEqual(intent('Click on the New Chat button.'),('click','New Chat'))
    def test_other(self):
        for phrase in ['Write a poem','Open ChatGPT','Email Alex saying press OK','What button should I click?']:
            self.assertIsNone(intent(phrase))

    def test_voice_routes_before_model(self):
        from unittest.mock import Mock, patch
        from comrade.runtime import Session
        session=Mock(history=[],whatsapp_target=None)
        session.confirm.return_value=False
        with patch('comrade.communications.native',return_value=[dict(name='Alex',values=['9876543210'])]) as bridge:
            Session.turn(session,"Comrade, send a WhatsApp message to Alex.",voice=True)
            session.confirm.assert_not_called()
            Session.turn(session,"Say see you soon.",voice=True)
            self.assertIn("see you soon.",session.confirm.call_args.args[0])
            bridge.assert_called_once_with('find',name='Alex',field='phone')
        with patch('comrade.desktop.perform',return_value="Cancelled.") as action:
            Session.turn(session,'Write Hello in this chat box',voice=True)
            action.assert_called_once_with(session,('type','Hello'))
            Session.turn(session,'Click this button',voice=True)
            action.assert_called_with(session,('click',''))
        session.agent.run.assert_not_called()

    def test_denial_never_writes_approval(self):
        from unittest.mock import MagicMock, patch
        from comrade.desktop import perform
        proc=MagicMock()
        session=MagicMock()
        session.confirm.return_value=False
        with patch('comrade.desktop.subprocess.Popen') as popen, patch('comrade.desktop.read',return_value={'preview':'Sample button'}):
            popen.return_value.__enter__.return_value=proc
            self.assertEqual(perform(session,('click','Sample')),'Cancelled.')
            self.assertNotIn('approve',str(proc.stdin.write.call_args_list))
