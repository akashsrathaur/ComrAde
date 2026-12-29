import unittest
from comrade.engine import read_stream

class StreamTests(unittest.TestCase):
    def test_preview(self):
        seen = []
        data = read_stream([b'{"message":{"content":"Hi"}}', b'{"message":{"content":"!"},"done":true}'],seen.append)
        self.assertEqual(seen, ["Hi","Hi!"])
        self.assertEqual(data["message"]["content"],"Hi!")

    def test_incomplete_tool(self):
        with self.assertRaises(RuntimeError):
            read_stream([b'{"message":{"tool_calls":[{}]}}'],self.fail)

    def test_tool_arguments_private(self):
        data = read_stream([b'{"message":{"tool_calls":[{"function":{"name":"test"}}]},"done":true}'],self.fail)
        self.assertEqual(len(data["message"]["tool_calls"]),1)
