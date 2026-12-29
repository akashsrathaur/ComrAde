"""LLM engine abstraction for ComrAde."""

from __future__ import annotations

import logging
from comrade.offline import endpoint, local_request
from typing import Any, Dict, List, Optional, Tuple

from comrade.core.config import ComradeConfig
from comrade.core.types import Message, Role

logger = logging.getLogger(__name__)


class BaseEngine:
    """Abstract base class for inference engines."""

    def generate(
        self,
        messages: List[Message],
        model: str,
        tools: List[Dict[str, Any]] = None,
        tool_choice: str = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        raise NotImplementedError

    def list_models(self) -> List[str]:
        raise NotImplementedError

    def health(self) -> bool:
        raise NotImplementedError


class OllamaEngine(BaseEngine):
    """Ollama engine via native Ollama API."""

    def __init__(self, host: str = "http://localhost:11434") -> None:
        self.host = endpoint(host)

    def require_model(self, model):
        tag = model if ":" in model else model + ":latest"
        if "cloud" in tag.lower() or tag not in self.list_models():
            raise ValueError(f"Local Ollama model unavailable: {tag}. Check comrade doctor.")

    def generate(
        self,
        messages: List[Message],
        model: str,
        tools: List[Dict[str, Any]] = None,
        tool_choice: str = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:

        self.require_model(model)
        # Convert messages to Ollama format
        msg_dicts = []
        for msg in messages:
            d = {"role": msg.role if isinstance(msg.role, str) else msg.role.value, "content": msg.content}
            if msg.tool_calls:
                import json
                d["tool_calls"] = [{"function": {"name": tc["function"]["name"], "arguments": json.loads(tc["function"]["arguments"]) if isinstance(tc["function"]["arguments"], str) else tc["function"]["arguments"]}} for tc in msg.tool_calls]
            if msg.name:
                d["tool_name"] = msg.name
            if msg.metadata.get("images"):
                d["images"] = msg.metadata["images"]
            msg_dicts.append(d)

        params = {
            "model": model,
            "messages": msg_dicts,
            "options": {"temperature": kwargs.get("temperature", 0.7), "num_predict": kwargs.get("max_tokens", 2048)},
            "stream": callable(kwargs.get("on_text")),
            "think": False,
            "keep_alive": "15m",
        }
        if tools:
            params["tools"] = tools
        data = self._chat(params, kwargs.get("on_text"))

        result = {"content": data.get("message", {}).get("content", "")}
        if data.get("done_reason") == "length":
            result["truncated"] = True
        if data.get("message", {}).get("tool_calls"):
            import uuid
            result["tool_calls"] = [{"id": tc.get("id") or f"call_{uuid.uuid4().hex}", "type": "function", "function": tc["function"]} for tc in data["message"]["tool_calls"]]
        return result

    def _chat(self, params, on_text=None):
        import http.client
        import json
        import socket
        from urllib.parse import urlsplit
        from comrade.control import check, interruptible

        address = urlsplit(self.host)
        conn = http.client.HTTPConnection(address.hostname, address.port, timeout=120)
        try:
            check()
            conn.connect()
            sock = conn.sock
            with interruptible(lambda: sock.shutdown(socket.SHUT_RDWR)):
                conn.request("POST", "/api/chat", json.dumps(params), {"Content-Type": "application/json"})
                with conn.getresponse() as response:
                    if response.status != 200:
                        raise RuntimeError(f"Local Ollama HTTP {response.status}: {response.read(512)!r}")
                    if params["stream"]:
                        return read_stream(response, on_text)
                    return json.load(response)
        finally:
            conn.close()

    def list_models(self) -> List[str]:
        try:
            resp = local_request("GET", f"{self.host}/api/tags", timeout=5)
            if resp.status_code == 200:
                return [m["name"] for m in resp.json().get("models", []) if not m.get("remote_host") and not m.get("remote_model")]
        except Exception:
            pass
        return []

    def health(self) -> bool:
        try:
            resp = local_request("GET", f"{self.host}/api/tags", timeout=3)
            return resp.status_code == 200
        except Exception:
            return False


class MLXEngine(BaseEngine):
    """MLX engine for Apple Silicon."""

    def __init__(self, host: str = "http://localhost:8080") -> None:
        self.host = endpoint(host)
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI
            import httpx
            self._client = OpenAI(http_client=httpx.Client(trust_env=False, follow_redirects=False), base_url=f"{self.host}/v1", api_key="mlx")
        return self._client

    def generate(
        self,
        messages: List[Message],
        model: str,
        tools: List[Dict[str, Any]] = None,
        tool_choice: str = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        # MLX server typically uses OpenAI-compatible API
        client = self._get_client()
        msg_dicts = []
        for msg in messages:
            d = {"role": msg.role if isinstance(msg.role, str) else msg.role.value, "content": msg.content}
            if msg.tool_calls:
                d["tool_calls"] = msg.tool_calls
            if msg.tool_call_id:
                d["tool_call_id"] = msg.tool_call_id
            if msg.name:
                d["name"] = msg.name
            msg_dicts.append(d)

        params = {
            "model": model,
            "messages": msg_dicts,
            "temperature": kwargs.get("temperature", 0.7),
            "max_tokens": kwargs.get("max_tokens", 2048),
        }
        if tools:
            params["tools"] = tools
        if tool_choice:
            params["tool_choice"] = tool_choice

        response = client.chat.completions.create(**params)
        choice = response.choices[0]
        result = {"content": choice.message.content or ""}
        if choice.message.tool_calls:
            result["tool_calls"] = [
                {
                    "id": tc.id,
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    "type": "function",
                }
                for tc in choice.message.tool_calls
            ]
        return result

    def list_models(self) -> List[str]:
        try:
            resp = local_request("GET", f"{self.host}/v1/models", timeout=5)
            if resp.status_code == 200:
                return [m["id"] for m in resp.json().get("data", [])]
        except Exception:
            pass
        return []

    def health(self) -> bool:
        try:
            resp = local_request("GET", f"{self.host}/v1/models", timeout=3)
            return resp.status_code == 200
        except Exception:
            return False


class LlamaCppEngine(BaseEngine):
    """llama.cpp server engine."""

    def __init__(self, host: str = "http://localhost:8080") -> None:
        self.host = endpoint(host)
        self._client = None

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI
            import httpx
            self._client = OpenAI(http_client=httpx.Client(trust_env=False, follow_redirects=False), base_url=f"{self.host}/v1", api_key="llamacpp")
        return self._client

    def generate(
        self,
        messages: List[Message],
        model: str,
        tools: List[Dict[str, Any]] = None,
        tool_choice: str = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        client = self._get_client()
        msg_dicts = []
        for msg in messages:
            d = {"role": msg.role if isinstance(msg.role, str) else msg.role.value, "content": msg.content}
            if msg.tool_calls:
                d["tool_calls"] = msg.tool_calls
            if msg.tool_call_id:
                d["tool_call_id"] = msg.tool_call_id
            if msg.name:
                d["name"] = msg.name
            msg_dicts.append(d)

        params = {
            "model": model,
            "messages": msg_dicts,
            "temperature": kwargs.get("temperature", 0.7),
            "max_tokens": kwargs.get("max_tokens", 2048),
        }
        if tools:
            params["tools"] = tools
        if tool_choice:
            params["tool_choice"] = tool_choice

        response = client.chat.completions.create(**params)
        choice = response.choices[0]
        result = {"content": choice.message.content or ""}
        if choice.message.tool_calls:
            result["tool_calls"] = [
                {
                    "id": tc.id,
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                    "type": "function",
                }
                for tc in choice.message.tool_calls
            ]
        return result

    def list_models(self) -> List[str]:
        return []  # llama.cpp doesn't have model listing

    def health(self) -> bool:
        try:
            resp = local_request("GET", f"{self.host}/health", timeout=3)
            return resp.status_code == 200
        except Exception:
            return False


def get_engine(config: ComradeConfig, engine_key: str = None) -> Optional[Tuple[str, BaseEngine]]:
    """Get engine instance based on config and CLI override."""
    engine_name = engine_key or config.engine.default

    # Auto-detect if "auto"
    if engine_name == "auto":
        from comrade.core.config import detect_hardware, recommend_engine
        hw = detect_hardware()
        engine_name = recommend_engine(hw)

    if engine_name == "ollama":
        host = config.engine.ollama.host
        return "ollama", OllamaEngine(host)
    elif engine_name == "mlx":
        host = config.engine.mlx.host
        return "mlx", MLXEngine(host)
    elif engine_name == "llamacpp":
        host = config.engine.llamacpp.host
        return "llamacpp", LlamaCppEngine(host)
    else:
        raise ValueError(f"Unknown local engine: {engine_name}")


__all__ = ["BaseEngine", "OllamaEngine", "MLXEngine", "LlamaCppEngine", "get_engine"]

def read_stream(lines, on_text):
    import json
    from comrade.control import check
    parts, calls = [], []
    for line in lines:
        check()
        if not line.strip():
            continue
        frame = json.loads(line)
        if frame.get("error"):
            raise RuntimeError(frame["error"])
        message = frame.get("message", {})
        calls.extend(message.get("tool_calls") or [])
        text = message.get("content", "")
        if text:
            parts.append(text)
            if not calls:
                on_text("".join(parts))
        if frame.get("done"):
            return {"message": {"content": "".join(parts), "tool_calls": calls},
                    "done_reason": frame.get("done_reason")}
    raise RuntimeError("Local response interrupted before completion")
