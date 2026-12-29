"""Offline regression tests — no real model, device, account, or external actions."""
import io
import json
import tempfile
import threading
import unittest
from pathlib import Path

from comrade.agents.base import ToolUsingAgent
from comrade.core.config import ComradeConfig
from comrade.core.types import ToolCall, Role
from comrade.memory.service import MemoryService
from comrade.memory.store import LocalFactStore
from comrade.runtime import run_server
from comrade.tools.base import BaseTool, ToolSpec, ToolResult


class FakeEngine:
    def __init__(self, replies=None):
        self.messages = []
        self.replies = iter(replies or [{"content": "first reply"}, {"content": "second reply"}])

    def generate(self, messages, **kwargs):
        self.messages.append(list(messages))
        return next(self.replies)


class WriteTool(BaseTool):
    spec = ToolSpec("file_write", "test", {"type": "object"}, requires_confirmation=True)
    def __init__(self):
        self.calls = []
    def execute(self, **args):
        self.calls.append(args)
        return ToolResult("file_write", "done")


class RuntimeTests(unittest.TestCase):
    def test_missing_confirmation_denies_action(self):
        tool = WriteTool()
        agent = ToolUsingAgent(FakeEngine(), "fake", tools=[tool])
        result = agent._execute_tool(ToolCall(name=tool.spec.name, arguments='{"value": 1}'))
        self.assertFalse(result.success)
        self.assertEqual(tool.calls, [])

    def test_approved_tool_loop_and_dict_arguments(self):
        tool = WriteTool()
        engine = FakeEngine([{"content": "", "tool_calls": [{"id": "test", "function": {"name": tool.spec.name, "arguments": {"value": 7}}}]}, {"content": "complete"}])
        agent = ToolUsingAgent(engine, "fake", tools=[tool], confirm_callback=lambda _: True)
        result = agent.run("write")
        self.assertTrue(result.success)
        self.assertEqual(tool.calls, [{"value": 7}])
        self.assertEqual(engine.messages[-1][-1].role, Role.TOOL)

    def test_limit_reports_incomplete(self):
        tool = WriteTool()
        engine = FakeEngine([{"content": "", "tool_calls": [{"function": {"name": tool.spec.name, "arguments": "{}"}}]}])
        agent = ToolUsingAgent(engine, "fake", tools=[tool], max_turns=1)
        self.assertFalse(agent.run("write").success)

    def test_protocol_two_turns_and_clear(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ComradeConfig()
            cfg.intelligence.default_model = "fake"
            cfg.memory.enabled = False
            cfg.memory.facts_path = str(Path(tmp)/"facts.jsonl")
            source = io.StringIO('\n'.join(json.dumps(x) for x in [
                {"type": "message", "content": "my first question"},
                {"type": "message", "content": "follow up"},
                {"type": "clear_chat"},
                {"type": "clear_memory", "confirmed": False},
            ]))
            target = io.StringIO()
            engine = FakeEngine()
            run_server(source, target, config=cfg, engine=engine)
            events = [json.loads(line) for line in target.getvalue().splitlines()]
            self.assertEqual([e["content"] for e in events if e["type"] == "new_message"], ["first reply", "second reply"])
            self.assertTrue(any(m.content == "my first question" for m in engine.messages[1]))
            self.assertTrue(any(e["type"] == "chat_cleared" for e in events))
            self.assertTrue(any(e["type"] == "error" for e in events))

    def test_memory_clear_discards_inflight_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = LocalFactStore(Path(tmp)/"facts.jsonl")
            started, release = threading.Event(), threading.Event()
            class Extractor:
                def extract(self, *_):
                    started.set()
                    release.wait(2)
                    return ["a durable fact"]
            service = MemoryService(store, Extractor())
            service.start()
            try:
                self.assertTrue(service.submit("sample"))
                self.assertTrue(started.wait(2))
                service.clear_facts()
                release.set()
                service._queue.join()
                self.assertEqual(store.count(), 0)
            finally:
                release.set()
                service.stop()

    def test_schedule_claims_once_and_persists(self):
        from datetime import datetime, timedelta
        from comrade.scheduler import Scheduler
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"schedule.db"
            schedule = Scheduler(path)
            due = datetime.now() + timedelta(minutes=5)
            jid = schedule.add("reminder", due.isoformat())
            self.assertEqual(Scheduler(path).list()[0][0], jid)
            self.assertEqual(schedule.claim_due(due.timestamp())[0][0], jid)
            self.assertEqual(schedule.claim_due(due.timestamp()), [])

    def test_protocol_confirmation_is_bound_to_id(self):
        import os
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"COMRADE_WORKSPACE": tmp}):
            cfg = ComradeConfig()
            cfg.memory.enabled = False
            cfg.intelligence.default_model = "fake"
            target = io.StringIO()
            engine = FakeEngine([{"content":"", "tool_calls":[{"function":{"name":"file_write","arguments":{"path":"denied.txt","content":"test"}}}]}, {"content":"Denied"}])
            # Use a finite iterator for top-level requests, with readline reserved for approval.
            class Input:
                def __iter__(self): return iter(['{"type":"message","content":"write"}'])
                def readline(self): return json.dumps({"type":"confirmation_response","id":"wrong","approved":True})
            run_server(Input(), target, config=cfg, engine=engine)
            self.assertFalse((Path(tmp)/"denied.txt").exists())
            self.assertTrue(any(json.loads(x)["type"] == "confirmation" for x in target.getvalue().splitlines()))

    def test_memory_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"facts.jsonl"
            first = LocalFactStore(path)
            first.add("User prefers dark mode", source="test", trust="trusted")
            self.assertEqual(LocalFactStore(path).list()[0].text, "User prefers dark mode")

if __name__ == "__main__":
    unittest.main()

class ArithmeticTests(unittest.TestCase):
    def test_voice_followup(self):
        from comrade.runtime import integer_answer
        first = integer_answer("what is 17 plus 25")
        self.assertEqual(first, 42)
        self.assertEqual(integer_answer("Add 10 to that answer.", first), 52)
        self.assertEqual(integer_answer("subtract 9 from it", 0), -9)
        self.assertEqual(integer_answer("Calculate -3 times 4"), -12)
        self.assertEqual(integer_answer("9-2"), 7)

    def test_unsupported_requests(self):
        from comrade.runtime import integer_answer
        for text in ("add 1 to it", "email me 5+2", "1+2*3", "3 plus 2 dollars"):
            self.assertIsNone(integer_answer(text))
