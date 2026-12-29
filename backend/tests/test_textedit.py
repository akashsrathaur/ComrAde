from contextlib import contextmanager
from unittest import TestCase
from unittest.mock import Mock, patch

from comrade.textedit import run
from comrade.control import current, Cancelled, Turn


class TextEditTests(TestCase):
    def setUp(self):
        self.session = Mock()
        self.session.engine.generate.return_value = {"content": "Short text."}
        self.session.confirm.return_value = True
        self.replace = Mock(return_value=True)
        self.snapshot = dict(selection="Make this text shorter.", pid=45, title="Untitled",
                             location=5, length=23)

        @contextmanager
        def fixture():
            yield self.snapshot, self.replace
        mock = patch("comrade.textedit.selection", fixture)
        mock.start()
        self.addCleanup(mock.stop)

    def test_read_only(self):
        for mode in ("ask", "guide"):
            self.assertEqual(run(self.session, mode, "Summarize"), "Short text.")
        self.session.confirm.assert_not_called()
        self.replace.assert_not_called()

    def test_approval(self):
        self.assertIn("verified", run(self.session, "act", "Shorten"))
        preview = self.session.confirm.call_args.args[0]
        for text in ("Untitled", self.snapshot["selection"], "Short text."):
            self.assertIn(text, preview)
        self.replace.assert_called_once_with("Short text.")

    def test_denial(self):
        self.session.confirm.return_value = False
        self.assertIn("No edit", run(self.session, "act", "Shorten"))
        self.replace.assert_not_called()

    def test_cancel_after_approval(self):
        turn = Turn()
        token = current.set(turn)
        self.addCleanup(current.reset, token)
        self.session.confirm.side_effect = lambda _: turn.cancel() or True
        with self.assertRaises(Cancelled):
            run(self.session, "act", "Shorten")
        self.replace.assert_not_called()

    def test_changed_selection(self):
        self.replace.side_effect = ValueError("Selection changed")
        with self.assertRaisesRegex(ValueError, "changed"):
            run(self.session, "act", "Shorten")
        self.replace.assert_called_once()

    def test_unverified_never_retries(self):
        self.replace.return_value = False
        self.assertIn("unverified", run(self.session, "act", "Shorten"))
        self.replace.assert_called_once()

    def test_no_tools_or_partial_writes(self):
        for result in ({"content": ""}, {"content": "partial", "truncated": True},
                       {"content": "edit", "tool_calls": [{}]}):
            self.session.engine.generate.return_value = result
            with self.assertRaises(ValueError):
                run(self.session, "act", "Shorten")
        self.replace.assert_not_called()
