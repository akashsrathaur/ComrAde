"""Shared restrictions for the offline desktop and CLI."""
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / ".local"
ASSETS = Path(os.environ.get("COMRADE_ASSETS", ROOT))
LOCAL_TOOLS = frozenset("""
file_read file_write file_list file_glob file_grep file_edit
remember_fact recall_facts forget_fact clear_all_facts memory_stats skill_manage
text_to_speech inspect_screen inspect_camera create_spreadsheet schedule_reminder
delegate_task run_skill
""".split())


def endpoint(host):
    match = re.fullmatch(r"http://(localhost|127\.0\.0\.1|\[::1\]):([0-9]{1,5})/?", host)
    if not match or not 0 < int(match[2]) <= 65535:
        raise ValueError("Offline inference requires a loopback HTTP server and port")
    return host.rstrip("/").replace("localhost", "127.0.0.1")


def local_request(method, url, **kwargs):
    import requests
    with requests.Session() as session:
        session.trust_env = False
        response = session.request(method, url, allow_redirects=False, **kwargs)
        if 300 <= response.status_code < 400:
            raise ValueError("Offline inference refused a redirect")
        return response


def whisper_path(model):
    path = ASSETS / "whisper" if model == "base.en" else Path(model).expanduser()
    for filename in ("model.bin", "tokenizer.json", "config.json"):
        if not (path / filename).is_file():
            raise FileNotFoundError(f"Missing local speech asset {path / filename}. Run scripts/provision.sh.")
    return str(path.resolve())


def restrict_network():
    """Reject nonlocal Python socket use, including DNS lookups, in app processes."""
    import sys
    import socket
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1")
    def guard(event, args):
        if event == "socket.getaddrinfo":
            host = args[0]
        elif event in ("socket.connect", "socket.sendto") and args[0].family != socket.AF_UNIX:
            host = args[1][0]
        else:
            return
        if host not in ("127.0.0.1", "::1"):
            raise PermissionError("Network access disabled in ComrAde")
    sys.addaudithook(guard)
