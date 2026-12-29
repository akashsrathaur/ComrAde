import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from comrade.agents.base import ToolUsingAgent
from comrade.core.config import ComradeConfig, load_config
from comrade.core.types import ToolCall
from comrade.engine import OllamaEngine, MLXEngine, LlamaCppEngine
from comrade.offline import local_request, whisper_path
from comrade.speech import get_tts_backend
from comrade.tools import create_tools_from_config
from comrade.tools.advanced import build_advanced_tools, GmailSendTool


class OfflineTests(unittest.TestCase):
    def test_hosts(self):
        for cls in (OllamaEngine, MLXEngine, LlamaCppEngine):
            self.assertEqual(cls("http://localhost:8080").host, "http://127.0.0.1:8080")
            for url in ("http://localhost:80@other", "https://example.org", "http://127.0.0.1:80/path",
                        "http://localhost.evil:80", "http://[::1]:99999"):
                with self.assertRaises(ValueError):
                    cls(url)

    def test_no_redirect_or_proxy(self):
        with patch("requests.Session.request", autospec=True, return_value=Mock(status_code=307)) as call:
            with self.assertRaises(ValueError):
                local_request("GET", "http://127.0.0.1:8080")
            self.assertFalse(call.call_args.args[0].trust_env)
            self.assertFalse(call.call_args.kwargs["allow_redirects"])

    def test_missing_or_remote_model(self):
        with patch("comrade.engine.local_request") as request:
            response = request.return_value
            response.status_code = 200
            response.json.return_value = {"models": [
                {"name": "remote:latest", "remote_host": "example.org"},
                {"name": "qwen:cloud"}, {"name": "local:latest"}]}
            engine = OllamaEngine()
            engine.require_model("local")
            for name in ("remote", "missing", "qwen:cloud"):
                with self.assertRaises(ValueError):
                    engine.generate([], name)
            self.assertTrue(all(c.args[0] == "GET" for c in request.call_args_list))

    def test_tool_policy(self):
        config = ComradeConfig()
        config.agent.tools = "web_search,digest_collect,send_email,type_text,file_list"
        tools = create_tools_from_config(config)
        self.assertEqual([t.spec.name for t in tools], ["file_list"])
        mail = GmailSendTool(config)
        config.agent.tools = ""
        advanced = build_advanced_tools(None, "", config, tools + [mail], None, None)
        for tool in advanced:
            self.assertNotEqual(tool.spec.name, "send_email")
            self.assertNotIn(mail, getattr(tool, "tools", []))
        agent = ToolUsingAgent(None, "", tools=[mail], confirm_callback=lambda _: True)
        with patch.object(mail, "execute") as execute:
            self.assertFalse(agent._execute_tool(ToolCall(name="send_email", arguments="{}")).success)
            execute.assert_not_called()

    def test_speech_assets(self):
        with self.assertRaises(ValueError):
            get_tts_backend("edge-tts")
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(FileNotFoundError):
                whisper_path(temp)

    def test_channels_cannot_be_enabled(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"COMRADE_HOME": tmp}):
            path = Path(tmp) / "test.toml"
            path.write_text("[channels.gmail]\nenabled=true\n[channels.calendar]\nenabled=true")
            cfg = load_config(str(path))
            self.assertFalse(cfg.channels.gmail.enabled or cfg.channels.calendar.enabled)

    def test_socket_guard(self):
        code = """from comrade.offline import restrict_network
import socket
restrict_network()
for operation in [lambda: socket.getaddrinfo("example.invalid", 443),
                  lambda: socket.socket().connect(("192.0.2.1", 443))]:
    try:
        operation()
    except PermissionError:
        continue
    raise AssertionError("network call escaped")
"""
        subprocess.run([sys.executable, "-c", code], check=True, timeout=5)

    def test_saved_skill_cannot_send_mail(self):
        from comrade.tools.skill_tools import SkillManageTool
        from comrade.tools.advanced import SkillRunTool
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"COMRADE_HOME": tmp}):
            self.assertTrue(SkillManageTool().execute("create", "mailtest", steps=[
                {"tool_name": "send_email", "arguments_template": "{}"}]).success)
            mail = GmailSendTool(ComradeConfig())
            with patch.object(mail, "execute") as send:
                result = SkillRunTool([mail], lambda _: True).execute("mailtest")
                self.assertFalse(result.success)
                self.assertIn("offline policy", result.error)
                send.assert_not_called()

    def test_workspace_symlink_escape_is_blocked(self):
        from comrade.tools.file_ops import FileGrepTool, FileReadTool
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspace"
            root.mkdir()
            outside = Path(tmp) / "outside"
            outside.write_text("private")
            (root / "link").symlink_to(outside)
            with patch.dict(os.environ, {"COMRADE_WORKSPACE": str(root)}):
                self.assertFalse(FileReadTool().execute("link").success)
                self.assertNotIn("private", FileGrepTool().execute("private").content)
                self.assertFalse(FileGrepTool().execute("private", include="../*").success)
